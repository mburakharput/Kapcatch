"""Per-user local API credential. Never expose the credential to web pages."""
import os
import secrets
from pathlib import Path

TOKEN_PATH = Path(os.environ.get('KLIPIVO_HOME', str(Path.home() / '.prism'))) / 'engine-token'

def get_token() -> str:
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not TOKEN_PATH.exists():
        try:
            fd = os.open(str(TOKEN_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w', encoding='ascii') as file:
                file.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return TOKEN_PATH.read_text(encoding='ascii').strip()
