#!/usr/bin/env python3
"""
Kapcatch — Yerel Media Engine
Windows-tabanlı yt-dlp + gallery-dl + FFmpeg entegrasyonu

Çalıştırma:
  python main.py                        # Development (http://localhost:9999)
  python main.py --host 127.0.0.1       # Localhost only
  python main.py --port 9998            # Custom port

Kayıt (Windows):
  powershell -File ../native-messaging/register-native-host.ps1 -Install
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).parent
if getattr(sys, 'frozen', False):
    os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', '')
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('prism.motor')


def main():
    from core.task_manager import TaskManager
    from api.server import create_app
    from security import get_token
    import config

    parser = argparse.ArgumentParser(
        description='Kapcatch — Yerel Motor',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--host', type=str, default='127.0.0.1',
                        help='API server host (default: localhost)')
    parser.add_argument('--port', type=int, default=9999,
                        help='API server port (default: 9999)')
    parser.add_argument('--workers', type=int, default=None,
                        help='Eşzamanlı indirme sayısı 1–8 (varsayılan: kayıtlı ayar veya 4)')
    parser.add_argument('--download-dir', type=str, default=None,
                        help='Default download directory')
    parser.add_argument('--log-level', type=str, default='INFO',
                        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
                        help='Logging level')
    parser.add_argument('--dev', action='store_true',
                        help='Development mode (reload on changes)')

    args = parser.parse_args()

    if args.workers is not None and not 1 <= args.workers <= 8:
        parser.error('Eşzamanlı indirme sayısı 1–8 arasında olmalı')
    if args.host not in ('127.0.0.1',):
        parser.error('Güvenlik: motor sadece loopback üzerinde dinleyebilir')

    # Both native clients need the token before their first request.
    get_token()

    # Logging: rotating technical evidence, with signed links and tokens masked.
    from logging.handlers import RotatingFileHandler
    from core.safe_logging import SafeFormatter
    formatter = SafeFormatter('[%(asctime)s] %(name)s - %(levelname)s - %(message)s')
    for existing in logging.root.handlers:
        existing.setFormatter(formatter)
    file_log = RotatingFileHandler(config.LOGS_DIR / 'kapcatch-motor.log',
                                   maxBytes=4*1024*1024, backupCount=4, encoding='utf-8')
    file_log.setFormatter(formatter)
    logging.root.addHandler(file_log)
    logging.root.setLevel(getattr(logging, args.log_level))
    logger.info(f'Kapcatch starting...')

    # Config
    if args.download_dir:
        config.DOWNLOAD_DIR = Path(args.download_dir)
    # Task manager must exist before its effective worker count is read.
    task_manager = TaskManager(workers=args.workers)
    config.CONCURRENT_WORKERS = task_manager.workers_count

    # FastAPI app
    app = create_app(task_manager)
    
    # Startup event — worker pool'u başlat
    @app.on_event('startup')
    async def startup():
        await task_manager.start()
    
    # Shutdown event
    @app.on_event('shutdown')
    async def shutdown():
        task_manager.shutdown()

    # Run
    try:
        import uvicorn
        logger.info(f'🚀 Sunucu başlıyor: http://{args.host}:{args.port}')
        logger.info(f'📁 İndirme dizini: {config.DOWNLOAD_DIR}')
        logger.info(f'⚙️  Worker sayısı: {task_manager.workers_count}')
        logger.info(f'📝 Log seviyesi: {args.log_level}')
        
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            log_level=args.log_level.lower(),
            reload=args.dev,
        )
    except KeyboardInterrupt:
        logger.info('Kapatılıyor...')
        task_manager.shutdown()
        sys.exit(0)
    except Exception as e:
        logger.error(f'❌ Motor hatası: {e}', exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    if '--yt-dlp-cli' in sys.argv:
        # Child process mode in the frozen motor; never start FastAPI here.
        from yt_dlp import main as yt_dlp_main
        sys.argv = ['yt-dlp'] + [arg for arg in sys.argv[1:] if arg != '--yt-dlp-cli']
        yt_dlp_main()
    elif '--gallery-dl-cli' in sys.argv:
        from gallery_dl import main as gallery_dl_main
        sys.argv = ['gallery-dl'] + [arg for arg in sys.argv[1:] if arg != '--gallery-dl-cli']
        gallery_dl_main()
    else:
        main()
