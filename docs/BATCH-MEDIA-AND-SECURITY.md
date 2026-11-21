# Kapcatch — Toplu medya ve ağ güvenliği

Bu belge önceki çoklu bağlantı geliştirme ve güvenlik kabul notlarını tek yerde toplar. Ayrıntılı gerçek davranışın kaynağı `prism-engine/core/batch_media.py`, `prism-engine/core/process_manager.py`, `desktop/thumbnail_security.py`, `desktop/url_paste.py` ve bu modüllerin testleridir.

## Mevcut toplu medya akışı

- Birden çok HTTP(S) medya adresi girilebilir. Satır, virgül ve boşluk ayrımı ile yinelenen içeriklerin güvenli eşleştirilmesi kullanılır; yalnızca içerik kimliğini değiştirmeyen parametreler ayıklanır.
- Analiz, mevcut yt-dlp alt süreçleriyle **indirme görevinden ayrı** yapılır; bir başarısız bağlantı diğerlerini durdurmaz. Başarılı sonuçlar süre aşımında korunur.
- Analiz limitleri: en fazla **30 URL**, **16.000 karakter** toplam girdi, URL başına **2.048 karakter**, en fazla **3 eşzamanlı analiz**; tekil analizde ve genel süre sınırlarında kodun uyguladığı kesmeler geçerlidir. Limitlerin kesin güncel değerleri için kaynak sabitlerine bakın.
- Medya önizleme kartlarında başlık, kapak, süre, kalite ve biçim bilgileri görüntülenir. Platform sekmeleri kartları filtreler; seçim, kalite ve ortak kayıt klasörü sekme geçişlerinde korunur.
- Toplu indirme yalnızca açık kullanıcı onayından sonra mevcut `TaskManager` kuyruğuna görev ekler. Aktif yinelenen görevler uyarılır. Geçmiş ve devam/iptal davranışları mevcut motor tarafından yönetilir.
- Oynatma listeleri ayrı analiz yolunda ve içerik sayısı/süre sınırlarıyla ele alınır; metadata alınamıyorsa güvenli tekil URL akışı korunur.

## URL yapıştırma ve kart görünümü

- `desktop/url_paste.py` zengin HTML bağlarında görünür başlık yerine güvenli HTTP(S) hedefini alır; bağlantıdan sonra imleç sonraki satıra hazırlanır. Düz metin sadece video başlığıysa kullanıcıya geçerli URL uyarısı verilir.
- Platform sekmeleri ayrı kart listelerini gösterir; kartların üzerinde gereksiz ikinci platform etiketi bulunmaz. Her kartın biçim/kalite seçimi bağımsız, kayıt klasörü ortaktır.
- `desktop/visible_checkbox.py` kendi seçim kutusunu ve etiketini çakışmadan çizer; kaydırma çubukları ortak stillerle genişletilir.

## Güvenlik denetimleri ve sınırları

- Analiz URL girişlerinde şema, host, DNS sonucu ve özel/yerel IP denetimleri yapılır; DNS doğrulamasına üst süre sınırı uygulanır. Metadata için ortam proxy'si kapatılır.
- yt-dlp metadata işleminin `stdout` ve `stderr` çıktıları boyut sınırına tabidir; iptalde ve fazla çıktı halinde alt süreç temizlenir; bozuk JSON kullanıcıya yalıtılmış hata olarak döner.
- Kapak görselleri için HTTPS ve izinli CDN sınırlaması, DNS yanıtlarının denetimi ve TLS doğrulaması vardır. `desktop/thumbnail_security.py` doğrulanan genel IP'ye sabitlenmiş soket bağlantısı kurmayı hedefler; bağlantının hedef alan adı için TLS kontrolü korunur.
- **Yeni korumalı proxy (20 Kasım 2026):** `core/ssrf_proxy.py`, yt-dlp'nin format analizi, oynatma listesi analizi ve indirme komutlarına *iş başına yalnızca 127.0.0.1 üzerinde çalışan* HTTP CONNECT proxy uygular. Her yeni bağlantıda 80/443 port kuralı, özel/yerel/rezerve IP engeli, DNS sonuçlarının tamamının denetimi ve doğrulanmış IP'ye doğrudan socket bağlantısı uygulanır; HTTP yeniden yönlendirmelerinin yeni isteği tekrar proxy denetiminden geçer. Çakışan `--proxy` CLI argümanları kaldırılır. Testler DNS rebinding, doğrudan IP, port ve argüman değiştirme girişimlerini kapsar.
- **Ek alt süreç koruması (20 Kasım 2026):** `gallery-dl` komutlarına iş başına aynı korumalı proxy zorlanır. Kapcatch tarafından **doğrudan** başlatılan yerel FFmpeg dönüştürme çağrılarında `file,pipe` protokol beyaz listesi kullanılır; URL/protokol argümanları ve beyaz liste değiştirme girişimleri reddedilir (`core/local_media_policy.py`). Bu kontroller, yt-dlp tarafından ayrıca başlatılan FFmpeg için geçerli değildir.
- **yt-dlp harici indirici sınırı (20 Kasım 2026):** `guarded_yt_dlp_command()` metadata ve indirme komutlarına korumalı `--proxy` ile `--downloader native` ekler; harici indirici, `--exec`, alternatif yapılandırma ve eklenti dizini gibi riskli komut anahtarlarını reddeder. Böylece standart indirme yolunda harici indirme aracı seçilmesi önlenir; yt-dlp son işleyicileri veya Deno gibi yardımcı süreçlere işletim sistemi ağ yasağı getirmez. Bazı akış protokollerinde uyumluluk değişebilir, canlı platform testleri gereklidir.
- **Kalan önemli risk:** Bu geçit *kendisinden geçen* bağlantıları denetler. yt-dlp/curl-cffi'nin proxy'yi atlayan ağ yolları, JS çalışma zamanları, yt-dlp tarafından başlatılan FFmpeg, JavaScript çalışma zamanları veya başka yardımcı alt süreçler için Windows Firewall/WFP düzeyinde **doğrudan soket engeli uygulanmadı**. Bu nedenle "tam SSRF izolasyonu" iddiası **yoktur**. Tam güvenlik kabulü için Windows üzerinde fail-closed süreç/alt süreç ağ yalıtımı ve canlı HTTPS/HTTP yönlendirme kanıtları gereklidir.
- DRM, izinsiz erişim veya tarayıcı güvenlik onaylarını atlatma bu projenin kapsamı değildir.

## Kanıt ve doğrulama

- Motor ve toplu medya testleri: `prism-engine/tests/test_batch_media.py`, `test_batch_limits.py`, `test_batch_resilience.py`, `test_batch_dns_guard.py`, `test_ssrf_proxy.py`.
- Arayüz ve bütünlük testleri: `tests/test_batch_*`, `tests/test_thumbnail_*`, `tests/test_batch_url_paste.py` ve `tests/test_selection_scroll_accessibility_contract.py`.
- Windows gerçek medya, tarayıcı Native Messaging, motor yeniden başlatma ve tam ağ izolasyonu kabulü kaynak birim testlerinden ayrıdır: `docs/TEST-AND-ACCEPTANCE.md`.

## Windows düzeyindeki sonraki güvenlik kabulü

- Korumalı proxy, gallery-dl proxy parametresi ve doğrudan FFmpeg protokol kısıtlamaları **işletim sistemi egress duvarı değildir**.
- `python.exe` için körlemesine Windows Güvenlik Duvarı kuralı oluşturulmaz: başka Python uygulamalarını da engelleyebilir; tek başına yardımcı alt süreçleri kapsamaz.
- Tam izolasyon için yalnızca Kapcatch'a ait özel bir çalıştırıcı/izole işlem kimliği üzerinden uygulanmış, alt süreçleri de kapsayan WFP/AppContainer benzeri dış bağlantı engeli ve Windows üzerinde paketli sürümle canlı ağ izleri gerekir. Ayrıcalıklı kurallar kullanıcı onayı ve geri alma yolu olmadan otomatik kurulmaz.
- Tam izolasyon onayına kadar güvenlik iddiası **proxy ve FFmpeg protokol sınırlaması** seviyesindedir.

## Windows ağ kuralı deneme altyapısı — izolasyon kabulü DEĞİL

`installer/network-isolation.ps1` yalnızca uygulamaya ait `isolation-tools` dizinindeki **ayrı EXE** dosyaları için açık yönetici onayıyla giden bağlantıyı engelleme kuralları oluşturabilir. Varsayılan `-Action Status` hiçbir şeyi değiştirmez. `-Action Install` için dört ayrı dosyanın tamamı gerekir; eksik dosyada kural kurulmaz; başarısız kısmi kurulum geri alınır. `-Action Remove` yalnızca Kapcatch'ın isimlendirilmiş deneysel kurallarını kaldırır.

Bu betik **varsayılan Kapcatch yüklemesinde etkin değildir**: mevcut yt-dlp/gallery-dl çağrıları birçok kurulumda motorla aynı `python.exe` veya paketlenmiş EXE içinden başlatıldığı için program adına bağlı firewall kuralları motoru da engelleyebilir. Ayrıca kuralın kurulu olması, tüm alt süreçlerin kuralı kullandığı, loopback proxy bağlantısının açık kaldığı veya başka yardımcı süreçlerin egress yapamadığı anlamına gelmez. İşlevsel izolasyon için özel yürütülebilir dosyalar, süreç başlatma politikasının bu dosyalara bağlanması, WFP/AppContainer süreç kapsamı ve Windows canlı ağ kanıtları gereklidir. Bu olmadan **tam izolasyon tamamlandı** diye işaretlenmez.

Salt okunur durum: `powershell -NoProfile -File .\installer\network-isolation.ps1 -Action Status`. Kullanıcı onayı olmadan `Install` komutunu çalıştırmayın. Microsoft belgeleri: `New-NetFirewallRule` (program başına giden engelleme), Windows Filtering Platform ve AppContainer isolation.
