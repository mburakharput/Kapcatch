# Kapcatch — Kararlılık ve Windows kabul kontrolü

Bu sayfa **kaynak testleriyle** gerçek Windows kurulum kabulünün farklı olduğunu açıkça ayırır. Geçmiş geliştirme dalına ait eski sonuçlar, güncel derlemenin onayı sayılmaz.

## Kaynak doğrulaması

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
```

Kullanıcının 16 Kasım 2026 tarihli çalıştırmasında kaynak doğrulaması başarılı; 11 eklenti test dosyası/93 eklenti testi ve Vite üretim derlemesi geçti. Sonrasındaki isim ve belge temizliği için genel regresyonlar henüz yeniden çalıştırılmadı.

## Sürüm girilerek EXE hazırlığı

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version "0.4.0-rc1" -AllowUnsignedLocalBuild
```

Bu işlem `dist/` altında çalıştırılabilir dosyaları hazırlar; **Inno Setup veya başka kurucu çağırmaz**, `SHA256SUMS.txt` dağıtım dosyasını üretmez. Kaynak içi `kapcatch-component-manifest.json` bileşenlerin SHA-256 bütünlüğü içindir. Nihai sürüm ve imza PackPilot tarafından yönetilir.

## PackPilot ile canlı kabul (ayrıca yapılmalı)

1. PackPilot'tan `-Version`, yayıncı, ürün adı, açıklama ve simge derleme öncesinde verilir; üç EXE'nin sürüm bilgileri ve masaüstü sürüm gösterimi doğrulanır.
2. Derlenen eklenti manifestindeki sürümün talep edilen sürümle tutarlı olduğu doğrulanır.
3. PackPilot kurucusuyla ilk kurulum, mevcut kurulumun üzerine yükseltme ve başarısız kurulumdan geri alma çalıştırılır.
4. Etkin indirme varken güncelleme engellenmeli; görev geçmişi, API token'ı ve kullanıcı dizinleri korunmalıdır.
5. SHA-256 doğrulaması ve izole motor `/api/health` testi geçmeden kurulum başarılı sayılmamalıdır.
6. Chrome/Edge eklenti kimliği, Native Messaging kayıtları, motor bağlantısı ve kullanıcı onaylı indirme akışı gerçek Windows üzerinde sınanmalıdır.
7. Ed25519 manifest imzası; yanlış anahtar, değiştirilmiş Setup, hatalı sürüm/isim/etiket için olumsuz testlerden geçmelidir.
8. Draft yayın ve nihai yayın yalnızca PackPilot'ın açık onay akışıyla yapılır.

**Durum:** Son kaynak testleri geçmiştir; bu kontrol listesindeki gerçek Windows EXE/Setup/rollback ve canlı tarayıcı kabulü henüz doğrulanmış değildir. Doğrulanmayan aşamalar “geçti” olarak yazılmamalıdır.
