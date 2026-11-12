"""FFmpeg video tools invoked only after an explicit native user request.

The user chooses a local video through the Windows OpenFileDialog; webpage
code cannot pass filesystem paths. No shell=True or remote media fetch.
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
ALLOWED_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v"}
MAX_DURATION = 30.0
MAX_FILE_BYTES = 8 * 1024 * 1024 * 1024
MAX_SECONDS = 24 * 3600


def validate_edit_request(message: dict):
    if message.get("userConfirmed") is not True:
        raise ValueError("Video düzenleme için kullanıcı onayı gerekli")
    operation = message.get("operation")
    if operation not in ("gif", "clip", "frame"):
        raise ValueError("Bilinmeyen video işlemi")
    start = message.get("start")
    end = message.get("end")
    if (not isinstance(start, (int, float)) or isinstance(start, bool)
            or not math.isfinite(start) or not 0 <= start < MAX_SECONDS):
        raise ValueError("Başlangıç saniyesi geçersiz")
    if operation != "frame":
        if (not isinstance(end, (int, float)) or isinstance(end, bool)
                or not math.isfinite(end) or not start < end <= MAX_SECONDS
                or end - start > MAX_DURATION):
            raise ValueError("Video kesiti 0–30 saniye aralığında olmalı")
    fps = message.get("fps", 12)
    width = message.get("width", 480)
    if not isinstance(fps, int) or isinstance(fps, bool) or fps not in (8, 12, 15, 20):
        raise ValueError("Kare hızı desteklenmiyor")
    if not isinstance(width, int) or isinstance(width, bool) or width not in (320, 480, 640, 960):
        raise ValueError("Çözünürlük desteklenmiyor")
    return operation, float(start), float(end) if operation != "frame" else None, fps, width


def select_video_file() -> Path | None:
    # PowerShell script is constant, not interpolated with user-controlled data.
    script = r"""Add-Type -AssemblyName System.Windows.Forms
$d = New-Object System.Windows.Forms.OpenFileDialog
$d.Title = 'Kapcatch - İşlenecek videoyu seç'
$d.Filter = 'Video dosyaları|*.mp4;*.mkv;*.webm;*.mov;*.avi;*.m4v'
$d.CheckFileExists = $true
if($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
  [Console]::Write($d.FileName)
}
$d.Dispose()
"""
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-STA", "-Command", script],
        capture_output=True, timeout=300,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True,
    )
    path = proc.stdout.decode("utf-8-sig").strip()
    return Path(path).resolve() if path else None


def build_ffmpeg_command(ffmpeg: Path, source: Path, output: Path, operation: str,
                         start: float, end: float | None, fps: int, width: int) -> list[str]:
    args = [str(ffmpeg), "-hide_banner", "-nostdin", "-loglevel", "error", "-n",
            "-ss", str(start), "-i", str(source)]
    if operation == "frame":
        return args + ["-frames:v", "1", str(output)]
    duration = end - start
    args += ["-t", str(duration)]
    if operation == "gif":
        filters = (
            f"fps={fps},scale={width}:-1:flags=lanczos,"
            "split[base][palettein];[palettein]palettegen=max_colors=128[pal];"
            "[base][pal]paletteuse=dither=bayer:bayer_scale=3"
        )
        return args + ["-filter_complex", filters, "-loop", "0", str(output)]
    return args + [
        "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-movflags", "+faststart", str(output),
    ]


def process_video(message: dict, *, choose_file=None, runner=None, binary=None, output_dir=None):
    operation, start, end, fps, width = validate_edit_request(message)
    source = (choose_file or select_video_file)()
    if source is None:
        return {"cancelled": True}
    source = Path(source)
    if not source.is_file() or source.is_symlink() or source.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Desteklenen yerel video dosyası seçilmeli")
    if not 0 < source.stat().st_size <= MAX_FILE_BYTES:
        raise ValueError("Video dosyası boyut sınırını aşıyor")
    ffmpeg = Path(binary) if binary else ROOT / "ffmpeg.exe"
    if not ffmpeg.is_file():
        # During development the EXE may be available in the user's PATH.
        import shutil
        tool = shutil.which("ffmpeg")
        if not tool:
            raise RuntimeError("FFmpeg bulunamadı; Kapcatch kurulumunu onarın")
        ffmpeg = Path(tool)
    ext = {"gif": ".gif", "clip": ".mp4", "frame": ".png"}[operation]
    # Unique filename avoids overwriting any existing user media.
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", source.stem)[:75]
    folder = Path(output_dir).resolve() if output_dir is not None else source.parent
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Kayıt klasörü bulunamadı")
    destination = folder / f"{filename}-kapcatch-{uuid.uuid4().hex[:8]}{ext}"
    command = build_ffmpeg_command(ffmpeg, source, destination, operation, start, end, fps, width)
    try:
        finished = (runner or subprocess.run)(
            command, capture_output=True, timeout=180, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if finished.returncode != 0 or not destination.is_file() or destination.stat().st_size == 0:
            error = (finished.stderr or b"").decode("utf-8", errors="replace")[-350:]
            raise RuntimeError("FFmpeg dönüşümü başarısız: " + error)
        return {"ok": True, "path": str(destination), "operation": operation}
    except (Exception):
        destination.unlink(missing_ok=True)
        raise
