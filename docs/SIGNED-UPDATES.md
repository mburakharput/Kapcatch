# Kapcatch 0.4 — PackPilot ile Ed25519 imzalı güncellemeler

**Durum:** Kaynak kodu PackPilot imza sözleşmesine uyarlandı. Gerçek
PackPilot anahtar çifti henüz kaydedilmedi; Windows EXE / Setup canlı kabulü
bu yeni akış için yapılmadı. GitHub'da yayın ve merge yapılmadı.

## Üretici ve tüketici sözleşmesi

PackPilot yayın paketini hazırlar:
- `Kapcatch-manifest.json`: UTF-8 ham JSON; alanlar tam olarak
  `app`, `version`, `tag`, `name`, `size`, `sha256`.
- `Kapcatch-manifest.json.sig`: **manifestin değişmemiş UTF-8 ham
  baytlarının** Ed25519 imzasının 128 karakterlik hex gösterimi.
  JSON'u yeniden serileştirmek imzayı bozar.
- Manifestteki `name` ile aynı Windows Setup EXE.
- GitHub Release etiketi `Kapcatch-vX.Y.Z`, yayın konumu
  `mburakharput/uygulama-guncellemeleri`. Draft/prerelease yok sayılır.

Varsayılan Kapcatch `release-config.json`:
```json
{
  "version": "0.4.0-rc1",
  "repository": "mburakharput/uygulama-guncellemeleri",
  "asset_prefix": "Kapcatch",
  "tag_prefix": "Kapcatch-v",
  "signing_public_key": "",
  "install_scope": "user"
}
```

**Güvenlik:** `signing_public_key`, PackPilot'ın ürettiği/koruduğu Ed25519
özel anahtarına ait **64 hex karakterlik açık anahtar** olmalı.
Özel anahtar dosyasını (`release.key`) projeye, kurucuya,
GitHub'a veya test çıktısına ekleme. İmzalanan manifestin anahtarı
uygulamaya derleme sırasında gömülü açık anahtarla eşleşmezse
güncelleme önerilmez/kurulmaz.

## Güncelleme algoritması

1. Kurulu Kapcatch açılınca ortak GitHub yayın deposundaki sürümleri
   listeler. Başka uygulamaların etiketlerini kesinlikle yok sayar.
2. Yalnızca yeni `Kapcatch-vX.Y.Z` kararlı sürümünü seçer. Paket
   manifestini ve imzasını GitHub'ın aynı sürümüne ait varlıklardan
   HTTPS ile alır.
3. Manifestin **ham baytlarını** EXE'ye gömülü Ed25519 açık
   anahtarıyla doğrular; `app`, `tag`, `version`, EXE dosya adı,
   boyut ve SHA-256 bilgilerini çapraz doğrular.
4. Kullanıcının ilk onayıyla EXE'yi indirir. Manifestteki SHA-256 ve
   boyut doğrulanır. Kullanıcı ikinci kez onay verirse, kurulumdan hemen
   önce SHA-256 yeniden doğrulanır.
5. Motorun etkin/bekleyen işleri varsa yükseltme engellenir. Kurucu
   öncesi yedek, bileşen kontrolü, izole motor sağlık testi ve geri alma
   korunur.

Bu sistem **Windows Authenticode'dan ayrı**dır. EXE dijital
yayıncı sertifikası olmasa bile Ed25519, yalnızca PackPilot özel
anahtarının imzaladığı manifestteki EXE'yi kabul eder.
Windows imzasız kurucu için bilinmeyen yayıncı uyarısı gösterebilir.
İsteğe bağlı Authenticode, PackPilot Ed25519 doğrulamasının yerine geçmez.

## Uygulama içine açık anahtarı gömme

PackPilot'da önce uygulamanın Ed25519 özel anahtarını seç/üret.
PackPilot'ın gösterdiği **açık anahtar** `release-config.json`
`signing_public_key` alanıyla birebir eşleşmelidir; bu dosya kaynağa
eklenebilir, özel anahtar asla eklenmez. `RELEASE-INFO.json`
sürümüyle `release-config.json` sürümü aynı olmalıdır.

`installer/build-windows.ps1`, PackPilot ayarını okuyup sadece
`repository`, `asset_prefix`, `tag_prefix`, `signing_public_key`
alanlarını `update-channel.json` olarak EXE'ye gömer.
Açık anahtar boşsa **yerel kaynak testleri geçebilir**, ancak
imzalı GitHub güncelleme işlemleri bilinçli şekilde reddedilir.
Windows paketleme varsayılan olarak açık anahtar eksikliğinde durur.
**Yalnızca yerel deneme için** `build-windows.ps1 -AllowUnsignedLocalBuild`
kullanılabilir; bu paket uygulama içi güncellemeye uygun değildir.
**Boş açık anahtarlı EXE'yi kararlı sürüm olarak yayımlama.**

```powershell
cd "C:\Users\MBH\Desktop\Kapcatch-04-Test"
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
```

PackPilot'daki tek yayın zinciri korunur: kaynak doğrulama → EXE ve
Setup oluşturma → aynı özel anahtarla manifest imzalama → bağımsız
açık anahtar ve SHA-256 doğrulaması → GitHub draft → **açık kullanıcı
onayı** → yayın. Kapcatch için ayrı yayımlayıcı, GitHub Actions veya
`main` birleştirmesi otomatik yapılmaz.

## Test kabul kapısı

- Python regresyon ve sözdizimi, TypeScript tür, Vitest,
  PySide6 offscreen ve PowerShell statik paketleme testleri geçmeli.
- İmzasız, bozuk/yanlış anahtarlı, başka uygulamanın,
  farklı sürümün veya farklı EXE'nin manifesti reddedilmeli.
- EXE'nin bir baytı değişince SHA-256 hatası verilmeli.
- PackPilot'ın **gerçek** manifesti ve `.sig` dosyası
  uygulamanın gömülü anahtarıyla doğrulanmalı.
- İmzalama sonrasında ek bağımsız kabul:
  `python installer/verify_packpilot_release.py --manifest Kapcatch-manifest.json --signature Kapcatch-manifest.json.sig --setup Kapcatch-Setup-x64.exe --config release-config.json`
  (gerçek EXE adı manifestteki `name` ile aynı olmalı).
- Windows'ta ilk kurulum, aynı paketle yerinde kurulum,
  aktif indirme engeli, kilitli DLL, iptal, sağlık kontrolü,
  geri alma ve Chrome/Edge bağlantıları ayrıca denenmeli.

## Daha önce yayımlanmış Kapcatch sürümü

Eski EXE'nin içindeki güncelleme kodu uzaktan değiştirilemez.
Eski sürüm yeni Ed25519 kanalını tanımıyorsa **ilk geçiş için bir kez
kullanıcı tarafından kurulum** gerekir; 0.4'ten sonraki güncellemeler
aynı PackPilot kanalından doğrulanarak alınabilir.

**Not:** PackPilot'da gerçekten seçilmiş yayın deposu başka bir depo
olarak yapılandırıldıysa, `release-config.json` bunu yansıtmalı;
Kaynak EXE ve yayın manifesti aynı depo/etiket sözleşmesini kullanmalı.
