<p align="center">
  <img src="branding/kapcatch.png" alt="Kapcatch Logo" width="96" height="96" />
</p>

<h1 align="center">Kapcatch</h1>

<p align="center">
  <strong>Chrome/Edge tarayıcı eklentisiyle eşleşerek çalışan, video, ses ve görselleri yalnızca kullanıcı onayıyla yöneten Windows medya indirme uygulaması.</strong>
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

## Öne Çıkan Özellikler

- **Akıllı Medya Algılama (Onaylı İndirme):** YouTube, X/Twitter, Instagram, TikTok ve desteklenen web sayfalarındaki görünür medyaları algılar; **kullanıcı onayı olmadan indirme başlatmaz**.
- **Esnek Biçim & Kalite Seçimi:** MP4, MKV, WebM, MP3 ve M4A formatlarında kalite/akış seçimi (`yt-dlp` / `gallery-dl` tabanlı yerel motor).
- **Toplu Görsel & ZIP Dışa Aktarma:** Tek görsel veya seçilen çoklu görselleri tek seferde ZIP olarak paketleme.
- **Kesit & Kare Çıkarma:** Video oynatma kontrolleri, GIF/MP4 kesiti ve PNG kare yakalama.
- **İndirme Kuyruğu & Modern Arayüz:** Canlı hız, ilerleme, indirme geçmişi, açık/koyu tema ve Chrome/Edge yerel mesajlaşma (Native Messaging) köprüsü.

---

## Proje Yapısı

```text
Kapcatch/
├── desktop/            # PySide6 masaüstü arayüzü (kapcatch_qt.py)
├── prism-engine/       # Yerel medya işleme ve indirme motoru
├── prism-extension/    # Chrome / Edge React + TypeScript tarayıcı eklentisi
├── native-messaging/   # Tarayıcı ↔ Masaüstü yerel iletişim köprüsü
├── protocol/           # İletişim protokolü şemaları
├── installer/          # Uygulama derleme ve kurulum yardımcıları
├── branding/           # Uygulama simgeleri ve marka varlıkları
├── tests/              # Regresyon testleri
└── Başlat.bat          # Hızlı başlatıcı
```

---

## İndirme & Dağıtım

Yayınlanmış Windows paketleri için [Software Releases](https://github.com/mburakharput/Software-Releases) deposunu ziyaret edin.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
