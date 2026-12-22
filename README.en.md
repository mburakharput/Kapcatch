<p align="center">
  <img src="branding/kapcatch.png" alt="Kapcatch Logo" width="96" height="96" />
</p>

<h1 align="center">Kapcatch</h1>

<p align="center">
  <strong>A Windows media download application that works with a Chrome/Edge browser extension and manages videos, audio, and images only with user approval.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PySide6-Qt6-41CD52?logo=qt&logoColor=white" alt="PySide6" />
  <img src="https://img.shields.io/badge/Extension-React%20%2B%20TS-61DAFB?logo=react&logoColor=black" alt="React TypeScript" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/License-MIT-indigo" alt="MIT License" />
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Dil-Türkçe-E30A17?style=for-the-badge" alt="Türkçe" /></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/Language-English-2563EB?style=for-the-badge" alt="English" /></a>
</p>

---

## Key Features

- **Smart Media Detection (Approved Downloads):** Detects visible media on YouTube, X/Twitter, Instagram, TikTok, and supported web pages; **never starts downloads without user approval**.
- **Flexible Format & Quality Selection:** Quality and stream selection in MP4, MKV, WebM, MP3, and M4A formats (local engine based on `yt-dlp` / `gallery-dl`).
- **Batch Image & ZIP Export:** Package a single image or multiple selected images into a ZIP archive in one operation.
- **Clip & Frame Extraction:** Video playback controls, GIF/MP4 clips, and PNG frame capture.
- **Download Queue & Modern Interface:** Live speed, progress, download history, light/dark themes, and a Chrome/Edge Native Messaging bridge.

---

## Project Structure

```text
Kapcatch/
├── desktop/            # PySide6 desktop interface (kapcatch_qt.py)
├── prism-engine/       # Local media processing and download engine
├── prism-extension/    # Chrome / Edge React + TypeScript browser extension
├── native-messaging/   # Browser ↔ desktop native communication bridge
├── protocol/           # Communication protocol schemas
├── installer/          # Application build and installation utilities
├── branding/           # Application icons and brand assets
├── tests/              # Regression tests
└── Başlat.bat          # Quick launcher
```

---

## Download & Distribution

Visit the [Software Releases](https://github.com/mburakharput/Software-Releases) repository for published Windows packages.

---

## License

This project is licensed under the [MIT License](LICENSE).
