# Kapcatch bundled tools

- yt-dlp 2026.10.26: https://github.com/yt-dlp/yt-dlp — Unlicense; bundled optional libraries retain their own licenses.
- yt-dlp-ejs 0.8.0: https://github.com/yt-dlp/ejs — Unlicense.
- FFmpeg/ffprobe 9.0.2 full build, existing Gyan Windows installation: https://www.gyan.dev/ffmpeg/builds/ ; upstream source https://ffmpeg.org/releases/ . The supplied build's license is in FFmpeg-LICENSE.txt. Build configuration can be read with `ffmpeg.exe -buildconf`.
- Deno 2.9.8: https://github.com/denoland/deno — MIT; third-party notices: https://github.com/denoland/deno/blob/main/third_party/README.md .
- Python 3.13.15 / CPython: https://docs.python.org/3.13/license.html .
- PyInstaller: https://pyinstaller.org/en/stable/license.html .

Python package metadata and actual build versions are recorded in RELEASE-INFO.json. Rebuild prerequisites are listed in prism-engine/requirements.txt and prism-extension/package-lock.json.

- curl-cffi 0.17.0: https://github.com/lexiforest/curl_cffi — MIT; bundled libcurl and dependencies retain their own notices.
- gallery-dl 1.32.19: https://github.com/mikf/gallery-dl — GPL-2.0.
