# Kapcatch — PackPilot ve Ed25519 doğrulanmış güncellemeler

**Tek yayın sahibi PackPilot'tır.** Kapcatch uygulama kaynakları özel anahtar üretmez, manifest imzalamaz, Setup oluşturmaz veya GitHub'a sürüm yayımlamaz.

## Kaynak ve EXE

1. PackPilot kullanıcıdan sürümü, yayıncıyı, ürün adını, açıklamayı, simgeyi ve uygulamaya ait Ed25519 açık anahtarını alır.
2. Gerçek açık anahtar `release-config.json` içindeki `signing_public_key` alanında derlemeden önce hazır olmalıdır. **Özel anahtar hiçbir zaman Kapcatch kaynaklarına veya kurucuya eklenmez.**
3. Kapcatch `installer/build-windows.ps1 -Version X.Y.Z` ile yalnızca `dist/` EXE ve çalışma bileşenlerini oluşturur. Sürüm masaüstü, Windows EXE kaynakları, motor ve eklenti manifestiyle tutarlı olmalıdır.
4. PackPilot `dist/` içeriğini doğrular, Setup oluşturur, SHA-256 dağıtım kayıtlarını ve imzalı manifesti üretir. Yalnızca açık kullanıcı onayıyla sürüm yayımlanır.

## İmzalı yayın dosyaları

- `Kapcatch-manifest.json`: UTF-8 JSON; `app`, `version`, `tag`, `name`, `size`, `sha256` alanları
- `Kapcatch-manifest.json.sig`: manifestin **ham, değişmemiş UTF-8 baytlarının** Ed25519 imzası (128 haneli hex)
- Manifestte adı ve SHA-256 değeri yazan gerçek Windows Setup EXE

Etiket biçimi `Kapcatch-vX.Y.Z` olmalı; diğer uygulama etiketleri ve draft/prerelease yayınlar yok sayılmalıdır. Uygulamanın derleme sırasında gömülen açık anahtarı ile imza uyuşmazsa yükleme ve kurulum reddedilir. Windows Authenticode sertifikası bu Ed25519 manifest güven modelinden ayrı bir korumadır.

## Güvenli güncelleme

Uygulama indirme öncesinde manifestin imzasını ve isim/sürüm/etiket eşleşmesini doğrular; indirilen Setup dosyasının boyutu ve SHA-256 özeti kontrol edilir. Kuruluma geçmeden önce tekrar doğrulanır ve açık kullanıcı onayı alınır. Aktif indirmeler engel oluşturur. Yedekleme, başarısız kurulumdan geri alma ve izole motor sağlık kontrolü PackPilot kurulum kabulünün parçasıdır.

Kaynak doğrulaması boş açık anahtarla yapılabilir. Ancak gerçek imzalı yayına yönelik derleme boş anahtarla reddedilir. `-AllowUnsignedLocalBuild` yalnızca yerel imzasız geliştirme amaçlıdır ve üretim yayınına uygun değildir.

## Bağımsız kabul

```powershell
python installer/accept-build.py --mode source --root .
python installer/accept-build.py --mode stage --stage .\dist --root . --version 0.4.0-rc1
python installer/verify_packpilot_release.py --manifest .\release\Kapcatch-manifest.json --signature .\release\Kapcatch-manifest.json.sig --setup .\release\Kapcatch-Setup-x64.exe --config release-config.json
```

Gerçek sürüm ve kurucu dosya adı PackPilot çıktısına göre seçilir. Kaynak testi imzalı yayın kabulü yerine geçmez. Canlı Windows kurulum, tarayıcı eşleştirme ve geri alma için `docs/STABILITY-ACCEPTANCE.md` uygulanır. Eski `prism-*` ve `KLIPIVO_*` teknik kimlikleri için `docs/COMPATIBILITY.md` açıklamalarına bakın.
