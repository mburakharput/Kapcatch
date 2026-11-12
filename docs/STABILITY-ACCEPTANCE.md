# Kapcatch 0.4.0 RC1 — Kararlılık kabul notları

**Durum:** Kaynak düzeltmeleri geliştirme dalına kaydedildi; Windows üzerinde
yeni tam kaynak regresyonu, gerçek Chrome/Edge, Inno Setup ve geri dönüş kabulü
**henüz çalıştırılmadı**. Bu metin testlerin başarılı geçtiği iddiası değildir.

## Geliştirme ve geri dönüş

- Geliştirme: `feature/kapcatch-04-integrated-media`
- Kod değişiklikleri öncesi yedek:
  `backup/kapcatch-0.4.0-rc1-before-stability-20261112`
- `main` korunur; GitHub Actions ve otomatik GitHub yayınlama kullanılmaz.
- Mevcut `prism-engine/`, `prism-extension/`, `desktop/` yolları
  iç içe bağımlılıklar ve kurulum kaynakları nedeniyle yerinde bırakılmıştır;
  geriye uyumsuz toplu klasör taşıma yapılmadı.

## Önce Windows kaynak doğrulaması

PowerShell'i mevcut Kapcatch kaynak klasöründe aç:

```powershell
git pull --ff-only
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\verify-source.ps1
```

Bunun içerisinde Python syntax, ayrı regresyon testleri, HTTP localhost
bütünlük ve devam ettirme testleri, Native Messaging sözleşmesi,
PySide6 offscreen görünüm, TypeScript typecheck, Vitest ve eklenti
derleme kontrolü vardır. **Başlat.bat /test** mevcut yerel kaynak akışı
için kullanılabilir. Bir test düşerse sonraki basamağa geçme.

## Windows canlı kabul (kullanıcı onaylı)

1. Kaynak motoru aç: `Başlat.bat`. Sistem görevlerini ve indirme geçmişini
   kontrol et. `800×600`, `1024×768`, `1280×850`, `1920×1080`
   boyutlarında açık/koyu tema, gezinme ve kaydırmayı kontrol et.
2. API, kullanıcı onayı olmadan indirme başlatmamalı. Deneme sırasında
   popup/sekme kapatıldığında kaynak motor işi sürdürmeli.
3. Genel HTTP dosyasında Range / no-Range / ağ kopması / devam / durdurma
   / SHA-256 bozma testlerini kontrollü bir kaynaktan gerçekleştir.
   **Yeniden kuyruğa alma, kaldığı bayttan devam etti anlamına gelmez.**
4. MP4 ve MP3 format analizini doğrula; seçilmeyen çözünürlük ve
   bit hızı konusunda sessiz kalite düşüşü olmamalı.
5. Güncel Native Host v7 ile hem kaynak hem indirilmiş sosyal medya
   videosundan GIF, MP4 kesme ve PNG dene; sayfa ekran görüntüsü
   ayrı tarayıcı işlevi olduğundan tek başına kanıt değildir.
6. Tarayıcı kimliklerini Chrome ve Edge'de ayrı ayrı eşleştir.

## Paket ve geri alma (yalnızca kaynak testleri geçerse)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -UseInstalledDependencies
```

Bu komut Windows üzerinde EXE ve Inno Setup 6 gerektirir. Başarılı olursa
yerel `release/` klasöründe Setup, `extension/`, kaynak ZIP,
`SHA256SUMS.txt` ve derleme sürüm bilgisi beklenir. GitHub release
yayınlamaz.

Kurulum kabulünde şu senaryolar **elle doğrulanmalıdır**:
- Eski sürümde aktif indirme varken yükseltme **engellenir**.
- Aktif indirme yokken çalışan motor kilitli DLL bırakmadan kapanır.
- Paket SHA-256 doğrulaması ve izole sağlık profiliyle motor açılışı
  başarılıysa yükseltme tamamlanır.
- Hatalı/eksik paket veya health başarısızlığında yedek geri yüklenir.
- Gerçek `tasks.json`, `engine-token`, kayıt klasörü ve tercihler
  korunur; sağlık testi geçici profil kullanır.
- Yedekleme/geri alma başarısızsa kurulum otomatik başarı diye sunulmaz.

## Doğrulama tablosu

| İnceleme | Sonuç |
| --- | --- |
| GitHub kaynak değişiklikleri | Kaydedildi |
| Windows tam regresyon | **Çalıştırılmadı (bu değişikliklerden sonra)** |
| Tarayıcı canlı indirme | **Çalıştırılmadı** |
| Windows EXE / Setup | **Oluşturulmadı** |
| Gerçek rollback / DLL kilidi denemesi | **Çalıştırılmadı** |
| Yeni GitHub sürümü | **Yayınlanmadı** |

**Yayın kapısı:** Gerçek kurulum + Chrome/Edge + motor devam ettirme testleri
geçmeden RC1 `stable` yapılmamalıdır.
