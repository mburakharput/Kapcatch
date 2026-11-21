# Kapcatch — Masaüstü arayüz ve tarayıcı kabul sözleşmesi

Bu belge eski tema, menü, seçici, platform kartı ve tarayıcı kabul notlarının güncel özetidir. Uygulamanın kaynağı `desktop/kapcatch_qt.py` ve ilgili `desktop/` yardımcı modülleridir.

## Genel görünüm

- Ana menü sırası: **Ana Sayfa → Medyalar → Toplu İndirme → İndirmeler → Geçmiş → Tarayıcılar → Ayarlar**.
- Seçili menü, açık ve koyu temada **tek parça yuvarlatılmış mavi blok**, beyaz simge ve beyaz metindir. **Sol vurgu şeridi, kıvrım, ikinci çerçeve veya açık renkli parantez bulunmaz.** Seçili olmayan öğelerde klavye odak göstergesi korunur.
- Bütün sayfalar, kaydırma alanları, girişler, etiketler, seçim kutuları ve kontrol düğmeleri aynı açık/koyu tema yüzeylerini kullanır.
- Düğmelerin normal, hover, pressed, focus ve disabled durumları ayrıdır; tıklama sonrası yaklaşık 240 ms'lik geri bildirim işlem işleyicisini tekrar tetiklemez.
- Dikey/yatay kaydırma çubuğu, küçük Windows pencerelerinde fareyle tutulabilir; seçim kutuları tek kutu, tek tik ve etiketle doğru hizalanır.
- Medyalar ve Geçmiş gibi boş listeler tüm ekran yüksekliğini gereksiz doldurmaz. 800×600 ve daha büyük çözünürlüklerde gerekirse kaydırma, düğme erişimini korur.

## Toplu İndirme

- Platformlar analiz sonucu olduğunda **Tümü + içerik bulunan platformlar** olarak simgeli sekmelerde açılır; seçim, kalite/biçim ve ortak kayıt klasörü durumu kaybolmaz.
- Her medya kartının sağında platform adını tekrar yazmak gerekmez. Kayıt klasörü seçimi kart bazlı değil, toplu eylemlerin yanında ortaktır.
- Zengin bağlantı yapıştırırken URL başlık metnine dönüşmez. Açık/koyu tema, seçili/seçili olmayan kutular ve oynatma listesi seçeneği okunabilir olmalıdır.

## Ayarlar

Üstte simgeli yatay sekmeler: **Genel, İndirme, Motorlar, Güncelleme, Gelişmiş**. Yalnızca seçili sekmenin içeriği görünür. Gerçekte uygulanmamış dil veya indirme sonrası işlem seçenekleri çalışıyormuş gibi gösterilmez.

## Tarayıcılar ve geçmiş

- Chrome ve Edge ana satırlarda kalır; Brave, Vivaldi, Opera ve Opera GX diğer Chromium tarayıcıları açılır seçicisinden gösterilir. Seçicide belirgin aşağı ok vardır. Kurulu tarayıcıda gerçek EXE simgesi kullanılır.
- Bir tarayıcının eklentiyi yükleyebilmesi, Native Messaging bağlantısının Windows üzerinde kabul edildiği anlamına gelmez; her tarayıcı ayrı sınanır.
- **Geçmiş → Yeniden dene** yalnızca başarısız/iptal edilmiş görev seçildiğinde etkinleşir ve yeni görev oluşturmadan önce açık onay ister. **Kayıt klasörünü aç**, geçerli klasör bulunduğunda; **Dosyayı aç**, çıktı dosyası gerçekten bulunduğunda etkinleşir.

## Test kanıtı

`tests/test_desktop_qt_smoke.py`, `tests/test_control_feedback_qt.py`, `tests/test_browser_history_qt.py`, `tests/test_nav_active_style_contract.py`, `tests/test_settings_tabs_qt.py`, `tests/test_checkbox_alignment_qt.py` ve diğer arayüz sözleşme testleri çalıştırılmalıdır. Birim testleri gerçek Windows görsel kabulünün yerini almaz.

## Platformlar menüsü

Sol menüde 20 tanınan platform sosyal medya, video/canlı yayın ve ses gruplarında gösterilir. Platform simgesine veya adına tıklamak sabit resmî HTTPS ana sayfasını sistem tarayıcısında açar. Bu menü indirme başlatmaz, herhangi bir kullanıcı URL'sini çalıştırmaz veya indirme/SSRF güvenlik politikasını değiştirmez. Her platformdaki her içeriğin indirilmesi garanti değildir.

## Platform markaları ve Toplu İndirme

Platformlar sayfası ve Toplu İndirme analiz sekmeleri aynı `desktop/platform_icons.py` yordamını ve `desktop/assets/platforms/*.png` yerel marka görsellerini kullanır. Ağdan simge indirilmez. PyInstaller derlemesi `installer/build-windows.ps1` içindeki `--add-data` ile bu dizini paketler. Kaynak ve dağıtım modunda platform anahtarları `platform_catalog.py` ile uyumludur; `all`/`other` yalnızca yapay grup simgeleridir. Marka kaynağı ve lisans bilgisi `licenses/THIRD-PARTY.md` içindedir.
