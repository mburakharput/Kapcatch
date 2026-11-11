# Kapcatch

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
Uygulama kendisini sessizce güncellemez. Bağımsız yt-dlp motor güncellemesi
ise mevcut PyInstaller paket mimarisinde ayrı bir çalışma gerektirir.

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

Kaynaktan derleme için Windows x64, Python 3.13, Node.js, FFmpeg, FFprobe, Deno ve Inno Setup 6 gerekir. Medya araçları PATH içinde bulunmalıdır.

Proje kökünde PowerShell ile çalıştırın.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1

Betik bağımlılıkları yükler, testleri çalıştırır ve EXE'leri paketler. Eksik motor, native host veya medya bileşeni derlemeyi durdurur. Inno Setup hem sistem hem kullanıcının LocalAppData altındaki Programs klasöründe aranır.

Eklentiyi geliştirmek için prism-extension klasöründe npm ci, npm run typecheck, npm test ve npm run build komutlarını kullanın.

Doğrulamanın kapsamı TEST-RAPORU.md dosyasında, üçüncü taraf bileşenleri licenses klasöründedir. Bazı eski motor testleri canlı bir motor veya eski istemci arayüzü bekler. Bu testlerin sınırlamaları raporda ayrıca belirtilmiştir.

GitHub deposuna bu kaynak klasörünün içeriği yüklenir. Windows EXE'si ve dağıtım ZIP'i GitHub Releases dosyaları olarak eklenir.
