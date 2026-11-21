# Kapcatch — Eski kurulumlarla uyumluluk

Kapcatch yeni ürün adıdır. Önceki prototiplerde Prism ve KLIPIVO adları kullanılmıştır. Bunlardan kalan bazı **dışarıdan görülemeyen teknik kimlikler**, mevcut kurulumların ayarlarını, kuyruklarını ve Chrome/Edge köprü bağlantılarını korumak için şimdilik değişmeden bırakılmıştır.

| Eski teknik kimlik | Neden korunur? |
| --- | --- |
| `prism-engine/`, `prism-extension/` | Kod/derleme dizinleri ve göreli yollar; topluca yeniden adlandırma tüm derleme ve test zincirini etkiler |
| `prism-motor.exe`, `prism-native-host.exe` | Kurulu motor ve köprü çağrıları ile sağlık kontrolleri |
| `com.prism.manager` | Tarayıcı Native Messaging host kayıt adı; değişirse mevcut eklenti ve kayıt bağlantısı kopabilir |
| `X-Prism-Token` | Yerel HTTP API kimlik doğrulama sözleşmesi |
| `KLIPIVO_HOME`, `KLIPIVO_PORT`, `~/.prism` | Kullanıcının mevcut indirme kuyruğu, token, motor ayarları ve test profili |
| `prism_downloads`, `prism_history`, `prism_settings`, `prism_motor_health` | Tarayıcıda saklanan kullanıcı verileri |
| `PRISM_PROGRESS:`, `PRISM_OUTPUT:` | yt-dlp işleyicisi ve testlerin karşılıklı kullandığı çıktı ayrıştırma işaretleri |
| `KLIPIVO` kurulum/uygulama-verisi dizinleri | Yerinde güncelleme ve var olan ayarlara erişim; taşıma yapılmadan değiştirilmemeli |

Bunlar artık **ürün/marka adı olarak kullanılmaz**. Yeni arayüz metinleri, dokümantasyon, ZIP çıktısı ve yeni geliştirilen özelliklerin adları **Kapcatch** kullanır. Eski eklenti verisini/kullanıcı ayarlarını silecek veya farklı dizine taşıyacak bir yeniden adlandırma ancak tek seferlik, geri alınabilir veri geçişi, eski ve yeni kimliği birlikte okuma, Windows kayıt düzeltmesi ve yükseltme/geri alma testlerinden sonra yapılabilir.

Kapcatch'ı paketleme, imzalama ve yayımlama için tek yetkili araç **PackPilot**'tır. Eski kapcatch masaüstü başlangıç dosyası ve ayrı `.spec` artık kullanılmaz; güncel giriş noktası `desktop/kapcatch_qt.py` ve uygulama derleyicisi `installer/build-windows.ps1`'dir.
