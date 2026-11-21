# İndirmeler sayfası — sonuçların görünür kalması

- Devam eden işler `İndirme kuyruğu` listesinde kalır.
- Biten/başarısız/iptal edilen işler `Son indirme sonuçları` listesinde (en son 8) görünür; bu işler ayrıca `Geçmiş` sayfasında tutulur.
- Kayıtlar motorun `/api/tasks` yanıtından alınır; motor kayıtları temizlerse veya uzun süre sonra silerse bölümden de kalkabilir.
- Her iki listede widget arkasındaki gizli URL metni kaldırıldı. Başlık/metadata uzunluğu değişen DPI değerlerinde kısaltılır; tam başlık tooltip üzerinden erişilebilir.
- Kuyruk işlemleri yalnızca etkin sıradaki görevleri yönetir. Tamamlanan dosya açma/klasör açma işlemleri `Geçmiş` menüsündedir.

## Windows kabul kontrolü

1. X, YouTube ve Instagram gibi izinli üç indirmeyi başlatın.
2. `%100` veya işleniyor sonrasında görevlerin kuyruktan kaybolup `Son indirme sonuçları` altında `Tamamlandı` görünümünde kaldığını kontrol edin.
3. Bir hatalı işin `Başarısız` olarak göründüğünü ve Geçmiş'te detayının erişilebilir olduğunu doğrulayın.
4. 800x600 ve büyük ekranlarda, %100/%125/%150 DPI ile başlık/detay alanlarının üst üste binmediğini kontrol edin.
5. `python -m pytest tests/test_download_result_visibility_contract.py tests/test_desktop_qt_smoke.py tests/test_task_cards_04.py -q` çalıştırın.
