## Kaynak başlatıcı — 10099 port çakışması

- Windows `Başlat.bat`/`installer/test-windows.ps1`: işlem yolu, CLI ve token ile kimliği doğrulanan aynı kaynak motorunu yeniden kullanır.
- Diğer port sahiplerine dokunmadan boş loopback port ve farklı test veri klasörü ile başlar; mevcut indirmeleri veya başka süreçleri sonlandırmaz.
- Başlatılan motorun PID ve kimlik doğrulamalı sağlık yanıtı kontrol edilir; kaynak doğrulama ve kapatma politikası korunur.
- Windows süreç davranışının canlı kabulü henüz gereklidir.

## 20 Kasım 2026 — Alt süreç ağ koruması (kaynak, yayımlanmadı)

- `gallery-dl` bağlantıları iş başına SSRF proxy ile yönlendirildi.
- Kapcatch tarafından doğrudan çağrılan FFmpeg işlerinde yerel `file,pipe` protokolleri ile sınırlama ve kaçış argümanı reddi eklendi.
- Alt süreç koruma testleri eklendi; tam Windows WFP izolasyonu ayrı açık kabul maddesidir.

# Kapcatch — Değişiklik geçmişi

## 20 Kasım 2026 — Temiz kaynak teslimi (yayımlanmadı)

- Tekrar eden aşama/kabul Markdown dosyaları üç konu belgesinde birleştirildi; lisans, PackPilot, imza ve uyumluluk belgeleri ayrı korundu.
- `Başlat.bat` dosyasının kaynak ZIP içindeki bozulmuş Unicode adı düzeltildi.
- Kod, testler, eklenti, köprü, PackPilot yardımcıları ve kullanıcı veri formatları değiştirilmedi.
- Bu kaynak temizliği yayın veya EXE oluşturma anlamına gelmez.


## Geliştirme dalı — 16 Kasım 2026 (henüz yayımlanmadı)

### Kaynak sadeleştirme

- İki geçici test hata günlüğü ve artık kullanılmayan el ile tetiklenen, eksik kapsamlı GitHub Actions dosyası kaynak paketinden çıkarıldı.
- Eski motor API uç noktalarına, açık port 9999'a veya harici internet indirmelerine dayanan üç otomatik çalıştırılmayan test dosyası kaldırıldı; güncel yerel HTTP, motor, indirme/izin ve güvenlik regresyonları korundu.
- Eski `test_release_static.py` dosyasındaki geçerli statik kontroller güncel `test_brand_consistency.py` içine taşındı; sürümü sabit `0.4.0` sayan beklenti kaldırıldı.
- Daha önce test zincirine katılmayan `test_image_archive.py` güvenlik testi `verify-source.ps1` doğrulamasına eklendi.
- İki örtüşen kurucu/PackPilot belge dosyası `docs/BUILD-AND-RELEASE.md` altında birleştirildi; gerçek anahtar ve imza güvenliği belgeleri ayrı tutuldu.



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

## 20 Kasım 2026 — yt-dlp ağ geçidi güvenlik iyileştirmesi

- Biçim, oynatma listesi ve indirme yt-dlp süreçlerine ayrı loopback HTTP CONNECT proxy eklendi.
- Her bağlantı öncesinde bütün DNS yanıtlarının genel IP olması zorunlu; soket bağlantısı denetlenen IP'ye sabitlenir.
- Özel/yerel/rezerve IP, standart dışı port ve proxy argümanı değiştirme girişimleri engellenir.
- Çalışan testlerin iptal zamanlama varsayımı başlatma olayıyla güncellendi.
- **Tam sandbox değildir:** FFmpeg, JS, gallery-dl veya proxy'yi aşan bağlantılar için OS izolasyonu ayrı kabul maddesi olarak sürmektedir.

- Güvenlik: yt-dlp ek parametrelerinde harici indirici/komut çalıştırma seçenekleri reddedilir; normal HTTP/DASH/HLS indirmelerinde native indirici tercih edilerek korumalı proxy politikası tutarlı uygulanır. Windows WFP/AppContainer zorunlu izolasyonu henüz mevcut değildir.

- Windows ağ izolasyonu araştırması: ayrı yardımcı yürütülebilir dosyalara yönelik, varsayılan olarak yalnızca durum gösteren, yönetici onaylı deneysel firewall kural betiği (`installer/network-isolation.ps1`) ve kontrat testleri eklendi. **Tam Windows süreç/alt süreç izolasyonu henüz tamamlanmadı; varsayılan indirme davranışı değişmedi.**
