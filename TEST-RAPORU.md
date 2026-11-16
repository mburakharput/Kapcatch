# Kapcatch — Kaynak doğrulama ve kabul durumu

**Tarih:** 16 Kasım 2026

## Doğrulananlar

Kullanıcının Windows kaynak klasöründe `installer/verify-source.ps1` başarıyla tamamlandı. Sağlanan çalıştırma çıktısında **11 Vitest dosyası, 93 test başarılı** ve `vite build` üretim derlemesi başarılı. Daha önceki güncellemelerden sonra kaynak doğrulamada karşılaşılan test sözleşmesi, Python Unicode açıklaması ve eksik npm bağımlılık kontrolü sorunları giderildi.

Bu belge bütün geçmiş sürüm test sayılarını birbirine eklemez. `Kapcatch source verified; no Windows EXE has been built.` satırı kaynak kapısının başarı durumunu belirtir; EXE/Setup için kanıt değildir.

## Henüz doğrulanmayanlar

- Son kaynak değişikliklerinden **sonra** tüm regresyonların yeniden çalıştırılması
- Windows EXE üretimi, EXE içinde `-Version` ve simge/sürüm kaynaklarının incelenmesi
- PackPilot ile Setup oluşturma, imzalama, kaynak bütünlüğü ve GitHub taslak/yayın akışı
- Gerçek Chrome/Edge Native Messaging eşleştirme ve canlı platform indirmeleri
- Aktif indirme sırasında yükseltme engeli, başarısız kurulumdan geri alma, veri koruma ve sağlık kontrolü

## Çalıştırma

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
```

EXE ve kurulum testlerinde PackPilot'ın kendi kayıtları esastır. Geçmeyen bir kabul adımı önce kaynağında düzeltilmeli; sırf yeşile dönmesi için test devre dışı bırakılmamalıdır.
