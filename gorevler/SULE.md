# Şule: dashboard, pitch, video, gönderim

Önce [`ORTAK.md`](ORTAK.md)'yi oku.

- **İşaretin:** `ş`
- **Demodaki makinen:** C (W2 ve ekran kaydı)
- **Dokunduğun yerler:** `web/`, `vercel.json`, `docs/pitch.md`, `docs/video.md`, README'nin en üst paragrafı ve "Demo" bölümü

Puanın %20'si topluluk oyu, %8'i sunum. 90 saniyelik video ve dürüst pitch ayrıca kapı şartı. Yani teslimin yarısı sende.

## [ ] 1. Kurulum ve gönderim formunu tanıma (13:50)

1. README'deki "Kurulum" adımları, ardından `cp -n .env.example .env` (`-n`: var olan `.env`'nin üzerine yazmaz).
2. `python node/cli.py new-wallet` çalıştır. Anahtarı `.env`'ye `PRIVATE_KEY` olarak yaz, **yalnızca adresi** Sabri'ye ver.
3. blitz.devnads.com'daki gönderim formuna bak:
   - Hangi alanlar var? (repo, kontrat adresi, video linki, açıklama, görsel…)
   - Karakter sınırları ne?
   - Video nereye yüklenecek?

   Bunları `docs/pitch.md`'nin başına not et.
4. Vercel hesabı aç ya da Sabri'nin hesabında yetki al. Hesap açma ve giriş adımlarını Claude Code yapamaz; bunları sen yap.

## [ ] 2. G-10 Pitch metni ve video senaryosu (14:30)

Kaynaklar: `README.md` (özellikle "Bilinen sınırlar"), `docs/plan.html`, sonra Sabri'nin `docs/zincir.md`'si.

### `docs/pitch.md`

- **Vaat:** tek cümle.
- **Problem:** güvenmediğin makinelerde model eğitmek. Worker hile yapabilir (gürültü), tembellik edebilir (hiç eğitmez), iş veren ödemeden kaçabilir.
- **Nasıl çalışır:** 3 madde.
- **Neden zincir:** emanet ve teminat, otomatik slash, değiştirilemez model soy ağacı (her turun model hash'i), iş veren kaçarsa zaman aşımı koruması. Zincir olmasa bu güveni kim sağlardı?
- **Neden Monad:** her güncelleme bir tx; hızlı blok ve kesinlik sayesinde tur dakikalar içinde kapanır; canlı ilerleme bile zincire yazılabilir; ücret düşük. Sayıları Sabri'den al.
- **Dürüst sınırlar ve yol haritası:**
  - doğrulayıcı bugün iş verenin kendisi,
  - doğrulama seti gizli değil,
  - blob deposu tek sunucu.
- **Gönderim formu metinleri:** başlık, kısa açıklama (≤ 280 karakter, form sınırına göre), uzun açıklama.
- **Topluluk oyu metni:** kısa tanıtım metni ve kullanılacak ekran görüntüsü (G-10).

### `docs/video.md`

90 saniyelik senaryo: sahne sahne, saniye aralıklarıyla, ekranda ne göründüğü ve altyazı/seslendirme metni. Öneri:

| Saniye | Sahne |
|---|---|
| 0–10 | Problem |
| 10–25 | Üç dizüstü ve dashboard; iş zincirde açılıyor (explorer'da `createJob`) |
| 25–50 | Tur kapanıyor: dürüst güncellemeler KABUL, hileci RET ve teminatı yanıyor (pembe satır, explorer'da `finalizeRound` tx'i) |
| 50–70 | Loss eğrisi iniyor, modelin yazdığı metin turdan tura düzeliyor |
| 70–85 | Neden Monad: tx sayısı, onay süresi |
| 85–90 | Kapanış cümlesi, repo ve kontrat adresi |

Videoda yalnızca gerçekten çalışan şeyler söylenir; manşet iddia ekranda görünmeli.

Commit: `G-10 ş: pitch ve video senaryosu`. Senaryoyu gruba at; final koşu buna göre oynanacak.

## [ ] 3. G-15 Dashboard'u herkese açık yap: Vercel (15:00)

Şu an `web/app.js` yapılandırmayı A'daki blob deposunun `/config` ve `/abi` uçlarından alıyor. Vercel'de bu uçlar yok. Yapılacaklar:

- **Statik yedek:** `/config` gelmezse `app.js` yapılandırmayı repodaki `shared/deployment.json` ve `shared/abi.json`'dan okusun. Varsayılanlar:
  - RPC `https://testnet-rpc.monad.xyz`
  - chainId 10143
  - explorer `https://testnet.monadvision.com`
- **Son işi göster:** `?job=` yoksa son iş gösterilsin (`jobCount()`). `?job=` ve `?contract=` çalışmaya devam etsin.
- **Vercel ayarı:** kök dizin repo kökü, build yok (statik). Kökteki `vercel.json` `/`'ü `/web/`'e yönlendirsin; `shared/` de sunulsun. Böylece Sabri yeni adres push'ladığında site kendiliğinden güncellenir. Alternatif GitHub Pages; repo ayarı Sabri'de.
- **CORS:** tarayıcıdan public RPC'ye istek gidiyor mu, kontrol et. CORS sorunu varsa `https://rpc-testnet.monadinfra.com`'u dene.
- **Mevcut sürüm bozulmasın:** blob deposu üzerinden açılan sürüm (`http://<A>:8000`) aynen çalışmaya devam etmeli.

Test için testnet'te bir iş gerekir; ilk iş Bertan'ın duman testinde açılır (~14:30–14:50). O zamana kadar boş durum ("henüz iş yok") ile çalış.

**Kabul:** Vercel URL'si telefondan açılıyor ve testnet'teki işi canlı gösteriyor. Commit `G-15 ş: …`, URL'yi gruba at.

## [ ] 4. G-09 Arayüz cilası (15:30'a kadar)

- **Mobil:** 375 px genişlikte tablo yatay kaysa da okunsun; KPI'lar iki sütun olsun.
- **Boş, hata ve yükleniyor durumları:** iş yoksa, RPC hata verirse ("yeniden deniyor" yazsın) ve kontrat adresi yoksa ne görüneceği.
- **RPC isteğini azalt:** sekme gizliyken poll dursun (`document.visibilityState`), aralık 2 sn olsun. Herkes aynı IP'den çıkıyor; ORTAK.md'deki RPC sınırına bak.
- **Worker adları:** adresler yerine ad gösterilsin. `web/names.json` ya da `?names=0xabc:Sabri,0xdef:Şule,0x123:Hileci` biçiminde. Video için çok fark eder.
- **Ödülsüz gönderim:** Bertan doğrulayıcıya "ödülsüz" kararını eklerse (BERTAN.md görev 3), bir tur kapandığında o turda durumu hâlâ `Submitted` kalan gönderim ödülsüz demektir: ne kabul ne ret, teminatı yanmadı. Kapanan turun `getSubmissions(job, tur)`'unu bir kez oku; olay akışına "ödülsüz" yaz, gri göster.
- **Açıklama:** başlığın altına neyi izlediğimizi anlatan tek bir cümle.

**Kabul:** 1280 px ve 375 px ekran görüntülerinde taşma yok.

## [ ] 5. C makinesi (15:00 koşusu)

`.env` dosyasına:

```
RPC_URL=https://rpc.ankr.com/monad_testnet    # Bertan'ın dağılımına göre
BLOB_URL=http://<A'nın IP'si>:8000
```

Sonra `python node/worker.py --job <N>`. İş bitince ödül ve teminat kendiliğinden çekilir.

## [ ] 6. G-14 Video (15:45) ve gönderim (en geç 16:20)

1. Final koşuyu ekran kaydına al: OBS ya da işletim sisteminin kaydedicisi, 1080p. Ekranda dashboard ve worker terminali olsun. Hilecinin slash anı ve explorer'daki tx mutlaka kayıtta görünmeli.
2. Kaydı 90 saniyeye kes. Formun istediği yere yükle (ör. YouTube'da liste dışı).
3. README'nin en üstüne ekle: video linki, canlı dashboard linki, kontrat adresi (Sabri'nin "Deploy edilenler" bölümüne link). Commit: `G-14 ş: demo videosu ve linkler`.
4. blitz.devnads.com'da gönder. **16:20'yi geçme**; kapanış 16:30.
5. Topluluk oylaması için kısa metni ve ekran görüntüsünü `docs/pitch.md`'den kullan.

## Yapma

- Çalışmayan bir özelliği pitch'te ya da videoda vaat etme. Kapı şartı "dürüst pitch".
- `node/` ve `contracts/` altındaki dosyalara dokunma. Gerekirse Bertan'a ya da Sabri'ye söyle.
