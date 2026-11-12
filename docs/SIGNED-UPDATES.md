# Kapcatch — Windows imzalı güncelleme kanalı

Durum: **Kaynak değişiklikleri hazır, Windows kabulü yapılmadı ve gerçek bir
kod imzalama sertifikası henüz atanmadı. GitHub release yayımlanmadı.**

## Kurulu uygulamanın davranışı

1. Kurulu Kapcatch (kaynak test modu hariç) açıldıktan yaklaşık 10 saniye
   sonra resmî `mburakharput/Kapcatch` deposunun **son kararlı**
   GitHub Release kaydını kontrol eder; bu işlem indirme başlatmaz.
2. Kurulu gerçek sürümü EXE'ye gömülü `app-version.json` ile karşılaştırır.
   Draft, prerelease, eski ve eşit sürümler güncelleme teklifi değildir.
3. Kullanıcı ilk onayı verirse yalnızca
   `Kapcatch-Setup-X.Y.Z.exe` adlı resmî GitHub release dosyası indirilir.
   GitHub API'nin verdiği SHA-256 özeti ve dosya boyutu doğrulanır.
4. Kullanıcı **ikinci kez onaylamadan** kurucu başlatılmaz. Başlatılmadan
   hemen önce SHA-256 tekrar doğrulanır, Windows Authenticode sonucu
   `Valid` olmalı ve imzalayan sertifikanın SHA-1 thumbprint değeri
   kurulu uygulamadaki sabit yayıncı listesinde bulunmalıdır.
5. Motor aktif/bekleyen indirmeleri kilitler; aktif işler varken yükseltme
   engellenir. Kurulum öncesi yedek, kurulum sonrası bileşen SHA-256
   ve izole motor sağlık testi, başarısız yükseltmede geri alma kullanılır.

**İmzasız eski uygulama hakkında:** Önceden yayımlanmış bir EXE'nin içindeki
kod sonradan uzaktan değiştirilemez. O sürümün zaten çalışan bir
güncelleme istemcisi varsa yeni imzalı Setup teklifini alabilir; yoksa
kullanıcı **bir kez** yeni imzalı Setup'ı kendisi kurmalıdır. 0.4
yayımlandıktan sonraki sürümlerin otomatik *kontrolü* bu sürümdeki
istemciye dayanır. Güncelleme **kurulumu hiçbir zaman sessiz değildir**.

## İlk imzalı yayını hazırlama

- Gerçek, Windows'un güvendiği **kod imzalama sertifikası** ve özel anahtar
  yerel Windows sertifika deposunda erişilebilir olmalı. Sahte veya
  self-signed test sertifikası başka Windows sistemlerinde `Valid`
  kabul edilmez. Anahtar, PFX dosyası veya şifre GitHub'a gönderilmez.
- Windows SDK `signtool.exe` gerekir. Özel anahtar
  `Cert:\CurrentUser\My` içinde bulunmalıdır.
- Kaynak sürüm bilgisini `RELEASE-INFO.json` içinde örneğin
  `0.4.0` olarak güncelle. **Sürümü değiştirmeden** sadece RC1 çıktısını
  kararlı release diye yayımlama.
- Sürüm 0.4.0 olduğunda yerel derleme şu adla Setup üretir:
  `Kapcatch-Setup-0.4.0.exe`. Sürüm `0.4.0-rc1` ise
  `Kapcatch-Setup-0.4.0-RC1.exe` olur.

```powershell
cd "C:\Users\MBH\Desktop\Kapcatch-04-Test"
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1

# Gerçek kod imzalama sertifikası eklendiğinde (örnek yer tutucu):
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -UseInstalledDependencies -SignReleaseThumbprint "40_HEX_KARAKTERLIK_GERCEK_SERTIFIKA_KIMLIGI"
```

Yerel derlemede `-SignReleaseThumbprint` belirtilmezse EXE'ler
imzalanmaz. Bu durumda gömülü güvenilen yayıncı listesi boştur ve
**GitHub'dan indirilmiş Setup'ı uygulama içinden çalıştırmak engellenir**.
Bu, bilinçli bir güvenli varsayılandır.

Sertifikalı derleme motoru, Native Host, masaüstü EXE'si ve Setup EXE'sini
SHA-256 ve zaman damgası ile Authenticode olarak imzalar; dosyalar
imzalandıktan sonra manifest ve SHA256SUMS üretilir.

## Yayın kapısı — bu adımdan önce GitHub release oluşturma

1. Tam Windows kaynak regresyonu geçsin.
2. Gerçek sertifikanın doğrulaması dört EXE'de de `Valid` dönsün.
3. Paketin `SHA256SUMS.txt` bütünlük doğrulaması geçsin.
4. Eski sürüm üzerine kurma, kilitli DLL, iptal, başarısız sağlık,
   rollback ve tarayıcı Native Messaging v7 canlı kabulü geçsin.
5. Kararlı GitHub sürüm etiketi **`vX.Y.Z`**, varlık adı
   **`Kapcatch-Setup-X.Y.Z.exe`** olmalı. Draft/prerelease güncelleme
   istemcisi tarafından yok sayılır. Her release asset'inin GitHub API'de
   `digest: sha256:...` alanı bulunmalı.
6. Sen açıkça onay verene kadar `main` merge, GitHub Actions ve yayın yok.

## Sonraki güncellemeler

Gelecek sürümün `RELEASE-INFO.json` sürümünü artır, aynı sertifikayla
paketle, Windows kabulünü tamamla ve GitHub Releases'e yayımla.
Kurulu Kapcatch yeniden açıldığında yeni kararlı sürümü kontrol eder.
Sertifika yenilenirse yeni thumbprint değeri **eski sertifika geçerliyken**
yayımlanacak geçiş sürümüne güvenli biçimde gömülmeli; internetten alınan
bir dosyanın kendi yayıncı sertifika listesine güvenilmez.
