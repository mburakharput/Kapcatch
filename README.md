# Kapcatch

Kapcatch, Windows için Chrome/Edge tarayıcı eklentisiyle çalışan, video, ses ve görselleri **yalnızca kullanıcı onayıyla** indiren medya yönetim uygulamasıdır. Masaüstü PySide6 ile, yerel indirme motoru Python/yt-dlp/gallery-dl ile, tarayıcı eklentisi React/TypeScript ile geliştirilir.

> **Güncel durum (16 Kasım 2026):** Kaynak doğrulaması kullanıcı ortamında başarılı çalıştırıldı; 11 eklenti test dosyasındaki 93 test ve üretim Vite derlemesi geçti. Bu sonuç, Windows EXE/Setup paketleme, gerçek tarayıcı eşleştirmesi, yükseltme ve geri alma kabulünün tamamlandığı anlamına gelmez. Geçmiş 0.3.0 ve 0.4.0 RC1 notları için CHANGELOG.md dosyasına bakın.

## Özellikler

- YouTube, X/Twitter, Instagram, TikTok ve diğer desteklenen kaynaklarda görünür medyaları algılama
- Biçim/kalite seçimi; MP4, MKV, WebM, MP3/M4A gibi uygun indirme seçenekleri
- İndirme kuyruğu, ilerleme, hız, geçmiş ve dosya konumu
- Tek görsel veya seçilen görseller için ZIP
- Video oynatma kontrolleri, GIF/MP4 kesiti ve PNG kare çıkarma (desteklenen ortamda)
- Açık/koyu tema ve Chrome/Edge tarayıcı eşleştirme ekranı

Algılama **indirme başlatmaz**. Kullanıcının açık eylemi olmadan indirme yapılmamalıdır. Tarayıcı güvenlik onayları atlanamaz; DRM veya kaynak platformu kısıtlamalarını aşma hedeflenmez.

## Kaynak yapısı

| Dizin | Sorumluluk |
| --- | --- |
| `desktop/` | Güncel PySide6 masaüstü arayüzü (`kapcatch_qt.py`) |
| `prism-engine/` | Kapcatch yerel medya motoru |
| `prism-extension/` | Kapcatch Chrome/Edge eklentisi |
| `native-messaging/` | Tarayıcı ile masaüstü arasında yerel köprü |
| `installer/` | **Yalnızca uygulama derlemesi**, kaynak kabulü ve PackPilot'ın kullanabileceği kurulum güvenlik yardımcıları |
| `branding/`, `licenses/`, `tests/` | Simgeler, lisanslar ve regresyon testleri |

**Uyumluluk:** `prism-*` klasör ve EXE adları, `com.prism.manager` Native Messaging kimliği, `X-Prism-Token` API başlığı, `KLIPIVO_HOME` gibi ortam değişkenleri ve kayıtlı `prism_*` tarayıcı veri anahtarları mevcut kullanıcı kurulumlarıyla bağlantıyı korumak için şimdilik teknik kimlik olarak tutulmuştur. Bunlar ürün adı değildir. Keyfî biçimde yeniden adlandırmak veri, kuyruk veya tarayıcı bağlantısı kaybına neden olur. Geçiş gerekçeleri: `docs/COMPATIBILITY.md`.

## Ön koşullar

Windows x64, uyumlu Python, Node.js/npm, FFmpeg/FFprobe ve Deno; Windows EXE derlemesi için PyInstaller ve PySide6. Bağımlılıklar betik tarafından denetlenir. Kurulum paketleyicisi (Inno Setup vb.) Kapcatch kaynak derlemesinin zorunlu parçası değildir; PackPilot yönetir.

## Kaynak doğrulaması

Proje kökünde:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
```

Eklenti `node_modules` eksikse betik kilitli npm bağımlılıklarını kurar. Python testleri, TypeScript tür kontrolü, Vitest, Vite derlemesi ve çevrimdışı güvenlik sözleşmeleri çalışır. Bu komut EXE veya Setup oluşturmaz.

## Uygulama derlemesi — `-Version`

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version "0.4.0-rc1" -Publisher "mburakharput" -ProductName "Kapcatch" -FileDescription "Kapcatch Medya İndirme Merkezi" -IconPath ".\branding\kapcatch.ico" -AllowUnsignedLocalBuild
```

Sürüm **zorunlu** ve `MAJOR.MINOR.PATCH[-rcN]` biçimindedir. Değer masaüstüne, Windows EXE sürüm kaynaklarına ve eklenti manifestine taşınır (`-rcN` Chrome manifest sürümünden çıkarılır). Bu komut EXE ve gereken çalışma dosyalarını **`dist/`** altında toplar, Setup dosyası üretmez. `-AllowUnsignedLocalBuild` yalnızca yerel denemede kullanılmalıdır.

**PackPilot tek paketleyici, imzalayıcı ve yayımlayıcıdır.** PackPilot seçilen sürüm ve marka alanlarını derleme öncesinde geçirir, `dist/` çıktısını doğrular, Setup üretir, uygulamaya ait Ed25519 manifest imzasını oluşturur, son kabulü yürütür ve açık kullanıcı onayıyla yayımlar. Kapcatch ayrı bir Setup veya yayımlama hattı başlatmaz.

## Kurulum ve güncelleme güvenliği

Kaynakta tutulan `installer/upgrade-guard.ps1`, `upgrade-rollback.ps1`, `verify-installed.ps1` aktif indirmeyi koruma, kurulum öncesi yedek, geri alma ve kurulum sonrası SHA-256/motor sağlık kontrolü için PackPilot entegrasyon kaynaklarıdır. Gerçek kurulum davranışı Windows üzerinde ayrıca test edilmelidir. Ed25519 güven modeli ve yayın sözleşmesi: `docs/SIGNED-UPDATES.md`.

## Tarayıcı bağlantısı

Kapcatch içindeki **Tarayıcılar** ekranından Chrome/Edge'e ilgili derlenmiş `extension/` dizinini yükleyin; tarayıcının verdiği eklenti kimliğini uygulamada eşleştirin. Kullanıcı onayı olmadan Chrome/Edge eklentisi sessizce etkinleştirilmez.

## Test ve geçmiş

Güncel kaynak doğrulama durumları: `TEST-RAPORU.md`. Değişiklik geçmişi: `CHANGELOG.md`. Kabul kapsamı: `docs/STABILITY-ACCEPTANCE.md`. Geçmiş sürüm arşivlerini ve önceden üretilmiş ZIP/EXE dosyalarını yeni kaynak ağacına eklemeyin; dağıtımı PackPilot yayın varlıkları olarak yönetsin.
