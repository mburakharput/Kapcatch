"""
Task Manager — Görev yönetimi, sıraya alma, state tracking

Özellikler:
- Async worker pool (configurable worker count)
- Task queue (FIFO)
- Progress tracking
- Cancellation support
- Persistent state storage (optional)
"""

import asyncio
import json
import os
import logging
import uuid
import re
import shutil
import threading
from urllib.parse import urlsplit, unquote
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import config
from core.media_engine import MediaEngine

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Task durumları"""
    AWAITING = 'awaiting_confirmation'
    PENDING = 'pending'           # Kuyrukta bekliyor
    DOWNLOADING = 'downloading'   # İndiriliyor
    PROCESSING = 'processing'     # İşleniyor (video merge, vb.)
    COMPLETED = 'completed'       # Başarılı
    FAILED = 'failed'             # Hata
    CANCELLED = 'cancelled'       # İptal edildi
    PAUSED = 'paused'             # Yalnızca HTTP dosya motoru


class Task:
    """Tek bir indirme görev"""
    
    def __init__(
        self,
        task_id: str,
        url: str,
        media_type: str,
        format_spec: Optional[str] = None,
        output_dir: Optional[str] = None,
        page_url: Optional[str] = None,
        output_format: str = 'mp4',
        max_height: Optional[int] = None,
        audio_bitrate: Optional[int] = None,
        title: Optional[str] = None,
        file_name: Optional[str] = None,
        http_connections: int = 4,
        expected_sha256: Optional[str] = None,
    ):
        self.id = task_id
        self.url = url
        self.page_url = page_url or url  # Gerçek sayfa URL'si (YouTube vs. için)
        self.media_type = media_type
        self.format_spec = format_spec
        self.output_format = output_format
        self.max_height = max_height
        self.audio_bitrate = audio_bitrate
        self.title = title[:240] if isinstance(title, str) else None
        self.file_name = file_name
        self.http_connections = http_connections
        self.expected_sha256 = expected_sha256
        self.speed = None
        self.eta = None
        self.output_dir = output_dir or str(config.DOWNLOAD_DIR)
        
        # State
        self.status = TaskStatus.PENDING
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.updated_at = datetime.now()
        
        # Progress
        self.progress: float | None = None if media_type == 'file' else 0.0
        self.bytes_received: int | None = None
        self.total_bytes: int | None = None
        self.phase: str = 'queued'
        self.message: str = ''
        
        # Result
        self.output_file: Optional[str] = None
        self.file_count: int = 0
        self.platform: Optional[str] = None
        self.error: Optional[str] = None
        self.stderr: Optional[str] = None
        
        # Metadata
        self.metadata: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize görev to JSON-compatible dict"""
        return {
            'id': self.id,
            'url': self.url,
            'title': self.title,
            'file_name': self.file_name,
            'http_connections': self.http_connections,
            'expected_sha256': self.expected_sha256,
            'page_url': self.page_url,
            'output_dir': self.output_dir,
            'format_spec': self.format_spec,
            'output_format': self.output_format,
            'max_height': self.max_height,
            'audio_bitrate': self.audio_bitrate,
            'speed': self.speed,
            'eta': self.eta,
            'media_type': self.media_type,
            'status': self.status.value,
            'phase': self.phase,
            'progress': self.progress,
            'bytes_received': self.bytes_received,
            'total_bytes': self.total_bytes,
            'message': self.message,
            'created_at': self.created_at.isoformat(),
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'output_file': self.output_file,
            'file_count': self.file_count,
            'platform': self.platform,
            'error': self.error,
        }


class TaskManager:
    """Async görev yönetim sistemi — worker pool pattern"""
    
    def __init__(self, workers: int | None = None):
        self.workers_file = config.STATE_DIR / 'worker-preferences.json'
        if workers is None:
            try:
                stored = json.loads(self.workers_file.read_text(encoding='utf-8'))
                workers = stored.get('workers', 4)
            except (OSError, ValueError, TypeError, AttributeError):
                workers = 4
        if type(workers) is not int or not 1 <= workers <= 8:
            raise ValueError('Eşzamanlı indirme sayısı 1–8 arasında olmalı')
        self.workers_count = workers
        self.tasks: Dict[str, Task] = {}
        self.queue: asyncio.Queue[Task] = asyncio.Queue()
        self.running = False
        self.updating = False
        self.lock = asyncio.Lock()
        self.batch_lock = asyncio.Lock()
        self.worker_tasks: list = []
        self.active_jobs: Dict[str, asyncio.Task] = {}
        self.cancel_events: Dict[str, threading.Event] = {}
        self.transfer_done: Dict[str, threading.Event] = {}
        self.state_file = config.CACHE_DIR.parent / "tasks.json"
        
        # MediaEngine
        self.media_engine = MediaEngine()
        
        logger.info(f'⚙️  TaskManager başlatıldı (workers={workers})')
    
    async def start(self):
        """Worker pool'u başlat"""
        if self.running:
            logger.warning('TaskManager zaten çalışıyor')
            return
        
        self._restore_tasks()
        self.running = True
        logger.info(f'🚀 {self.workers_count} worker başlatılıyor...')
        
        # Worker tasks oluştur
        for i in range(self.workers_count):
            task = asyncio.create_task(self._worker(i))
            self.worker_tasks.append(task)
    
    async def _worker(self, worker_id: int):
        """Worker coroutine — kuyruğu monitor et ve task'ları çalıştır"""
        logger.info(f'👷 Worker {worker_id} başlatıldı')
        
        try:
            while self.running:
                try:
                    # Queue'dan task al (timeout ile)
                    task = await asyncio.wait_for(
                        self.queue.get(),
                        timeout=1.0
                    )
                    
                    if task.status != TaskStatus.PENDING:
                        self.queue.task_done()
                        continue
                    job = asyncio.create_task(self._execute_task(task, worker_id))
                    self.active_jobs[task.id] = job
                    try:
                        await job
                    except asyncio.CancelledError:
                        if not self.running:
                            raise
                    finally:
                        self.active_jobs.pop(task.id, None)
                        self.queue.task_done()
                
                except asyncio.TimeoutError:
                    # Queue boş, bekle
                    continue
                except Exception as e:
                    logger.error(f'Worker {worker_id} error: {e}', exc_info=True)
        
        except asyncio.CancelledError:
            logger.info(f'👷 Worker {worker_id} durduruldu')
        finally:
            logger.debug(f'👷 Worker {worker_id} çıktı')
    
    def _on_progress(self, task: Task, data: dict):
        if task.status not in (TaskStatus.DOWNLOADING, TaskStatus.PROCESSING):
            return
        if data.get('phase'):
            task.phase = data['phase']
            if task.phase == 'processing':
                task.status = TaskStatus.PROCESSING
            elif task.phase in ('video','audio','downloading'):
                task.status = TaskStatus.DOWNLOADING
        if 'progress' in data:
            task.progress = (max(0, min(99, float(data['progress'])))
                             if data['progress'] is not None else None)
        if 'bytes_received' in data:
            task.bytes_received = data['bytes_received']
            task.total_bytes = data.get('total_bytes')
        task.speed = data.get('speed')
        task.eta = data.get('eta')
        task.message = data.get('message') or task.phase
        # Persist snapshots for service worker sleep and motor restarts.
        self._save_tasks()

    async def _execute_task(self, task: Task, worker_id: int):
        """Task çalıştır"""
        logger.info(f'[Worker {worker_id}] Task başlıyor: {task.id}')
        
        try:
            # State update
            if task.status == TaskStatus.CANCELLED:
                return
            task.status = TaskStatus.DOWNLOADING
            task.started_at = datetime.now()
            task.updated_at = datetime.now()
            task.phase = 'downloading'
            
            async with self.lock:
                self.tasks[task.id] = task
            
            self._save_tasks()
            logger.info('📥 %s indiriliyor (%s)', task.id, urlsplit(task.url).hostname)
            if task.media_type == 'file':
                from core.http_download import download_file
                cancel = threading.Event()
                self.cancel_events[task.id] = cancel
                finished = self.transfer_done.setdefault(task.id, threading.Event())
                finished.clear()
                loop = asyncio.get_running_loop()
                name = Path(task.file_name or 'dosya.bin')
                target = (Path(task.output_dir) /
                          (name.stem + '-kapcatch-' + task.id[-8:] + name.suffix))
                def report(data):
                    if not cancel.is_set():
                        loop.call_soon_threadsafe(self._on_progress, task, data)
                def transfer():
                    try:
                        return download_file(
                            task.url, target, user_confirmed=True,
                            connections=task.http_connections,
                            expected_sha256=task.expected_sha256, cancel=cancel,
                            progress=report)
                    finally:
                        finished.set()
                result = await asyncio.to_thread(transfer)
                result['platform'] = 'http'
                result['file_count'] = 1
            else:
                result = await self.media_engine.download(
                    url=task.url,
                    page_url=task.page_url,
                    media_type=task.media_type,
                    format_spec=task.format_spec,
                    output_dir=task.output_dir,
                    output_format=task.output_format,
                    max_height=task.max_height,
                    audio_bitrate=task.audio_bitrate,
                    progress_callback=lambda data: self._on_progress(task, data),
                )
            
            if result['success'] and (
                task.media_type not in ('file', 'video', 'audio') or
                (isinstance(result.get('output_file'), str)
                 and Path(result['output_file']).is_file()
                 and Path(result['output_file']).stat().st_size > 0)
            ):
                # File-based jobs must verify their final output, not just exit code.
                task.status = TaskStatus.COMPLETED
                task.output_file = result.get('output_file')
                task.file_count = result.get('file_count', 0)
                task.platform = result.get('platform')
                task.progress = 100.0
                if task.output_file:
                    try:
                        output = Path(task.output_file)
                        if output.is_file():
                            task.total_bytes = task.bytes_received = output.stat().st_size
                    except OSError:
                        pass
                task.message = 'Tamamlandı'
                logger.info(f'✅ {task.id} başarılı: {task.output_file}')
            else:
                # Hata
                task.status = TaskStatus.FAILED
                task.error = result.get('error') or 'Çıktı dosyası oluşturulmadı veya doğrulanamadı'
                task.progress = None
                task.message = f'Hata: {task.error}'
                logger.error(f'❌ {task.id} başarısız: {task.error}')
        
        except asyncio.CancelledError:
            if task.status not in (TaskStatus.CANCELLED, TaskStatus.PAUSED):
                task.status = TaskStatus.AWAITING
                task.message = 'Yeniden denemek için kullanıcı onayı bekleniyor'
            else:
                task.message = 'İptal edildi'
            logger.info(f'⏸️  {task.id} iptal edildi')
            raise
        
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.message = f'Beklenmeyen hata: {e}'
            logger.error(f'❌ {task.id} hatası: {e}', exc_info=True)
        
        finally:
            self.cancel_events.pop(task.id, None)
            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                task.completed_at = datetime.now()
            task.updated_at = datetime.now()
            
            async with self.lock:
                self.tasks[task.id] = task
                self._save_tasks()
    
    async def create_task(
        self,
        url: str,
        media_type: str,
        format_spec: Optional[str] = None,
        output_dir: Optional[str] = None,
        page_url: Optional[str] = None,
        output_format: str = 'mp4',
        max_height: Optional[int] = None,
        audio_bitrate: Optional[int] = None,
        title: Optional[str] = None,
        file_name: Optional[str] = None,
        http_connections: int = 4,
        expected_sha256: Optional[str] = None,
    ) -> Task:
        """Yeni görev oluştur ve kuyrukta beklet"""
        if self.updating:
            raise ValueError('Güncelleme sürüyor')
        from folder_policy import validate_folder
        output_dir = validate_folder(output_dir or str(config.DOWNLOAD_DIR))
        if media_type == 'file':
            from core.http_download import validate_public_url
            validate_public_url(url)
            if type(http_connections) is not int or not 1 <= http_connections <= 8:
                raise ValueError('HTTP bağlantı sayısı 1–8 arasında olmalı')
            if expected_sha256 is not None and not re.fullmatch('[0-9a-fA-F]{64}', expected_sha256):
                raise ValueError('SHA-256 değeri geçersiz')
            file_name = file_name or unquote(urlsplit(url).path.rsplit('/', 1)[-1]) or 'dosya.bin'
            file_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', file_name).strip(' .')[:120]
            if not file_name or file_name.split('.')[0].upper() in ('CON','AUX','NUL','PRN','COM1','LPT1'):
                file_name = 'Kapcatch-dosya.bin'
        task_id = f'task_{uuid.uuid4().hex}'
        task = Task(
            task_id=task_id,
            url=url,
            media_type=media_type,
            format_spec=format_spec,
            output_dir=output_dir,
            page_url=page_url,
            output_format=output_format,
            max_height=max_height,
            audio_bitrate=audio_bitrate,
            title=title,
            file_name=file_name,
            http_connections=http_connections,
            expected_sha256=expected_sha256,
        )
        
        async with self.lock:
            self.tasks[task_id] = task
            self._save_tasks()
        
        await self.queue.put(task)
        logger.info('📝 Task created: %s | %s | %s',
                    task_id, media_type, urlsplit(url).hostname)
        
        return task
    
    async def resume_task(self, task_id):
        async with self.lock:
            task = self.tasks.get(task_id)
            if self.updating or not task or task.status not in (TaskStatus.AWAITING, TaskStatus.PAUSED):
                raise ValueError('Görev devam ettirilemez')
            from folder_policy import validate_folder
            task.output_dir = validate_folder(task.output_dir)
            if task.media_type == 'file':
                finished = self.transfer_done.get(task_id)
                if finished and not finished.is_set():
                    raise ValueError('Önceki HTTP aktarımı hâlâ kapatılıyor; tekrar deneyin')
            task.status = TaskStatus.PENDING
            task.phase = 'queued'
            task.message = ('HTTP: doğrulanmış parçalardan devam deneniyor' if task.media_type == 'file'
                            else 'Yeniden kuyruğa alındı; aynı bayttan devam garantisi yok')
            task.error = None
            self._save_tasks()
            self.queue.put_nowait(task)
        return task.to_dict()

    async def set_worker_count(self, workers: int) -> dict:
        """Change concurrency only when no pending/active jobs can be interrupted."""
        if type(workers) is not int or not 1 <= workers <= 8:
            raise ValueError('Eşzamanlı indirme sayısı 1–8 arasında olmalı')
        async with self.lock:
            if any(t.status in (TaskStatus.PENDING,TaskStatus.DOWNLOADING,
                                TaskStatus.PROCESSING)
                   for t in self.tasks.values()):
                raise ValueError('Aktif veya bekleyen indirmeler bitmeden bağlantı sayısı değiştirilemez')
            existing = len(self.worker_tasks)
            stopped = []
            if self.running and workers < existing:
                stopped = self.worker_tasks[workers:]
                self.worker_tasks = self.worker_tasks[:workers]
                for task in stopped:
                    task.cancel()
            elif self.running and workers > existing:
                for index in range(existing,workers):
                    self.worker_tasks.append(asyncio.create_task(self._worker(index)))
            self.workers_count = workers
            self.workers_file.parent.mkdir(parents=True,exist_ok=True)
            temp = self.workers_file.with_suffix('.tmp')
            try:
                with temp.open('w',encoding='utf-8') as stream:
                    json.dump({'workers':workers},stream)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp,self.workers_file)
            finally:
                temp.unlink(missing_ok=True)
        if stopped:
            await asyncio.gather(*stopped,return_exceptions=True)
        return {'workers':self.workers_count}

    async def move_pending_task(self, task_id: str, direction: str) -> dict:
        """Reorder only queued jobs; never interrupt an active transfer.

        asyncio.Queue's internal deque is changed exclusively on the event
        loop and while holding the task lock. No download is started here.
        """
        if direction not in ('up', 'down', 'first'):
            raise ValueError('Kuyruk yönü geçersiz')
        async with self.lock:
            task = self.tasks.get(task_id)
            if not task or task.status != TaskStatus.PENDING:
                raise ValueError('Yalnızca bekleyen indirmelerin sırası değiştirilebilir')
            queued = self.queue._queue
            positions = list(queued)
            try:
                index = positions.index(task)
            except ValueError as exc:
                raise ValueError('Görev işlemciye geçti; sırası değiştirilemez') from exc
            wanted = (max(0,index-1) if direction == 'up'
                      else min(len(positions)-1,index+1) if direction == 'down'
                      else 0)
            positions.insert(wanted,positions.pop(index))
            queued.clear()
            queued.extend(positions)
            task.message = f'Kuyruktaki sıra: {wanted+1}'
            self._save_tasks()
            return {'id':task_id,'queue_position':wanted+1,'status':task.status.value}

    def get_task(self, task_id: str) -> Optional[Task]:
        """Task durumunu al"""
        return self.tasks.get(task_id)
    
    async def cancel_task(self, task_id: str) -> bool:
        """Pending jobs are skipped; running subprocess jobs are cancelled."""
        async with self.lock:
            task = self.tasks.get(task_id)
            if not task or task.status not in (TaskStatus.AWAITING, TaskStatus.PAUSED, TaskStatus.PENDING, TaskStatus.DOWNLOADING, TaskStatus.PROCESSING):
                return False
            task.status = TaskStatus.CANCELLED
            task.message = 'İptal edildi'
            task.completed_at = datetime.now()
            task.updated_at = datetime.now()
            self._save_tasks()
            job = self.active_jobs.get(task_id)
            event = self.cancel_events.get(task_id)
            if event:
                event.set()
            if job:
                job.cancel()
        if job:
            await asyncio.gather(job, return_exceptions=True)
        finished = self.transfer_done.get(task_id)
        if finished and not await asyncio.to_thread(finished.wait, 25):
            logger.warning('HTTP transfer thread still stopping: %s', task_id)
        return True

    async def pause_task(self, task_id: str) -> bool:
        """Pause only HTTP transfers with a checked cancellation token."""
        async with self.lock:
            task = self.tasks.get(task_id)
            if not task or task.media_type != 'file' or task.status not in (
                TaskStatus.DOWNLOADING, TaskStatus.PENDING
            ):
                return False
            task.status = TaskStatus.PAUSED
            task.message = 'Duraklatıldı; doğrulanmış HTTP parçaları korunuyor'
            task.phase = 'paused'
            event = self.cancel_events.get(task_id)
            if event:
                event.set()
            job = self.active_jobs.get(task_id)
            self._save_tasks()
            if job:
                job.cancel()
        if job:
            await asyncio.gather(job, return_exceptions=True)
        finished = self.transfer_done.get(task_id)
        if finished and not await asyncio.to_thread(finished.wait, 25):
            logger.warning('Paused HTTP transfer thread still stopping: %s', task_id)
        return True

    async def retry_task(self, task_id: str) -> dict:
        """Explicit retry creates a NEW task; original history remains."""
        old = self.get_task(task_id)
        if not old or old.status not in (
            TaskStatus.FAILED, TaskStatus.CANCELLED, TaskStatus.COMPLETED
        ):
            raise ValueError('Yalnızca tamamlanmış veya başarısız görev yeniden denenebilir')
        new = await self.create_task(
            url=old.url, media_type=old.media_type, format_spec=old.format_spec,
            output_dir=old.output_dir, page_url=old.page_url,
            output_format=old.output_format, max_height=old.max_height,
            audio_bitrate=old.audio_bitrate, title=old.title,
            file_name=old.file_name, http_connections=old.http_connections,
            expected_sha256=old.expected_sha256,
        )
        return new.to_dict()

    def _save_tasks(self):
        """Atomic local snapshot; token/credentials are never stored."""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_file.with_suffix('.tmp')
        payload = [dict(t.to_dict(), format_spec=t.format_spec, output_dir=t.output_dir) for t in self.tasks.values()]
        with tmp.open('w', encoding='utf-8') as file:
            json.dump(payload, file, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        if self.state_file.exists():
            backup = self.state_file.with_suffix('.json.bak')
            try:
                shutil.copy2(self.state_file, backup)
            except OSError:
                logger.warning('Task snapshot backup could not be written')
        os.replace(tmp, self.state_file)

    def _restore_tasks(self):
        backup = self.state_file.with_suffix('.json.bak')
        if not self.state_file.exists() and not backup.exists():
            return
        try:
            entries = None
            from_backup = False
            for location in (self.state_file, backup):
                try:
                    loaded = json.loads(location.read_text(encoding='utf-8'))
                    if isinstance(loaded, list):
                        entries = loaded
                        from_backup = location == backup
                        break
                except (OSError, ValueError, TypeError):
                    continue
            if entries is None:
                raise ValueError('Both task snapshots are unavailable or corrupt')
            if from_backup:
                logger.warning('Primary task history corrupted; restored last durable backup')
                self.state_file.unlink(missing_ok=True)
            for index, item in enumerate(entries):
                # A single damaged task must not hide all remaining history.
                try:
                    if not isinstance(item, dict):
                        continue
                    task_id = item.get('id')
                    if (not isinstance(task_id, str)
                            or not re.fullmatch(r'task_[A-Za-z0-9_-]{1,123}', task_id)
                            or not isinstance(item.get('url'), str)
                            or not isinstance(item.get('media_type'), str)):
                        continue
                    task = Task(task_id, item['url'], item['media_type'],
                                item.get('format_spec'), item.get('output_dir'),
                                item.get('page_url'), item.get('output_format','mp4'),
                                item.get('max_height'), item.get('audio_bitrate'),
                                item.get('title'), item.get('file_name'),
                                item.get('http_connections', 4), item.get('expected_sha256'))
                    task.status = TaskStatus(item.get('status', 'pending'))
                    task.progress = item.get('progress')
                    task.bytes_received = item.get('bytes_received')
                    task.total_bytes = item.get('total_bytes')
                    task.phase = item.get('phase', 'queued')
                    task.message = item.get('message', '')
                    task.output_file = item.get('output_file')
                    task.file_count = item.get('file_count', 0)
                    task.platform = item.get('platform')
                    task.error = item.get('error')
                    task.speed = item.get('speed')
                    task.eta = item.get('eta')
                    for field in ('created_at', 'started_at', 'completed_at'):
                        val = item.get(field)
                        if val:
                            setattr(task, field, datetime.fromisoformat(val))
                    if task.status in (TaskStatus.PENDING, TaskStatus.DOWNLOADING,
                                       TaskStatus.PROCESSING):
                        task.status = TaskStatus.AWAITING
                        task.phase = 'awaiting_confirmation'
                        task.progress = None
                        task.message = ('Kurtarıldı; HTTP parçaları kullanıcı onayıyla doğrulanacak'
                                        if task.media_type == 'file'
                                        else 'Yeniden başlatmak için kullanıcı onayı bekleniyor')
                        task.speed = task.eta = None
                    self.tasks[task.id] = task
                except (ValueError, TypeError, KeyError, OverflowError) as exc:
                    logger.warning('Skipping invalid task history record %s: %s',
                                   index, type(exc).__name__)
            self._save_tasks()
            logger.info('Recovered %s tasks', len(self.tasks))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            logger.error('Task snapshot could not be restored: %s', exc)

    async def list_tasks(self, status: Optional[str] = None) -> list:
        """Expose genuine pending queue order without inventing progress."""
        async with self.lock:
            pending = [task for task in self.queue._queue
                       if task.status == TaskStatus.PENDING]
            positions = {task.id: index+1 for index, task in enumerate(pending)}
            tasks = [t for t in self.tasks.values()
                     if not status or t.status.value == status]
            tasks.sort(key=lambda t: (0, positions[t.id]) if t.id in positions
                       else (1, t.created_at.timestamp()))
            result = []
            for task in tasks:
                entry = task.to_dict()
                entry['queue_position'] = positions.get(task.id)
                result.append(entry)
            return result
    
    async def cleanup_old_tasks(self, max_age_hours: int = 24):
        """Eski taskları temizle"""
        logger.info(f'🧹 {max_age_hours}h eski tasklar temizleniyor...')
        
        cutoff = datetime.now().timestamp() - (max_age_hours * 3600)
        to_delete = [
            task_id for task_id, task in self.tasks.items()
            if task.completed_at and task.completed_at.timestamp() < cutoff
        ]
        
        async with self.lock:
            for task_id in to_delete:
                del self.tasks[task_id]
        
        self._save_tasks()
        logger.info(f'🧹 {len(to_delete)} eski task silindi')
    
    def shutdown(self):
        """Motor kapat — worker pool'u durdur"""
        logger.info('🛑 TaskManager kapatılıyor...')
        self.running = False
        self._save_tasks()
        for event in self.cancel_events.values():
            event.set()
        
        # Worker tasks'ları cancel et
        for task in self.worker_tasks:
            if not task.done():
                task.cancel()
        
        logger.info('✅ TaskManager kapatıldı')
