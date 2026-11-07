"""Validate a local, existing, writable destination before queueing media."""
import os
import tempfile
from pathlib import Path

def validate_folder(value):
    if not isinstance(value, str) or not value or '\x00' in value:
        raise ValueError('Kayıt klasörü seçin')
    p = Path(value).expanduser()
    if not p.is_absolute() or value.startswith(('\\\\', '//')):
        raise ValueError('Yerel ve mutlak bir klasör seçin')
    try:
        p = p.resolve(strict=True)
    except OSError as exc:
        raise ValueError('Klasör bulunamadı veya doğrulanamıyor') from exc
    if not p.is_dir():
        raise ValueError('Kayıt yolu klasör değil')
    if os.name == 'nt':
        blocked = [os.environ.get(k) for k in ('SystemRoot','ProgramFiles','ProgramFiles(x86)','ProgramData')]
        if any(p.is_relative_to(Path(x).resolve()) for x in blocked if x):
            raise ValueError('Sistem klasörü seçilemez')
        if str(p).startswith('\\\\'):
            raise ValueError('Ağ klasörü seçilemez')
    try:
        with tempfile.TemporaryFile(dir=p):
            pass
    except OSError as exc:
        raise ValueError('Klasöre yazılamıyor') from exc
    return str(p)
