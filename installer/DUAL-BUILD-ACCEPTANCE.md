# Kapcatch / PackPilot — Derleme ve kabul sözleşmesi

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
