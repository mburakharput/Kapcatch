# Kapcatch — Değişiklik geçmişi

## Geliştirme dalı — 16 Kasım 2026 (henüz yayımlanmadı)

- PackPilot derleme sözleşmesi: zorunlu `-Version`, özelleştirilebilir yayıncı/ürün/açıklama/simge, Windows EXE kaynakları ve tarayıcı manifest sürümü
- Kapcatch uygulama derlemesi yalnızca `dist/` bileşenlerini üretir; Setup oluşturma, Ed25519 imzalama ve yayınlama PackPilot'a aittir
- Kaynak/kurucu testlerindeki eski `SHA256SUMS.txt`, sabit eklenti sürümü ve çevrim içi/çevrim dışı dosya listesi beklentileri yeni mimariye uyarlandı
- Unicode Windows sürüm açıklaması testi ve eksik TypeScript araçlarını kilitli npm bağımlılıklarıyla tamamlama düzeltmeleri
- Ürün adı ve açıklamalar Kapcatch altında birleştirildi; artık kullanılmayan eski masaüstü dosyaları ve depodaki tarihî ZIP kaldırıldı
- Eski kurulum verilerini koruyan protokol ve kayıt anahtarları geçiş tamamlanana kadar değiştirilmez
- Güncel kaynak, derleme, uyumluluk ve kabul belgeleri yeniden düzenlendi

## Kapcatch 0.4.0 RC1 — Geliştirme dönemi

- PySide6 masaüstü, açık/koyu tema, medya kartları ve görünür medya algılama
- Chrome/Edge medya denetimleri; seçilmiş medyada GIF, MP4 kesiti ve PNG kare çıkarma
- İndirme/kalite/klasör seçimi, kuyruk, geçmiş, hız ve durum takibi
- HTTPS görsel indirme, fotoğraf ZIP, medya önizlemesi ve seçili platform bağlantıları
- İzinli işlemler, güvenli motor durdurma, SHA-256 doğrulama ve Ed25519 güncelleme sözleşmesi
- Kaynak testleri, eklenti birim testleri ve güvenlik kontrolleri

## Kapcatch 0.3.0 — Önceki temel sürüm

YouTube/Shorts ve X gönderisi algılama, görsel ZIP, motor ilerleme bilgisi ve Windows dağıtımının önceki temel sürümü. Bu sürümün ayrıntıları tarihî yayın kayıtlarında tutulur; eski paketler güncel kaynak ağacına dahil edilmez.

## Sürekli korunan ilkeler

- Medya algılanması otomatik indirme anlamına gelmez; indirme açık kullanıcı eylemi gerektirir.
- DRM aşma, izinsiz platform erişimi veya tarayıcı güvenlik onaylarını atlama yoktur.
- `com.prism.manager`, `KLIPIVO_HOME`, `X-Prism-Token` ve eski saklama anahtarları yalnızca mevcut kurulum uyumluluğu nedeniyle korunur.
- PackPilot son yayımlama öncesinde açık kullanıcı onayı ister.
