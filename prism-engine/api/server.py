"""
FastAPI Server — HTTP API endpoints

Endpoints:
- POST /api/task — Yeni indirme görevini başlat
- GET /api/task/{task_id} — Görev durumunu sor
- POST /api/task/{task_id}/cancel — Görevi iptal et
- GET /health — Motor sağlık kontrolü
- GET /api/tasks — Tüm task'ları listele
"""

import logging
import hmac
import asyncio
import time
from security import get_token
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import config
from core.task_manager import TaskManager
from core.media_snapshot import MediaSnapshots
from core.batch_media import inspect_batch, normalize_url, MAX_URLS

logger = logging.getLogger(__name__)


# ============================================================================
# API Request/Response Models
# ============================================================================

class DownloadRequest(BaseModel):
    """Download başlatma isteği (eklentiden gelir)"""
    user_confirmed: bool = False
    url: str
    title: Optional[str] = None
    media_type: str  # 'video', 'audio', 'image', 'carousel'
    format_spec: Optional[str] = None  # yt-dlp format (e.g., '22', 'best[ext=mp4]')
    output_dir: Optional[str] = None
    output_format: str = 'mp4'
    max_height: Optional[int] = None
    audio_bitrate: Optional[int] = None
    page_url: Optional[str] = None  # Gerçek sayfa URL'si (YouTube gibi korumalı siteler için)
    file_name: Optional[str] = None
    http_connections: int = 4
    expected_sha256: Optional[str] = None


class TaskResponse(BaseModel):
    """Task durumu response'u"""
    id: str
    user_confirmed: bool = False
    url: str
    title: Optional[str] = None
    media_type: str
    output_dir: Optional[str] = None
    format_spec: Optional[str] = None
    output_format: Optional[str] = None
    max_height: Optional[int] = None
    audio_bitrate: Optional[int] = None
    page_url: Optional[str] = None
    file_name: Optional[str] = None
    http_connections: Optional[int] = None
    queue_position: Optional[int] = None
    status: str
    phase: str
    progress: Optional[float] = None  # None = toplam bilinmiyor, yüzde üretme
    bytes_received: Optional[int] = None
    total_bytes: Optional[int] = None
    message: str
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    output_file: Optional[str] = None
    file_count: int = 0
    platform: Optional[str] = None
    error: Optional[str] = None
    speed: Optional[str] = None
    eta: Optional[str] = None


class FormatRequest(BaseModel):
    url: str


class BatchAnalysisRequest(BaseModel):
    text: str
    playlist: bool = False


class BatchQueueItem(BaseModel):
    url: str
    output_dir: Optional[str] = None
    output_format: str = 'mp4'
    max_height: Optional[int] = None
    audio_bitrate: Optional[int] = None
    title: Optional[str] = None


class BatchQueueRequest(BaseModel):
    user_confirmed: bool = False
    items: List[BatchQueueItem]


class HealthResponse(BaseModel):
    """Sağlık kontrolü response'u"""
    status: str
    version: str
    workers: int
    tasks_count: int
    tasks_running: int


# ============================================================================
# API Server
# ============================================================================

def create_app(task_manager: TaskManager) -> FastAPI:
    """FastAPI uygulamasını oluştur"""
    
    media_snapshots = MediaSnapshots()

    app = FastAPI(
        title=config.API_TITLE,
        version=config.API_VERSION,
        description='Kapcatch — Yerel Media Engine API',
        docs_url='/api/docs',
        openapi_url='/api/openapi.json',
    )
    
    @app.middleware('http')
    async def require_local_token(request: Request, call_next):
        if request.url.path.startswith('/api/'):
            token = request.headers.get('X-Prism-Token', '')
            if not token or not hmac.compare_digest(token, get_token()):
                return JSONResponse(status_code=401, content={'detail': 'Yetkisiz erişim'})
        return await call_next(request)

    # ========================================================================
    # Health & Status Endpoints
    # ========================================================================
    
    @app.get('/health', response_model=HealthResponse)
    async def health_check():
        """Motor sağlık kontrolü"""
        tasks = task_manager.tasks.values()
        running_tasks = [t for t in tasks if t.status.value in ['downloading', 'processing']]
        
        return HealthResponse(
            status='ok',
            version=config.VERSION,
            workers=task_manager.workers_count,
            tasks_count=len(tasks),
            tasks_running=len(running_tasks),
        )
    
    @app.get('/api/health', response_model=HealthResponse)
    async def api_health_check():
        """Motor sağlık kontrolü (/api versiyonu)"""
        tasks = task_manager.tasks.values()
        running_tasks = [t for t in tasks if t.status.value in ['downloading', 'processing']]
        
        return HealthResponse(
            status='ok',
            version=config.VERSION,
            workers=task_manager.workers_count,
            tasks_count=len(tasks),
            tasks_running=len(running_tasks),
        )
    
    # Preview is strictly read-only. Batch enqueue uses the existing TaskManager.
    @app.post('/api/batch/analyze')
    async def batch_analyze(req: BatchAnalysisRequest):
        try:
            return await inspect_batch(req.text, task_manager.media_engine.process_manager,
                                       playlist=req.playlist)
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    @app.post('/api/batch/enqueue')
    async def batch_enqueue(req: BatchQueueRequest):
        if not req.user_confirmed:
            raise HTTPException(409, 'Toplu indirme için açık onay gerekli')
        if not req.items or len(req.items) > MAX_URLS:
            raise HTTPException(422, f'1–{MAX_URLS} içerik seçilmeli')
        if task_manager.updating:
            raise HTTPException(409, 'Güncelleme sürüyor')
        accepted, skipped = [], []
        deadline = time.monotonic() + 18
        # Concurrent batch submissions cannot create duplicate active jobs.
        # DNS is blocking on some systems: keep it outside the event loop,
        # bounded per item and across the whole request. Timed-out DNS threads
        # are never allowed to create tasks after the API has returned.
        async with task_manager.batch_lock:
            seen = set()
            for item in req.items:
                try:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise ValueError('Toplu bağlantı doğrulaması süre sınırını aştı')
                    try:
                        url = await asyncio.wait_for(
                            asyncio.to_thread(normalize_url, item.url),
                            timeout=min(3, remaining))
                    except asyncio.TimeoutError as exc:
                        raise ValueError('Bağlantı adresi doğrulaması zaman aşımına uğradı') from exc
                    if item.output_format not in ('mp4', 'mkv', 'webm', 'mp3', 'm4a'):
                        raise ValueError('Desteklenmeyen biçim')
                    if item.max_height is not None and (type(item.max_height) is not int or not 144 <= item.max_height <= 4320):
                        raise ValueError('Geçersiz kalite')
                    if url in seen or any(t.url == url and t.status.value in
                        ('pending', 'downloading', 'processing', 'paused') for t in task_manager.tasks.values()):
                        skipped.append({'url': url, 'reason': 'Zaten kuyrukta veya seçili'})
                        continue
                    seen.add(url)
                    task = await task_manager.create_task(
                        url=url, page_url=url, title=(item.title or '')[:240],
                        media_type='audio' if item.output_format in ('mp3', 'm4a') else 'video',
                        output_format=item.output_format, output_dir=item.output_dir,
                        max_height=item.max_height, audio_bitrate=item.audio_bitrate)
                    accepted.append({'url': url, 'id': task.id})
                except ValueError as exc:
                    skipped.append({'url': item.url[:250], 'reason': str(exc)[:250]})
        return {'accepted': accepted, 'skipped': skipped}

    @app.post('/api/formats')
    async def get_available_formats(req: FormatRequest):
        try:
            return await task_manager.media_engine.process_manager.list_video_formats(req.url)
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)[:500])

    # ========================================================================
    # Task Management Endpoints
    # ========================================================================
    
    @app.post('/api/media/snapshot')
    async def save_media_snapshot(snapshot: dict):
        """Refresh current visible media; never starts a download."""
        try:
            return media_snapshots.update(snapshot)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get('/api/media')
    async def list_detected_media():
        """Browser metadata; protected by the existing local API token."""
        return media_snapshots.list_items()

    @app.post('/api/task', response_model=TaskResponse)
    async def start_download(req: DownloadRequest, background_tasks: BackgroundTasks):
        """
        İndirme görevini başlat
        
        Request:
        {
            "url": "https://www.youtube.com/watch?v=...",
            "media_type": "video",
            "format_spec": "22",  # optional
            "output_dir": "C:/Downloads",  # optional
            "page_url": "https://www.youtube.com/watch?v=..."  # optional, YouTube gibi siteler için
        }
        
        Response:
        {
            "id": "task_abc123def456",
            "status": "pending",
            "phase": "queued",
            ...
        }
        """
        try:
            if not req.user_confirmed:
                raise HTTPException(status_code=409, detail='İndir onayı gerekli')
            if task_manager.updating:
                raise HTTPException(status_code=409, detail='Güncelleme sürüyor')
            if req.media_type not in ('video','audio','image','carousel','file'):
                raise HTTPException(422, 'Desteklenmeyen indirme türü')
            from urllib.parse import urlsplit
            logger.info('📥 Onaylı indirme: %s (%s)',
                        req.media_type, urlsplit(req.url).hostname)
            
            # Task oluştur (page_url'i iletilir)
            task = await task_manager.create_task(
                url=req.url,
                media_type=req.media_type,
                format_spec=req.format_spec,
                output_dir=req.output_dir,
                page_url=req.page_url,
                output_format=req.output_format,
                max_height=req.max_height,
                audio_bitrate=req.audio_bitrate,
                title=req.title,
                file_name=req.file_name,
                http_connections=req.http_connections,
                expected_sha256=req.expected_sha256,
            )
            
            logger.info(f'✅ Task oluşturuldu: {task.id}')
            
            return TaskResponse(
                id=task.id,
                url=task.url,
                title=task.title,
                media_type=task.media_type,
                output_dir=task.output_dir,
            format_spec=task.format_spec,
            output_format=task.output_format,
            max_height=task.max_height,
            audio_bitrate=task.audio_bitrate,
            page_url=task.page_url,
                status=task.status.value,
                phase=task.phase,
                progress=task.progress,
                bytes_received=task.bytes_received,
                total_bytes=task.total_bytes,
                message=task.message or 'Kuyrukta bekliyor',
                created_at=task.created_at.isoformat(),
            )
        
        except HTTPException:
            raise
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except Exception as e:
            logger.error(f'❌ Download başlatma hatası: {e}', exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get('/api/task/{task_id}', response_model=TaskResponse)
    async def get_task_status(task_id: str):
        """
        Görev durumunu sor
        
        Response:
        {
            "id": "task_abc123def456",
            "status": "downloading",
            "phase": "downloading",
            "progress": 45.5,
            "message": "İndiriliyor...",
            ...
        }
        """
        task = task_manager.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail='Task bulunamadı')
        
        return TaskResponse(
            id=task.id,
            url=task.url,
            title=task.title,
            media_type=task.media_type,
            output_dir=task.output_dir,
            format_spec=task.format_spec,
            output_format=task.output_format,
            max_height=task.max_height,
            audio_bitrate=task.audio_bitrate,
            page_url=task.page_url,
            file_name=task.file_name,
            http_connections=task.http_connections,
            status=task.status.value,
            phase=task.phase,
            progress=task.progress,
            bytes_received=task.bytes_received,
            total_bytes=task.total_bytes,
            message=task.message,
            created_at=task.created_at.isoformat(),
            started_at=task.started_at.isoformat() if task.started_at else None,
            completed_at=task.completed_at.isoformat() if task.completed_at else None,
            output_file=task.output_file,
            file_count=task.file_count,
            platform=task.platform,
            error=task.error,
            speed=task.speed,
            eta=task.eta,
        )
    
    @app.post('/api/task/{task_id}/resume')
    async def resume_task(task_id: str, req: dict):
        if req.get('user_confirmed') is not True:
            raise HTTPException(409, 'Devam Et onayı gerekli')
        try:
            return await task_manager.resume_task(task_id)
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.get('/api/settings/concurrency')
    async def get_concurrency():
        return {'workers':task_manager.workers_count,'min':1,'max':8}

    @app.post('/api/settings/concurrency')
    async def set_concurrency(req: dict):
        if req.get('user_confirmed') is not True:
            raise HTTPException(409,'Eşzamanlı indirme ayarı için kullanıcı onayı gerekli')
        try:
            return await task_manager.set_worker_count(req.get('workers'))
        except ValueError as exc:
            raise HTTPException(409,str(exc))

    @app.post('/api/task/{task_id}/move')
    async def move_pending_task(task_id: str, req: dict):
        if req.get('user_confirmed') is not True:
            raise HTTPException(409, 'Kuyruk sırası değiştirme onayı gerekli')
        try:
            return await task_manager.move_pending_task(task_id, req.get('direction'))
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.post('/api/task/{task_id}/pause')
    async def pause_task(task_id: str, req: dict):
        if req.get('user_confirmed') is not True:
            raise HTTPException(409, 'Duraklatma için kullanıcı onayı gerekli')
        if not await task_manager.pause_task(task_id):
            raise HTTPException(409, 'Bu indirme gerçek duraklatmayı desteklemiyor')
        return {'ok': True, 'task_id': task_id, 'status': 'paused'}

    @app.post('/api/task/{task_id}/retry')
    async def retry_task(task_id: str, req: dict):
        if req.get('user_confirmed') is not True:
            raise HTTPException(409, 'Yeniden indirme için kullanıcı onayı gerekli')
        try:
            return await task_manager.retry_task(task_id)
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.post('/api/update/prepare')
    async def prepare_update():
        async with task_manager.lock:
            if any(t.status.value in ('pending', 'downloading', 'processing') for t in task_manager.tasks.values()):
                raise HTTPException(409, 'Aktif görev var; güncelleme engellendi')
            task_manager.updating = True
        return {'ready': True}

    @app.post('/api/update/abort')
    async def abort_update():
        task_manager.updating = False
        return {'ok': True}

    @app.post('/api/task/{task_id}/cancel')
    async def cancel_task(task_id: str):
        """
        Görevi iptal et
        
        Response:
        {
            "ok": true,
            "task_id": "task_abc123def456"
        }
        """
        success = await task_manager.cancel_task(task_id)
        if not success:
            raise HTTPException(status_code=404, detail='Task bulunamadı veya iptal edilemez')
        
        logger.info(f'✅ Task iptal edildi: {task_id}')
        return {'ok': True, 'task_id': task_id}
    
    @app.get('/api/tasks', response_model=List[TaskResponse])
    async def list_tasks(status: Optional[str] = None):
        """
        Tüm task'ları listele (opsiyonel status filtresi)
        
        Query params:
        - status: 'pending', 'downloading', 'processing', 'completed', 'failed', 'cancelled'
        
        Response: TaskResponse[]
        """
        tasks = await task_manager.list_tasks(status=status)
        
        result = []
        for task_dict in tasks:
            result.append(TaskResponse(
                id=task_dict['id'],
                url=task_dict['url'],
                title=task_dict.get('title'),
                media_type=task_dict['media_type'],
                output_dir=task_dict.get('output_dir'),
                format_spec=task_dict.get('format_spec'),
                output_format=task_dict.get('output_format'),
                max_height=task_dict.get('max_height'),
                audio_bitrate=task_dict.get('audio_bitrate'),
                page_url=task_dict.get('page_url'),
                file_name=task_dict.get('file_name'),
                http_connections=task_dict.get('http_connections'),
                queue_position=task_dict.get('queue_position'),
                status=task_dict['status'],
                phase=task_dict['phase'],
                progress=task_dict['progress'],
                bytes_received=task_dict['bytes_received'],
                total_bytes=task_dict['total_bytes'],
                message=task_dict['message'],
                created_at=task_dict['created_at'],
                started_at=task_dict['started_at'],
                completed_at=task_dict['completed_at'],
                output_file=task_dict['output_file'],
                file_count=task_dict['file_count'],
                platform=task_dict['platform'],
                error=task_dict['error'],
                speed=task_dict.get('speed'), eta=task_dict.get('eta'),
            ))
        
        return result
    
    # ========================================================================
    # Utility Endpoints
    # ========================================================================
    
    @app.post('/api/cleanup')
    async def cleanup_old_tasks(max_age_hours: int = 24):
        """
        Eski task'ları temizle
        
        Query params:
        - max_age_hours: 24 (default)
        
        Response:
        {
            "ok": true,
            "deleted": 5
        }
        """
        await task_manager.cleanup_old_tasks(max_age_hours=max_age_hours)
        logger.info(f'✅ Cleanup tamamlandı: max_age={max_age_hours}h')
        return {'ok': True}
    
    # ========================================================================
    # Exception Handlers
    # ========================================================================
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request, exc: HTTPException):
        """HTTP exception handler"""
        logger.warning(f'HTTP {exc.status_code}: {exc.detail}')
        return JSONResponse(
            status_code=exc.status_code,
            content={
                'error': 'HTTP Error',
                'status_code': exc.status_code,
                'detail': exc.detail,
            },
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request, exc: Exception):
        """Global exception handler"""
        logger.error(f'❌ API hatası: {exc}', exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                'error': 'Sunucu hatası',
                'detail': str(exc),
            },
        )
    
    return app
