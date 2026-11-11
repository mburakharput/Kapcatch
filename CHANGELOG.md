# Kapcatch 0.4.0 RC1 — geliştirici adayı

Bu sürüm GitHub'daki geliştirme dalında hazırlanmıştır. Windows kurulum EXE'si henüz derlenmemiş ve gerçek tarayıcı kabul testleri tamamlanmamıştır.

- PySide6 tabanlı yeni Windows arayüzü ve açık/koyu tema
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
