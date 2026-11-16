## Video Araçları (Kapcatch 0.4.0 RC1)

Tarayıcı eklentisinin **Araçlar** sekmesinde:

Tarayıcıdaki sosyal medya videosu için GIF/MP4 hazırlama: GIF / Kesme
bölümündeki **Kaynak video** menüsünden "Açık sekmedeki video" veya
"Algılanan video" seç. Başlangıç-bitiş aralığı belirleyip "GIF oluştur"
düğmesine bas. Desteklenen HTTPS sayfa bağlantıları (YouTube, X/Twitter,
Instagram, TikTok, Facebook, Vimeo, Reddit, Pinterest) Native Host v7
tarafından yt-dlp ile çözümlenir; yalnızca seçilen en fazla 30 saniyelik
bölüm geçici çalışma klasörüne alınır, FFmpeg ile dönüştürülür ve
İndirilenler klasörüne kaydedilir. Geçici kaynak silinir, kaynak video
indirme geçmişine eklenmez. Site kimlik doğrulaması, DRM, oturum veya
oynatıcı kısıtlamaları nedeniyle her video işlenemeyebilir. Bu özellik
güncel Native Host kurulmadan çalışmaz.



- **Oynatma:** açık sekmedeki görünür HTML5 videoya 0.5x–3x hız,
  ses seviyesi/sessize alma ve A–B tekrar uygulanır. Sayfa içi oynatıcı
  teknik olarak izin vermiyorsa uyarı gösterilir.
- **Sayfadaki kare:** aktif videonun görünen alanı kullanıcı tıklamasıyla
  PNG olarak Chrome/Edge İndirilenler'e kaydedilir. Korunan video oynatıcıları
  veya çapraz kaynak iframe'lerde bu yöntem kullanılamayabilir.
- **GIF oluştur / MP4 kes / PNG kare al:** Kapcatch ile tamamlanmış bir
  video indirmesi seçilir veya Windows dosya seçicisiyle yerel video açılır.
  İşlem FFmpeg ile, orijinale dokunmadan, yeni dosyada yürütülür. GIF
  kesiti en fazla 30 saniye; 320/480/640/960 piksel ve 8/12/15/20 FPS.
  MP4 kesme de en fazla 30 saniyedir. Kare alma için başlangıç saniyesi yeterlidir.

**Önemli:** Yerel GIF, MP4 ve kare işlemleri Native Messaging host'un
yeni sürümünü (bridge_protocol_version = 7) ve FFmpeg'i gerektirir.
Sadece Başlat.bat ile açılan Python kaynak önizlemesinde tarayıcı
entegrasyonu tam kurulu olmayabilir. Native Host işlevlerini test etmek
için doğrulanmış Windows kurulum paketini hazırlayın; uzantıyı
prism-extension/dist klasöründen yeniden yükleyin ve tarayıcının
güvenlik onaylarını verin. Tarayıcı oynatma kontrolleri için yerel motor
gerekmez.

Yerel kaynak testi (GitHub Actions tetiklemez):

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1

Python, FFmpeg, npm ve diğer bağımlılıkların yerel bilgisayarda bulunması gerekir.

# Kapcatch

## Windows'ta test (GitHub Actions olmadan)

Güncel kaynak dalını aç:

```powershell
git fetch origin
git switch feature/kapcatch-04-integrated-media
git pull --ff-only
```

**Derleme yapmadan masaüstünü test et** (proje ana klasöründen):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\test-windows.ps1
```

Betik bağımlılıkları kurar, Python/Qt/TypeScript ve motor testlerini çalıştırır;
ardından motoru ayrı 10099 portunda ve `.kapcatch-test-data` klasöründe
başlatıp modern Windows arayüzünü açar. Gerçek kurulu Chrome/Edge uzantısının
Native Messaging eşleştirmesi için tam Windows kurulumunu test etmek gerekir.
Bir hata varsa `.kapcatch-test-data/engine-stderr.log` kaydını incele.
Aktif indirme sürüyorsa pencere kapatıldığında test motoru arka planda korunur.

**Kaynak testi başarılı olduktan sonra tam kurulum paketi üret**:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version 0.4.0-rc1 -AllowUnsignedLocalBuild
# Setup paketleme, Ed25519 imzalama ve yayinlama PackPilot tarafindan yapilir.
```

Betik önce bağımlılıkları ve testleri doğrular, uygulama EXE ve çalışma dosyalarını `dist/` klasöründe hazırlar. **Setup oluşturmaz; PackPilot bu klasörü paketler.** `-Version` zorunludur; sürüm uygulama arayüzüne ve Windows EXE bilgilerine gömülür. `-AllowUnsignedLocalBuild` yalnızca yerel test içindir.
Chrome/Edge eklentilerini etkinleştirmek için tarayıcının güvenlik onayları
kullanıcıya aittir; otomatik atlanmaz.

## PackPilot ile Ed25519 imzalı güncelleme

Kapcatch 0.4 güncellemesi `release-config.json` üzerinden PackPilot'ın ortak
yayın kanalıyla eşleşir. PackPilot'ın imzaladığı
`Kapcatch-manifest.json` ve `Kapcatch-manifest.json.sig` doğrulanmadan
GitHub Setup dosyası kabul edilmez. Yalnızca `Kapcatch-vX.Y.Z` kararlı
etiketleri değerlendirilir; başka uygulamaların sürümleri yok sayılır.
Windows Authenticode ile Ed25519 manifest imzası ayrı güvenlik
mekanizmalarıdır; EXE için Windows sertifikası zorunlu değildir.

**PackPilot'ın gerçek Ed25519 açık anahtarını**
`release-config.json` içindeki `signing_public_key` alanıyla eşleştir.
Özel anahtar `release.key` kesinlikle kaynak koduna, kurucuya ve
GitHub'a eklenmez. Anahtar boşsa kaynak regresyonları yapılabilir
ama normal Windows paketleme **açık hata vererek durur**.
Yalnızca kullanıcı bilgisayarındaki yerel imzasız deneme için
`-AllowUnsignedLocalBuild` parametresi vardır ve bu tür paketler
güncelleme kanalı için yayımlanamaz.

PackPilot'ın oluşturduğu gerçek Setup, manifest ve .sig üçlüsü,
`installer/verify_packpilot_release.py` ile bağımsız kontrol edilebilir.
Ayrıntılar: `docs/SIGNED-UPDATES.md`. Yeni Windows kaynak testleri:
`installer/verify-source.ps1`.

## Kapcatch 0.4.0 RC1 — Kaynak doğrulaması (Actions kullanılmaz)

0.4.0 geliştirmeleri `feature/kapcatch-04-integrated-media` dalında birleştirilmiştir.
GitHub Actions otomatik tetikleyicisi kapalıdır. Sonraki doğrulama için
`installer/verify-source.ps1` kullanılabilir. Bu betik **Windows EXE veya
kurulum dosyası üretmez, GitHub'a yayın yapmaz**.

PowerShell, proje kökünden:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1 -InstallDependencies
```

FFmpeg'in bulunmadığı geliştirme ortamında yalnızca dönüşüm dışındaki kaynak
testleri istenirse `-SkipAudioConversion` kullanılabilir. Gerçek MP3/M4A
kabulü için FFmpeg testleri zorunludur.

0.4.0'da arayüzde medya/indirme kartları, kapak önizlemeleri, güvenli kurulum
bileşen denetimi ve kullanıcı onayıyla yapılan SHA-256 doğrulamalı resmi sürüm
yükseltme akışı bulunur. Güncelleme yalnızca herkese açık ve doğrulanabilir
GitHub Releases yayını varsa sunulur; özel depo veya yayın yoksa hata açıklanır.
Uygulama kendisini sessizce güncellemez. Ayrıca yt-dlp motorunun resmî
GitHub yayınından ayrı SHA-256 doğrulamalı güncellemesi ve paketli sürüme dönüş
ayarları eklenmiştir. Yeni yt-dlp sürümü motor yeniden başladığında etkinleşir.

Canlı Chrome/Edge kurulumu, gerçek platform indirmeleri ve Windows
EXE/installer kabulü henüz yapılmadığından RC1 kararlı sürüm değildir.
`main` dalındaki 0.3.0 kararlı sürümü korunur.


> **Geliştirme durumu (0.4.0 RC1):** `feature/kapcatch-04-integrated-media` dalındaki yeni masaüstü sürümü hazır kaynak adaydır. Windows EXE ve gerçek Chrome/Edge kabul testleri tamamlanana kadar 0.3.0 kararlı sürümü koruyun. Kurulabilir 0.4.0 dosyası yayımlanmış değildir.

Yeni sürümde PySide6 masaüstü uygulaması, tarayıcıdaki medyaları kullanıcı onayı olmadan indirmeden listeleyen yerel eşitleme, doğrudan seçili görsel indirme, seçilen fotoğraflar için ZIP ve açık/koyu tema bulunmaktadır. Browser eklentisi yine ilk kurulumda tarayıcı güvenlik onayı gerektirir.


![Kapcatch](branding/kapcatch.png)

Kapcatch, Windows için Türkçe bir indirme merkezi ve Chrome/Edge eklentisidir.

Video ve görselleri kaynak gönderinin başlığıyla listeler. YouTube videoları ile Shorts ayrı filtrelerde gösterilir. X ana akışında doğrudan ve alıntılanmış gönderilerin videoları algılanır. YouTube ve X ana sayfalarında liste, kaydırdıkça görünür gönderilere göre güncellenir.

- Video ve ses biçimi ile kalite seçimi
- İndirilenler klasörü ve farklı kayıt konumu seçimi
- Kuyruk, aktarım boyutu, hız, kalan süre ve geçmiş
- Araç çubuğu simgesi üzerinde indirme özeti
- X ve Instagram gönderi fotoğraflarında seçim ve ZIP arşivi
- Açık sosyal platformu gösteren simge

İndirme, kullanıcının İndir veya ZIP indir düğmesine basmasıyla başlar. Platform erişimi gönderiye, oturum gereksinimine ve kaynak hizmetin yanıtına bağlıdır. Henüz sayfaya yüklenmemiş fotoğraflar görüntülendikçe algılanır.

Sürüm 0.3.0, önceki eklenti ve masaüstü düzeltmelerini aynı Windows paketinde toplar.

Kurulum için GitHub Releases bölümündeki Kapcatch-Setup-0.3.0.exe dosyasını çalıştırın. Güncelleme sırasında uygulama ve tarayıcıyı kapatın. Kurucu dosyanın kullanımda olduğunu bildirirse eski motorun kapanması gerekir.

Eklentiyi bağlamak için aşağıdaki adımları uygulayın.

1. Kapcatch içindeki Tarayıcılar ekranını açın.
2. Chrome veya Edge eklentiler sayfasını açın.
3. Geliştirici modu ve Paketlenmemiş öğe yükle seçenekleriyle kurulumdaki extension klasörünü seçin.
4. Tarayıcının gösterdiği kimliği Kapcatch'e yapıştırıp Bağla düğmesine basın.
5. Güncellemeden sonra eklentiyi yeniden yükleyip açık sosyal medya sekmesini yenileyin.

Mevcut kurulumlar için iç klasör adı KLIPIVO, bağlantı kimliği com.prism.manager ve motorun iç dosya adları korunur. Tarayıcı güvenlik onayları kullanıcının denetimindedir.

Kaynak yapısı aşağıdaki bileşenlerden oluşur.

- desktop — Windows arayüzü
- prism-extension — React ve TypeScript tarayıcı eklentisi
- prism-engine — yerel indirme motoru ve HTTP API
- native-messaging — tarayıcı bağlantısı, klasör seçimi ve fotoğraf arşivi
- installer — güncel Windows derleme betiği ve Inno Setup tanımı
- branding ve licenses — simgeler ve üçüncü taraf bildirimleri
- tests — native host ve dağıtım kontrolleri

Kaynaktan EXE derlemesi için Windows x64, uyumlu Python, Node.js, FFmpeg, FFprobe ve Deno gerekir. Inno Setup Kapcatch EXE derlemesi için gerekli değildir; Setup paketini PackPilot oluşturur. Medya araçları PATH içinde bulunmalıdır.

Proje kökünde PowerShell ile çalıştırın.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version 0.4.0-rc1 -AllowUnsignedLocalBuild

Kapcatch derleme betiği bağımlılıkları yükler, testleri çalıştırır ve çalıştırılabilir uygulamayı `dist/` klasörüne çıkarır. PackPilot kurulum paketlemesini, Ed25519 imzalamayı ve yayını gerçekleştirir; mevcut yükseltme, geri alma ve sağlık kontrolü dosyaları kaynakta korunur.

Eklentiyi geliştirmek için prism-extension klasöründe npm ci, npm run typecheck, npm test ve npm run build komutlarını kullanın.

Doğrulamanın kapsamı TEST-RAPORU.md dosyasında, üçüncü taraf bileşenleri licenses klasöründedir. Bazı eski motor testleri canlı bir motor veya eski istemci arayüzü bekler. Bu testlerin sınırlamaları raporda ayrıca belirtilmiştir.

GitHub deposuna bu kaynak klasörünün içeriği yüklenir. Windows EXE'si ve dağıtım ZIP'i GitHub Releases dosyaları olarak eklenir.
