- GIF başlatmadan önce Native Host v7 uyumluluğu doğrulanır; eski/eksik yerel bileşen için açık hata gösterilir ve paketli host'un eksik yt-dlp motorunu yanlış komutla başlatması engellenir
- Sosyal medyada oynayan veya eklentide algılanan videolardan kullanıcı onayıyla GIF/MP4/PNG: Native Host v7, geçici 30 saniyelik yt-dlp bölümü, FFmpeg dönüştürme ve otomatik geçici dosya temizliği
- Video Araçları görünümü Oynatma / GIF-Kesme / Kare Yakala alt sekmelerine ayrıldı; açık/koyu tema kontrastı düzeltildi ve mevcut kontroller korunarak sekme regresyonları eklendi
# Kapcatch 0.4.0 RC1 — geliştirici adayı

Bu sürüm GitHub'daki geliştirme dalında hazırlanmıştır. Windows kurulum EXE'si henüz derlenmemiş ve gerçek tarayıcı kabul testleri tamamlanmamıştır.

- PySide6 tabanlı yeni Windows arayüzü ve açık/koyu tema
- Chrome/Edge eklentisinde Video Araçları: 0.5x–3x hız, ses, sessize alma, A–B tekrar
- Açık sayfadaki videonun görünen karesini PNG olarak kaydetme
- Tamamlanmış Kapcatch indirmesini veya seçilen yerel videoyu GIF'e dönüştürme, MP4 kesme, PNG kare çıkarma
- FFmpeg işlemlerinde kullanıcı onayı, 30 saniyelik bölüm sınırı, dosya güvenliği ve orijinalin korunması
- Native Messaging protokolü v6, eski bağlantı programı için anlaşılır hata
- Video araçları için çevrimdışı ve gerçek FFmpeg dönüştürme testleri
- Uygulama genelinde kalite/biçim/filtre/tema seçicilerinin keskin sistem oku yerine yumuşak anti-aliased chevron ile düzenlenmesi; Chrome/Edge ortak ızgara hizalaması ve koyu temada kontrastlı logo zemini
- Windows 0xC0000005 çökmesi için Qt işçi/sinyal ömrü, arayüz kapanışında havuz boşaltma ve yenileme çakışması korumaları
- Kaynak testinde Python faulthandler tanılama ve Qt işçi kapanış stres regresyonu
- Ekran görüntüsü sonrası koyu tema etiketlerinin kontrastı düzeltildi; ana sayfa hızlı işlem kartları eklendi
- Kaynak modunda doğru derlenmiş eklenti klasörü gösterilir; Native Messaging gerektiren işlemler kurulum yoksa pasif kalır
- Medya listesi boşsa kaynak testindeki ayrı port ve kurulu eklenti arasındaki bağlantı sınırlaması açıklanır
- Paketli motor korunarak, resmi yt-dlp.exe için SHA-256 doğrulamalı bağımsız güncelleme ve güvenli geri dönüş
- Tarayıcıdan gerçek gönderi başlığının Native Messaging ve görev geçmişine taşınması
- Actions kullanmadan `installer/test-windows.ps1` ile ayrı port/profilde kaynak modunda Windows testi
- Yerel kaynak testlerini geçmeden Windows kurulumunu başlatmayan paketleme denetimi
- Aktif indirmeler sürüyorsa kaynak testi kapanışında motorun korunması
- Bütünlüğü doğrulanmayan harici yt-dlp dosyası yerine paketli motorun kullanılması

- İndirme kuyruğu ve geçmişte başlıklı, hız/byte/ilerleme ayrıntılı görev kartları; başlıklar yeniden açılışta korunur
- Ayarlarda resmî yayımın SHA-256 ve boyutuyla doğrulanan, iki ayrı kullanıcı onayı isteyen yükseltme
- Kurulum bileşenlerinin yerel SHA-256 tutarlılık denetimi ve tarayıcı eşleştirmesini onarma
- Otomatik GitHub Actions tetikleyicisi kapatıldı; bağımsız yerel `installer/verify-source.ps1` doğrulama betiği
- Güncelleme özel GitHub deposunda kamuya açık yayın yoksa çalışmaz; sessiz kurulum veya paketlenmiş yt-dlp'nin bağımsız değişimi yapılmaz

- Masaüstünde görsel kapaklı medya kartları ve arka planda sınırlandırılmış küçük resim yükleme
- Farklı sekmelerden gelen aynı medyanın tek kartta gösterilmesi
- MP3/M4A için 128/192/256/320 kb/sn kalite seçimi
- Kapak URL'si izin listesi, dosya boyutu ve medya türü güvenlik testleri
- Tarayıcıdaki görünür medyaların masaüstüne pasif, süreli ve kimlik bilgisi içermeyen aktarımı
- Videolar/görseller/sesler filtreleri; tek görsel ve seçilen fotoğrafları ZIP indirme akışı
- Gerçek kalite, klasör, MP4/MKV/WebM/MP3/M4A seçimleri
- İndirme hızı, bayt, kuyruk, görev durumu, geçmiş, iptal, onayla devam ve yeniden deneme
- Chrome/Edge eşleştirmesinde yönlendirilmiş ilk açılış
- Yeni motor yetenek kontrolü, native protokol v5
- Güvenli HTTPS medya CDN görsel indirme ve dosya çakışma koruması
- Geçersiz npm kilit kaydı düzeltmesi; kaynak/Qt/eklenti test kapıları

## Değişmeyen temel kurallar

- Mevcut Prism motoru, mevcut eklenti bağlayıcıları ve com.prism.manager kimliği korunur.
- Medya algılama otomatik, indirme yalnızca kullanıcı tıklamasıyla gerçekleşir.
- Mağaza dışı eklentileri tarayıcı güvenlik onayı olmadan sessizce etkinleştirme yapılmaz.
- DRM ve platform erişim kısıtlarını aşma hedeflenmez.

---

# Kapcatch 0.3.0

YouTube ana akış algılama, Shorts filtresi, X alıntı videoları, fotoğraf ZIP, motor ilerlemesi ve tek Windows paketindeki önceki düzeltmeler.
