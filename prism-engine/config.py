"""
Prism Motor — Konfigürasyon
"""

import os
from pathlib import Path

# Dizinler
PROJECT_ROOT = Path(__file__).parent
DOWNLOAD_DIR = Path.home() / 'Downloads'
STATE_DIR = Path(os.environ.get('KLIPIVO_HOME', str(Path.home() / '.prism')))
CACHE_DIR = STATE_DIR / 'cache'
LOGS_DIR = STATE_DIR / 'logs'

# Çalışan ayarları
CONCURRENT_WORKERS = 4
TASK_TIMEOUT = 3600  # 1 saat
CHUNK_SIZE = 65536  # 64KB

# yt-dlp ayarları
YT_DLP_SOCKET_TIMEOUT = 30
YT_DLP_RETRIES = 3
YT_DLP_CONCURRENT_FRAGMENTS = 8
YT_DLP_EXTRACT_AUDIO = False  # Ses ayrı indirme yapacağız

# FFmpeg
FFMPEG_TIMEOUT = 600  # 10 dakika
FFMPEG_LOG_LEVEL = 'info'  # 'quiet', 'panic', 'error', 'warning', 'info', 'verbose', 'debug'

# HTTP API
API_HOST = 'localhost'
API_PORT = 9999
API_TITLE = 'Prism Download Manager API'
API_VERSION = '0.4.0'

# Cleanup otomatiği
AUTO_CLEANUP_ENABLED = True
AUTO_CLEANUP_AGE_DAYS = 7  # 7 günden eski geçmiş yaz

# Türkçe mesajlar
MESSAGES = {
    'success': 'Başarılı',
    'downloading': 'İndiriliyor',
    'processing': 'İşleniyor',
    'merging': 'Birleştiriliyor',
    'completed': 'Tamamlandı',
    'failed': 'Başarısız',
    'cancelled': 'İptal edildi',
    'error_url_not_supported': 'Bu URL desteklenmiyor',
    'error_permission_denied': 'İzin reddedildi',
    'error_network': 'Ağ hatası',
    'error_timeout': 'Zaman aşımı',
    'error_unknown': 'Bilinmeyen hata',
}

# Sürüm
VERSION = API_VERSION

# Directoryleri oluştur
CACHE_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
