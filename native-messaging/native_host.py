"""Windows Native Messaging stdio bridge. The packaged executable remains prism-native-host.exe for bridge compatibility."""
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
TOKEN = Path(os.environ.get('KLIPIVO_HOME', str(Path.home() / '.prism'))) / 'engine-token'
PORT = int(os.environ.get('KLIPIVO_PORT', '9999'))
BASE = f'http://127.0.0.1:{PORT}'
from bridge_contract import BRIDGE_PROTOCOL_VERSION, BRIDGE_MISMATCH_ERROR

def request(method, route, payload=None):
    if not route.startswith('/api/'):
        raise ValueError('Invalid API path')
    def perform():
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {'X-Prism-Token': TOKEN.read_text(encoding='ascii').strip()}
        if body is not None:
            headers['Content-Type'] = 'application/json'
        req = Request(BASE + route, data=body, headers=headers, method=method)
        try:
            with urlopen(req, timeout=65 if route == '/api/formats' else 10) as response:
                return json.load(response)
        except HTTPError as exc:
            if route == '/api/formats' and exc.code == 404:
                raise RuntimeError('Çalışan motorda biçim sorgusu bulunamadı. Eski motoru kapatıp Kapcatch’i açın.') from exc
            try:
                detail = json.loads(exc.read(4096)).get('detail')
            except (ValueError, AttributeError):
                detail = None
            if isinstance(detail, str):
                raise RuntimeError(detail) from exc
            raise
    try:
        return perform()
    except HTTPError:
        raise
    except (URLError, FileNotFoundError):
        if (ROOT / '.updating').exists():
            raise RuntimeError('Güncelleme sürüyor')
        motor = ROOT / 'prism-motor.exe'
        if not motor.is_file():
            raise RuntimeError('Yerel motor kurulu değil')
        subprocess.Popen([str(motor), '--host', '127.0.0.1', '--port', str(PORT)], cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for _ in range(25):
            time.sleep(.2)
            try:
                return perform()
            except HTTPError:
                raise
            except (URLError, FileNotFoundError):
                continue
        raise RuntimeError('Yerel motor başlatılamadı')

def dispatch(msg):
    kind = msg.get('type')
    if kind == 'default_folder':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
            downloads = winreg.QueryValueEx(key, '{374DE290-123F-4565-9164-39C4925E467B}')[0]
        from folder_policy import validate_folder
        return {'path': validate_folder(os.path.expandvars(downloads))}
    if kind == 'video_tool':
        if msg.get('userConfirmed') is not True:
            raise ValueError('Video düzenleme için kullanıcı onayı gerekli')
        from video_tools import process_video
        if msg.get('sourceMode') == 'social':
            from social_video_tools import process_social_video
            download_dir = dispatch({'type': 'default_folder'})['path']
            return process_social_video(msg, output_dir=Path(download_dir))
        task_id = msg.get('taskId')
        if task_id is not None:
            if (not isinstance(task_id, str) or len(task_id) > 128 or
                not all(ch.isalnum() or ch in '_-' for ch in task_id)):
                raise ValueError('Geçersiz video görev kimliği')
            task = request('GET', '/api/task/' + task_id)
            if (not isinstance(task, dict) or task.get('status') != 'completed'
                    or task.get('media_type') != 'video'
                    or not isinstance(task.get('output_file'), str)):
                raise ValueError('Tamamlanmış bir video indirmesi seçin')
            from pathlib import Path
            source = Path(task['output_file'])
            return process_video(msg, choose_file=lambda: source)
        return process_video(msg)
    if kind == 'archive_images':
        from image_archive import archive_images
        return archive_images(msg)
    if kind == 'pick_folder':
        from folder_picker import pick_folder
        return {'path': pick_folder()}
    if kind == 'validate_folder':
        from folder_picker import validate_folder
        return {'path': validate_folder(msg.get('path', ''))}
    if kind == 'health':
        # Protected endpoint ensures the bridge and motor both work
        health = request('GET','/api/health')
        if isinstance(health, dict):
            return {**health, 'bridge_protocol_version': BRIDGE_PROTOCOL_VERSION, 'supports_formats': True, 'supports_media_snapshots': True, 'supports_video_tools': True, 'supports_social_video_tools': True}
        return health
    if kind == 'bridge_info':
        return {'bridge_protocol_version': BRIDGE_PROTOCOL_VERSION, 'supports_formats': True,
                'supports_media_snapshots': True, 'supports_video_tools': True}
    if kind == 'media_snapshot':
        snapshot = msg.get('snapshot')
        if not isinstance(snapshot, dict):
            raise ValueError('Geçersiz medya verisi')
        return request('POST', '/api/media/snapshot', snapshot)
    if kind == 'formats':
        page_url = msg.get('pageUrl', '')
        if not isinstance(page_url, str) or not page_url.startswith('https://'):
            raise ValueError('Geçersiz sayfa bağlantısı')
        return request('POST','/api/formats', {'url':page_url})
    if kind == 'download':
        media = msg.get('media') or {}
        if msg.get('userConfirmed') is not True:
            raise ValueError('İndir onayı gerekli')
        url = media.get('url','')
        if isinstance(url, str) and url.startswith('blob:'):
            url = msg.get('pageUrl', '')
        if not isinstance(url,str) or not url.startswith(('https://','http://')):
            raise ValueError('Geçersiz medya bağlantısı')
        mtype=media.get('type','video')
        if mtype not in ('video','audio','image','carousel','file'):
            raise ValueError('Geçersiz medya türü')
        
        # pageUrl: YouTube gibi korumalı sitelerden indirmeler için gerekli
        page_url = msg.get('pageUrl', '')
        if not isinstance(page_url, str):
            page_url = ''
        
        payload = {
            'user_confirmed': True,
            'output_dir': media.get('output_dir'),
            'url': url,
            'title': str(media.get('title') or '')[:240],
            'media_type': mtype,
            'format_spec': media.get('format_spec'),
            'output_format': media.get('output_format', 'mp4'),
            'max_height': media.get('max_height'),
            'audio_bitrate': media.get('audio_bitrate'),
            'file_name': media.get('file_name'),
            'http_connections': media.get('http_connections', 4),
            'expected_sha256': media.get('expected_sha256'),
        }
        if page_url:
            payload['page_url'] = page_url
        
        return request('POST', '/api/task', payload)
    if kind in ('status','cancel','resume','pause','retry','move'):
        task=msg.get('taskId','')
        if not isinstance(task,str) or len(task)>128 or not all(c.isalnum() or c in '_-' for c in task):
            raise ValueError('Geçersiz görev kimliği')
        route='/api/task/'+task
        if kind=='cancel':route+='/cancel'
        if kind == 'move':
            if msg.get('userConfirmed') is not True:
                raise ValueError('Kuyruk sırası değiştirme onayı gerekli')
            direction = msg.get('direction')
            if direction not in ('up','down','first'):
                raise ValueError('Geçersiz kuyruk yönü')
            return request('POST', route+'/move',
                           {'user_confirmed':True,'direction':direction})
        if kind in ('pause','retry'):
            if msg.get('userConfirmed') is not True:
                raise ValueError('İşlem için kullanıcı onayı gerekli')
            return request('POST', route+'/'+kind, {'user_confirmed':True})
        if kind == 'resume':
            if msg.get('userConfirmed') is not True:
                raise ValueError('Devam Et onayı gerekli')
            return request('POST', route+'/resume', {'user_confirmed':True})
        return request('POST' if kind=='cancel' else 'GET',route)
    raise ValueError('Bilinmeyen işlem')

def run():
    while True:
        head=sys.stdin.buffer.read(4)
        if not head:return
        length=struct.unpack('<I',head)[0]
        if length<1 or length>1024*1024:return
        raw=sys.stdin.buffer.read(length)
        if len(raw)!=length:return
        try:
            result={'ok':True,'data':dispatch(json.loads(raw))}
        except (Exception) as exc:
            # Never include API credentials in errors
            result={'ok':False,'error':str(exc)[:240]}
        encoded=json.dumps(result,ensure_ascii=False).encode('utf-8')
        sys.stdout.buffer.write(struct.pack('<I',len(encoded))+encoded)
        sys.stdout.buffer.flush()

if __name__=='__main__':
    run()
