# Kapcatch — Çevrim dışı/çevrim içi kurucu bileşenleri

Kurucu seçenekleri ve Setup çıktıları **PackPilot** tarafından yönetilir. Kapcatch `build-windows.ps1 -Version` yalnızca bütün çalışma dosyalarını `dist/` içine derler; internetten runtime kurma işlemini son kullanıcı izni olmadan başlatmaz.

## Çevrim dışı kurucu (varsayılan)

PackPilot bütün uygulama bileşenlerini, FFmpeg, FFprobe ve Deno'yu paketler; hedef bilgisayarda çalışma zamanı indirilmesi gerekmemelidir.

## Çevrim içi kurucu (isteğe bağlı)

PackPilot FFmpeg/FFprobe/Deno'yu kurucudan dışlayabilir. Bileşenler yalnızca *inceleme sırasında sabitlenmiş HTTPS URL ve SHA-256 değerleri* içeren bir `runtime-assets.json` manifestiyle indirilir. `installer/resolve-runtime.ps1` önce tarar, kullanıcıya sonuçları ve indirme onayını gösterir; mevcut sistem araçlarını değiştirmez, yalnızca doğrulanmış dosyaları Kapcatch'ın dizinine alır. İptal, yanlış hash, yönlendirme, bağlantı kesintisi ve kurulum geri alma durumlarında işlem başarısız sayılmalıdır.

Manifest alanları: `schema: 1`, `tools.ffmpeg`, `tools.ffprobe`, `tools.deno`; her öğe için `url`, `sha256`, `binary_sha256`, `archive_entry`. **Örnek/yer tutucu hash veya URL içeren manifest yayımlanamaz.**

`installer/Kapcatch-Windows.iss`, `upgrade-guard.ps1`, `upgrade-rollback.ps1` ve `verify-installed.ps1` güvenlik yardımcıları olarak korunur. PackPilot bunları kendi genel kurulum akışına entegre eder. Mevcut indirme/klasör/token durumu korunur; kurulum sonrası bileşen doğrulama ve motor sağlığı kontrolü yapılır.

Bu seçenekler gerçek Windows üzerinde ayrıca denenmeden yayımlama onayı verilmemelidir. Teknik kimlik ve veri koruma hakkında: `docs/COMPATIBILITY.md`.
