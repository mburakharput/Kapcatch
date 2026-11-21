# Kapcatch

Kapcatch, Windows için Chrome/Edge tarayıcı eklentisiyle çalışan, video, ses ve görselleri **yalnızca kullanıcı onayıyla** indiren medya yönetim uygulamasıdır. Masaüstü PySide6 ile, yerel indirme motoru Python/yt-dlp/gallery-dl ile, tarayıcı eklentisi React/TypeScript ile geliştirilir.

> **Güncel durum (20 Kasım 2026):** Kapcatch 0.4.0-rc1 kaynak geliştirme sürümüdür. Kullanıcı Windows ortamında PySide6 ve eklenti testlerinin geçtiğini bildirmiştir; bu temiz kaynak paketi için sonuçlar yeniden doğrulanmalıdır. Gerçek Windows medya indirmeleri, tam yt-dlp ağ izolasyonu ve PackPilot kurulum/yayım kabulü ayrı açık maddelerdir.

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

Kaynakta tutulan `installer/upgrade-guard.ps1`, `upgrade-rollback.ps1`, `verify-installed.ps1` aktif indirmeyi koruma, kurulum öncesi yedek, geri alma ve kurulum sonrası SHA-256/motor sağlık kontrolü için PackPilot entegrasyon kaynaklarıdır. Gerçek kurulum davranışı Windows üzerinde ayrıca test edilmelidir. Ed25519 güven modeli: `docs/SIGNED-UPDATES.md`; derleme/kurucu kabulü ve çevrim içi/çevrim dışı kurucu seçenekleri: `docs/BUILD-AND-RELEASE.md`.

## Tarayıcı bağlantısı

Kapcatch içindeki **Tarayıcılar** ekranından Chrome/Edge'e ilgili derlenmiş `extension/` dizinini yükleyin; tarayıcının verdiği eklenti kimliğini uygulamada eşleştirin. Kullanıcı onayı olmadan Chrome/Edge eklentisi sessizce etkinleştirilmez.

## Test ve geçmiş

Güncel kaynak doğrulama ve Windows kabulü: `docs/TEST-AND-ACCEPTANCE.md`. Kaynak teslim paketlerinde geçici hata günlükleri, eski manuel API testleri ve önceki ZIP arşivleri bulunmaz; motor, güvenlik ve güncelleme regresyon testleri korunur.  Değişiklik geçmişi: `CHANGELOG.md`. Kabul kapsamı: `docs/TEST-AND-ACCEPTANCE.md`, `docs/BATCH-MEDIA-AND-SECURITY.md`, `docs/UI-AND-BROWSERS.md` ve `docs/BUILD-AND-RELEASE.md`. Geçmiş sürüm arşivlerini ve önceden üretilmiş ZIP/EXE dosyalarını yeni kaynak ağacına eklemeyin; dağıtımı PackPilot yayın varlıkları olarak yönetsin.

## Temiz kaynak belgeleri

- `docs/BATCH-MEDIA-AND-SECURITY.md` — toplu medya ve güvenlik sınırları
- `docs/UI-AND-BROWSERS.md` — tema, butonlar, kartlar, tarayıcılar ve Geçmiş
- `docs/TEST-AND-ACCEPTANCE.md` — test komutları ve Windows kabul matrisi
- `docs/BUILD-AND-RELEASE.md`, `docs/SIGNED-UPDATES.md`, `docs/COMPATIBILITY.md` — ayrı korunması gereken yayımlama ve geriye dönük uyumluluk sözleşmeleri

Windows kaynak başlatıcısı: `Başlat.bat`. Aynı kaynağın sağlıklı motoru zaten çalışıyorsa yeniden kullanılır; 10099 portunda başka bir işlem varsa o işleme dokunulmadan yeni bir boş loopback portu ve ayrı test profili seçilir.


### yt-dlp SSRF korumasının sınırı

Medya biçimi, liste analizi ve yt-dlp indirmeleri için doğrulanmış genel IP'ye sabitleyen bir loopback proxy uygulanır (`prism-engine/core/ssrf_proxy.py`). Bu proxy **Windows süreç sandbox'ı değildir**; proxy'yi kullanmayan alt süreçlerin ağ erişimini garantiyle engellemez. Ayrıntı ve açık kabul riskleri: `docs/BATCH-MEDIA-AND-SECURITY.md`.

**Ek SSRF savunması:** `gallery-dl` de korumalı proxy kullanır; uygulamanın doğrudan FFmpeg çağrıları yalnızca yerel `file,pipe` protokollerini kabul eder. Windows düzeyinde zorunlu egress izolasyonu henüz yoktur.


### Windows Qt test düzeltmesi (2026-11-20)

`test_checkbox_alignment_qt.py`, farklı DPI/yazı tiplerinde onay kutusu metninin gerektiğinde güvenli kısaltılmasını ve yeterli genişlikte tam gösterilmesini kontrol eder. Bu değişiklik yalnızca test beklentisini etkiler; arayüz uygulaması değiştirilmemiştir.

### Desteklenen platformlar

Sol menüdeki **Platformlar** sayfası 20 tanınan platformu üç grupta gösterir. Simgesine veya adına tıklamak yalnızca resmî ana sayfayı varsayılan tarayıcıda açar. Liste, her içeriğin indirilebilir olduğu garantisi değildir; mevcut indirme güvenliği ve URL kontrolleri değişmemiştir.
