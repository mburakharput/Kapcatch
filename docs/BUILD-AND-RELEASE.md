# Kapcatch — Derleme, PackPilot teslimi ve kurulum kabulü

**Tek güncel uygulama derleme ve PackPilot teslim sözleşmesi.** Kapcatch yalnızca `dist/` üretir. Setup, Ed25519 imza ve GitHub yayını PackPilot tarafından yapılır. Uygulamanın güncelleyicisi imzalı manifestteki **`name`** alanına göre Setup dosyasını seçer; sabit bir EXE adına bağlı değildir.

**Kapcatch sadece uygulamayı derler; PackPilot Setup'ı oluşturur, Ed25519 imzasını atar, doğrular ve yayımlar.** Birden fazla Setup üretici betiği yoktur.

## Kaynak kapısı

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
python installer/accept-build.py --mode source --root .
```

## Uygulama derlemesi

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version "0.4.0-rc1" -Publisher "mburakharput" -ProductName "Kapcatch" -FileDescription "Kapcatch Medya İndirme Merkezi" -IconPath ".\branding\kapcatch.ico" -AllowUnsignedLocalBuild
```

PackPilot gerçek yayın için `-AllowUnsignedLocalBuild` kullanmaz; `release-config.json` açık anahtarını **önceden** hazırlar. Derlenen `dist/` içinde `Kapcatch.exe`, mevcut teknik adlarıyla `prism-motor.exe` ve `prism-native-host.exe`, `ffmpeg.exe`, `ffprobe.exe`, `deno.exe`, `_internal/`, `extension/` ve bileşen manifesti bulunmalıdır.

```powershell
python installer/accept-build.py --mode stage --stage .\dist --root . --version 0.4.0-rc1
```

## Yayın kabulü (PackPilot oluşturur)

```powershell
python installer/accept-build.py --mode signed --manifest .\release\Kapcatch-manifest.json --signature .\release\Kapcatch-manifest.json.sig --setup .\release\Kapcatch-Setup-x64.exe
```

Gerçek Setup dosya adı PackPilot manifestindeki `name` ile eşleşmelidir. Özel anahtar hiçbir koşulda Kapcatch kaynaklarına eklenmez. İmzalı kabul; manifest, sürüm, etiket, dosya adı, boyut ve SHA-256 doğrulaması yapar. Gerçek kurulum, veri koruma, geri alma ve Chrome/Edge kabulü için ayrıca `docs/STABILITY-ACCEPTANCE.md` kullanılır.

## Eski teknik kimlikler

`prism-*` bileşenleri ve `com.prism.manager` hâlâ mevcut kurulum uyumluluğu için kullanılır; ürün adı değildir. Ayrıntılar: `docs/COMPATIBILITY.md`.


## Çevrim dışı ve çevrim içi kurucu

Kurucu seçenekleri ve Setup çıktıları **PackPilot** tarafından yönetilir. Kapcatch `build-windows.ps1 -Version` yalnızca bütün çalışma dosyalarını `dist/` içine derler; internetten runtime kurma işlemini son kullanıcı izni olmadan başlatmaz.

## Çevrim dışı kurucu (varsayılan)

PackPilot bütün uygulama bileşenlerini, FFmpeg, FFprobe ve Deno'yu paketler; hedef bilgisayarda çalışma zamanı indirilmesi gerekmemelidir.

## Çevrim içi kurucu (isteğe bağlı)

PackPilot FFmpeg/FFprobe/Deno'yu kurucudan dışlayabilir. Bileşenler yalnızca *inceleme sırasında sabitlenmiş HTTPS URL ve SHA-256 değerleri* içeren bir `runtime-assets.json` manifestiyle indirilir. `installer/resolve-runtime.ps1` önce tarar, kullanıcıya sonuçları ve indirme onayını gösterir; mevcut sistem araçlarını değiştirmez, yalnızca doğrulanmış dosyaları Kapcatch'ın dizinine alır. İptal, yanlış hash, yönlendirme, bağlantı kesintisi ve kurulum geri alma durumlarında işlem başarısız sayılmalıdır.

Manifest alanları: `schema: 1`, `tools.ffmpeg`, `tools.ffprobe`, `tools.deno`; her öğe için `url`, `sha256`, `binary_sha256`, `archive_entry`. **Örnek/yer tutucu hash veya URL içeren manifest yayımlanamaz.**

`installer/Kapcatch-Windows.iss`, `upgrade-guard.ps1`, `upgrade-rollback.ps1` ve `verify-installed.ps1` güvenlik yardımcıları olarak korunur. PackPilot bunları kendi genel kurulum akışına entegre eder. Mevcut indirme/klasör/token durumu korunur; kurulum sonrası bileşen doğrulama ve motor sağlığı kontrolü yapılır.

Bu seçenekler gerçek Windows üzerinde ayrıca denenmeden yayımlama onayı verilmemelidir. Teknik kimlik ve veri koruma hakkında: `docs/COMPATIBILITY.md`.
