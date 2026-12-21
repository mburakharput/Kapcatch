# Kapcatch 0.4.0-rc1 — Test beklentileri ve kabul durumu

**Son kaynak temizliği:** 20 Kasım 2026. Otomatik test çıktıları, hangi kaynak paketinde çalıştırıldıklarına göre değerlendirilir; başka bir paketin sayıları bu paketin kabul kanıtı değildir.

## Test kapıları

| Alan | Beklenti | Son durum / sınırlama |
| --- | --- | --- |
| Kaynak denetimi | PowerShell sözdizimi, Python derlemesi, tam test keşfi | `installer/verify-source.ps1` ile Windows'ta yeniden çalıştırılır |
| Motor | `prism-engine/tests` tamamı; indirme onayı, URL/DNS, kalıcılık | Önceki Windows kaynak kontrolleri başarılı bildirildi; temiz pakette yeniden doğrulama gerekir |
| PySide6 | Tema, sekmeler, sol menü, buton ve seçim kartları | Kullanıcı son Qt testlerinin geçtiğini bildirdi; yeni ZIP'de yeniden koşulmalıdır |
| Eklenti | `npm ci`, tür kontrolü, Vitest ve Vite derlemesi | Kullanıcı Windows'ta geçtiğini bildirdi; gerçek tarayıcı bağlantısı ayrıca sınanmalıdır |
| Çoklu medya | 10 URL, seçilen 5 öğe, tek onay, ayrı ilerleme, hata yalıtma | Otomatik testler mevcut; gerçek platform indirimi henüz bütünüyle kanıtlanmadı |
| Windows canlı | Tarayıcı Native Messaging, medya indirme, kesinti/yeniden başlatma, farklı ekran boyutları | Ayrı kabul gerektirir |
| Ağ güvenliği | yt-dlp alt süreci dahil uçtan uca SSRF/DNS rebinding izolasyonu | **Korumalı yt-dlp proxy eklendi; Windows alt süreç izolasyonu hâlâ açık** |
| Kurulum/yayım | PackPilot Setup, Ed25519, sürüm, geri alma | **Ayrı PackPilot kabulü**; kaynak ZIP EXE/Setup değildir |

## Windows komutları

Proje kökünde:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1 -InstallDependencies
```

Hedefli Qt testleri:

```powershell
py -3.12 -m pytest tests/test_nav_active_style_contract.py tests/test_desktop_qt_smoke.py tests/test_control_feedback_qt.py -q
```

Kaynak doğrulaması başarıyla bittiğinde:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\test-windows.ps1 -Port 10100 -SkipSourceTests
```

Başlatıcı portu kontrol eder: aynı kaynak klasörüne ait ve token ile doğrulanmış sağlıklı motoru yeniden kullanır. Port başka bir süreçteyse onu kapatmadan otomatik olarak boş bir loopback portu ve **ayrı test veri klasörü** seçer. Var olan görevler korunur. `-SkipSourceTests` yalnızca aynı kaynağın bütün testleri önceden geçtiyse kullanılmalıdır. Bu mekanizmanın Windows üzerinde gerçek süreç/port kabulü ayrıca yapılmalıdır.

## Windows canlı kabul kontrol listesi

1. Kaynak PySide6 masaüstü açılır; iki tema, 800×600 / 1024×768 / 1280×850 / 1920×1080 düzenleri incelenir.
2. Seçili sol menü tek mavi bloktur; ikinci kenar veya sol kıvrım oluşmaz; bütün butonlarda hover/basılı/odak tepkisi anlaşılırdır.
3. Toplu analiz 10 bağımsız URL'den kart üretir; hatalı biri diğerlerini durdurmaz, analiz görev oluşturmaz.
4. Seçilen beş medya tek açık onayla mevcut kuyruğa girer; bağımsız ilerleme, iptal, devam, yeniden deneme ve geçmiş kontrol edilir.
5. Motor/masaüstü kapatma ve yeniden başlatmadan sonra geçmiş korunur; mevcut token ve Native Messaging eşleştirmesi silinmez.
6. Chrome, Edge ve desteklenen diğer Chromium tarayıcılarında eklenti ve Native Messaging ayrı ayrı denenir.
7. Şüpheli URL, özel IP, yönlendirme ve DNS yeniden bağlanma kontrolleri için ayrı güvenlik sınaması yürütülür. **Proxy koruması otomatik testlerle doğrulandı; FFmpeg/JS/yardımcı süreçlerin doğrudan bağlantılarını kesen Windows kuralı olmadığı için tam izolasyon kapanmış sayılmaz.**
8. EXE derleme, kurulum, Ed25519 imza, yükseltme, geri alma ve yayın PackPilot üzerinden ve açık onayla doğrulanır.

## Test çıktılarının kaydı

Bu kaynak temizliği test sayısı tahminlerini başarı kanıtı olarak taşımamaktadır. Yapılan yerel kontrol sonuçları, temizlik teslim raporunda ayrı kaydedilir. Geçmiş Windows oturumunda kullanıcı PySide6 ve eklenti otomatik testlerinin geçtiğini bildirmiştir; o sonuçlar bu yeniden paketlemenin otomatik sonucu değildir.

## Test dosyası sadeleştirmesi (20 Kasım 2026)

Bu kaynakta testler işlev bazında toplandı; **test keşfi daraltılmadı**. `installer/verify-source.ps1` hâlâ tüm `tests/` ve `prism-engine/tests/` dosyalarını çalıştırır.

| Birleştirilen dosya | Korunduğu dosya | Gerekçe |
| --- | --- | --- |
| `test_windows_port_preflight_contract.py` | `test_windows_port_reuse_contract.py` | Aynı Windows başlatıcısının ön kontrol ve güvenli port yeniden kullanım koşulları |
| `test_download_result_visibility_contract.py` | `test_downloads_layout_contract.py` | İndirme kartı, tamamlanan sonuçların kalıcılığı ve kuyruk yerleşimi aynı ekranın sözleşmeleri |
| `test_source_verification_coverage.py` | `test_installer_pipeline_contract.py` | Kaynak doğrulama kapısı ve kurulum güvenliği tek dosyada |
| `test_control_feedback_contract.py` | `test_selection_scroll_accessibility_contract.py` | Buton geri bildirimi ve erişilebilirlik/stil sözleşmeleri birlikte |

Yalnızca diğer testlerde zaten kontrol edilen tekrarlar çıkarıldı (örneğin port/profil değişkeni ve kuyruk yüksekliği). Güvenlik retleri, imza ve güncelleme testleri, gerçek Qt etkileşimi, yt-dlp motor testleri, Native Messaging ve TypeScript testleri korunmuştur. Özellikle **kaynak metni arayan testler**, gerçek Windows/PySide6 testlerinin yerine geçmez.

Yerel kaynak kontrolü (Linux, PySide6 yok): **184 geçti, 4 atlandı, 95 alt test geçti** (Qt bağımlı dosyalar dışarıda); motor **82 geçti, 59 alt test geçti**. Windows Qt ve eklenti tür/test/derleme kapısının bu yeniden paket üzerinde ayrıca çalıştırılması gerekir.

## Windows egress deneyi (henüz tam izolasyon kabulü değil)

- Varsayılan salt okunur denetim: `powershell -NoProfile -File .\installer\network-isolation.ps1 -Action Status`.
- Yalnızca özel `isolation-tools` EXE'leri ile açık yönetici onayı sonrası kural kurulabilir; mevcut kaynak modundaki `python.exe` güvenlik duvarında engellenmez.
- İzole bir dağıtımdan gerçek `yt-dlp`, `gallery-dl`, `ffmpeg`, `deno` çalıştırılması, proxy loopback erişimi ve proxy dışı bağlantıların engellenmesi Windows üzerinde ayrı ayrı kanıtlanmadan tam izolasyon kabulü verilmez.
- Betik kontrat testleri: `tests/test_windows_isolation_contract.py`. Bunlar WFP'nin etkin engelleme yaptığını kanıtlamaz.

## GitHub Actions — yalnızca elle çalıştırma

Kaynakta `.github/workflows/manual-source-tests.yml` vardır. Bu workflow yalnızca
`workflow_dispatch` olayıyla GitHub **Actions → Kapcatch - Manuel Kaynak Testleri → Run workflow**
üzerinden başlatılır. `push`, `pull_request`, `pull_request_target`, `schedule` veya
`workflow_run` ile otomatik test başlatılmaz. Workflow Windows kaynak testlerini
çalıştırır; kurulum, imzalama, yayın ve PR açma işlemi yapmaz.

**Önemli:** ZIP'i depoya kopyalamak eski dosyaları otomatik olarak silmez.
GitHub deposundaki `.github/workflows/` içinde önceden kalmış otomatik workflow
varsa depo güncellemesinde onu silin veya tetikleyicisini yalnızca
`workflow_dispatch` olacak biçimde güncelleyin. Aksi hâlde eski workflow'lar
taslak PR açınca da çalışabilir. Ayrıca GitHub'da varsayılan başka dallarda
mevcut otomatik workflow'lar bu paketten etkilenmez.


## İzole ve yeniden kullanılabilir test ortamı (2026-11-23)

`installer/verify-source.ps1` artık `installer/test-environment.ps1` ile yalnızca proje içindeki `.venv` ortamını hazırlar; Python 3.12 ve `prism-engine/requirements.txt` + PySide6/pytest-qt bağımlılıkları parmak izi değişmedikçe yeni ortam oluşturmaz. Mevcut ortamın güncellenmesi gerekiyorsa eskisini yedekleyerek yeniden oluşturur; kurulum başarısızsa önceki ortamı geri yüklemeye çalışır. Sistem Python ortamına bağımlılık kurulmaz.

Eklenti için `prism-extension/package-lock.json` ve Node sürümü kontrol edilir. Kilit/parmak izi değişmediği sürece hazır `node_modules` kullanılır; aksi hâlde `npm ci` çalışır. Ortamları zorla sıfırlamak için `-ForceEnvironment`, eski çağrılara uyumluluk için `-InstallDependencies` kullanılır. `-SkipAudioConversion` seçeneği yalnızca FFmpeg entegrasyon testini bilinçli şekilde atlar.

**Canlı takip:** `installer/run-source-tests.py` kaynak kabulünü, Python sözdizimini, masaüstü/security/installer pytest testlerini, FFmpeg kullanılabilirliğini, motor pytest testlerini, TypeScript tip kontrolünü, Vitest'i ve Vite derlemesini sırayla çalıştırır. Pytest `-v` çıktısı test adı ve tamamlanma yüzdesini gösterir. Her aşama süre/durum bilgisiyle görünür; `last-run.json` genel raporu ve pytest JUnit XML raporları `.kapcatch-test-cache/reports/` altında tutulur. Başarısızlıktan sonra yeşil başarı ilan edilmez. Bu dizin ve `.venv` Git tarafından izlenmez ve kaynak ZIP'ine eklenmez.

**Windows kabulü:** İlk kurulum, ikinci çalıştırmada cache reuse, gereksinim değişikliği sonrası rebuild, `-ForceEnvironment`, başarısız testte rapor, Windows/PySide6 görsel testleri ve manuel GitHub Actions çalıştırması Windows 11'de ayrıca doğrulanmalıdır. Linux'taki Qt dışı regresyon testleri Windows çalışma kanıtı yerine geçmez.
