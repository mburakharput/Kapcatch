# Kapcatch 0.3.0 doğrulama raporu

0.3.0, güncel eklenti ve motor kaynaklarının temiz bir dağıtımda birleştirilmesidir.

Bu sürümde eklentinin TypeScript denetimi, üretim derlemesi ve 84 birim testi geçti. Temiz kaynak klasöründeki native host, ZIP arşivi ve dağıtım kontrollerinin 15 testi ile 5 alt testi geçti. Motorun komut, bayt ilerlemesi ve X biçim ayrıştırması için 6 hedefli testi geçti.

Motorun hedefli testleri bu oturumun yerel ağ kısıtlaması nedeniyle ağ kullanmayan bir asyncio test döngüsünde çalıştırıldı. Bu uyarlama dağıtılan kaynak koduna eklenmedi.

Masaüstü arayüzündeki ekranların açılması ve görev API'sindeki bayt alanlarının aktarılması doğrulandı. Üç EXE'nin Windows dosya özellikleri 0.3.0 sürümünü bildiriyor. Paketli yt-dlp sürümünün sistemde kullanılan 2026.10.26 ile eşleşmesi, curl-cffi hedeflerinin ve gallery-dl girişinin bulunması kontrol edildi.

Önceki sürüm kontrollerinde paketlenmiş motor/native host ile X, Pinterest, Dailymotion ve TikTok biçim sorguları başarılıydı. Bu temizleme sürümünde bu sitelerde yeniden canlı indirme başlatılmadı. Canlı Edge oturumunda son görsel kabul testi ve kurucunun kullanıcı profiline kurulması yapılmadı.

Motor testleri arasında eski HTTPX arayüzünü veya elle başlatılmış motoru bekleyen dosyalar korunur. Bunlar bu sürümün geçen test sayısına dahil değildir. Önceki kapsamlı koşuda eski HTTPX istemcisi ve kimlik doğrulama varsayımları nedeniyle hatalar vermişlerdi.

Kaynak tesliminden eski kurucular, bağımlılık klasörleri, derleme çıktıları, geçici profiller, erişim anahtarları, görev geçmişi, önbellekler ve eski kurulum belgeleri çıkarıldı. Dosya yapısı ve SHA-256 kontrolü paketleme sonunda doğrulanır.

Paketleme sonunda 0.3.0 motoruyla Unicode adlı yerel MP4 aktarımı ve dosya içeriği doğrulandı. Paketli native host protokolü 4 olarak doğrulandı.
