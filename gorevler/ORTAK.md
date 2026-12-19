# Ortak çalışma düzeni (19 Aralık 2026, 13:30–16:30)

Kalan iş üç kişiye bölündü. Her kişi kendi dosyasını Claude Code'a verir:
[`SABRI.md`](SABRI.md), [`SULE.md`](SULE.md), [`BERTAN.md`](BERTAN.md). Bu dosyadaki kurallar ve saatler üçü için de geçerli.

Bu klasör iki depoda da aynıdır: `hack-agu/gorevler/` ve `hack-agu_plan/gorevler/`. Claude Code kod deposunda (`hack-agu`) çalıştırılır.

## Claude Code'a nasıl verilir

```bash
git clone --recurse-submodules git@github.com:SabriErbas/hack-agu.git   # klon varsa: git pull --rebase
cd hack-agu
claude
```

İlk mesaj (`<AD>` yerine SABRI, SULE ya da BERTAN):

> gorevler/ORTAK.md ve gorevler/<AD>.md dosyalarını oku. Görevleri sırayla yap. Her görev bitince
> dosyamdaki kutuyu işaretle, yalnızca o görevin dosyalarını commit'le ve pushla. Bir görev başka
> birinden bir şey bekliyorsa bana söyle ve sıradakine geç. Hesap açma, giriş yapma ve sudo
> gerektiren adımları bana bırak.

## Proje ve durum

İş veren ödülü ve teminatını Monad'daki kontrata kilitler. Tanıdıkların bilgisayarları teminat yatırıp küçük
bir dil modelini turlar halinde eğitir. Her güncellemenin hash'i, loss'u ve kabul/ret kararı zincire yazılır.
Hileci teminatını kaybeder; iş veren kaçarsa kalan ödül ve teminatı worker'lara geçer.
Ayrıntı: [`README.md`](https://github.com/SabriErbas/hack-agu/blob/main/README.md); mimari ve gerekçeler: [`docs/plan.html`](https://github.com/SabriErbas/hack-agu/blob/main/docs/plan.html).

13:20 itibarıyla:

- Kontrat ve 8 Foundry testi yazıldı; CI'da hepsi geçiyor.
- Düğümler (`node/`) ve dashboard (`web/`) hazır.
- Yerel zincirde 6 turluk çok süreçli prova geçti: val loss 4,33 → 1,80, hileci 1. turda slash'lendi.
- **Monad testnet'te henüz hiçbir şey yok.**

## Demo düzeni: üç dizüstü, aynı ağ

| Makine | Kim | Çalışan süreçler | `.env` anahtarları |
|---|---|---|---|
| A | Bertan | `blobstore.py` (blob deposu + dashboard), `validator.py` | `PRIVATE_KEY` = iş veren |
| B | Sabri | `worker.py` (W1) ve `worker.py --key-env CHEATER_KEY --cheat` | `PRIVATE_KEY` = deploy + W1, `CHEATER_KEY` = hileci |
| C | Şule | `worker.py` (W2), ekran kaydı | `PRIVATE_KEY` = W2 |

- Herkeste `BLOB_URL=http://<A'nın IP'si>:8000` olur. Mekân Wi-Fi'ı cihazları birbirinden yalıtıyorsa bir telefonun hotspot'u kullanılır.
- **RPC sınırı:** aynı ağdaki herkes internete tek IP'den çıkar; public RPC saniyede ~20 istek kabul eder. Bu yüzden makineler farklı RPC kullanır:
  - A: `https://testnet-rpc.monad.xyz`
  - B: `https://rpc-testnet.monadinfra.com`
  - C: `https://rpc.ankr.com/monad_testnet`

  Bertan bu uçları doğrular ve gerekirse dağılımı değiştirir.

## Zaman çizelgesi (TSİ)

| Saat | Kim | Ne |
|---|---|---|
| 13:50 | herkes | Repo, Python ortamı ve `.env` hazır, cüzdanını açmış. **Adresini** (anahtarı değil) Sabri'ye vermiş |
| 14:15 | Sabri | Kontrat testnet'te ve explorer'da doğrulanmış; adres `shared/deployment.json`'da ve push'lu; cüzdanlar fonlanmış |
| 14:30 | Sabri | **Kontrat dondurma.** Kontrat değişirse herkes yeniden kurar; ekip onayı olmadan değişmez |
| 14:50 | Bertan | Tek makinede testnet duman testi geçmiş; B ve C, A'daki blob deposuna erişiyor |
| 15:00 | herkes | İlk üç makineli testnet koşusu (yöneten: Bertan) |
| 15:30 | herkes | **Özellik dondurma.** Bundan sonra yalnızca hata düzeltme |
| 15:45 | herkes | Final koşu; Şule 90 saniyelik videoyu kaydeder |
| 16:10 | Şule | Video yüklü, gönderim formu dolu, README'de linkler var |
| 16:20 | Şule | blitz.devnads.com'da gönderim yapılmış (kapanış **16:30**; gönderim sırası = demo sırası) |

## Kim kime ne verir

- **Herkes → Sabri** (13:50): cüzdan adresleri.
- **Sabri → herkes** (14:15): kontrat adresi (push'lu `shared/deployment.json`) ve "fonlama tamam" haberi.
- **Bertan → herkes** (14:50): A'nın IP'si, hangi makinenin hangi RPC'yi kullanacağı ve her yeni işin `JOB_ID`'si.
- **Bertan → Şule:** doğrulayıcıya "ödülsüz" kararı eklendiyse (BERTAN.md görev 3), dashboard'un bunu göstermesi gerekir.
- **Sabri → Şule** (15:15): pitch için zincir metrikleri (`docs/zincir.md`).
- **Şule → herkes** (14:30): video senaryosu. Final koşu buna göre oynanır.

## Dosya sahipliği

Çakışmayı önlemek için herkes yalnızca kendi alanına dokunur.

| Kim | Dokunduğu yerler |
|---|---|
| Sabri | `contracts/`, `shared/`, `.github/`, `docs/zincir.md`, README'deki "Deploy edilenler" bölümü, plan deposu |
| Bertan | `node/`, `data/`, `scripts/`, `requirements.txt`, `.env.example` |
| Şule | `web/`, `vercel.json`, `docs/pitch.md`, `docs/video.md`, README'nin en üst paragrafı ve "Demo" bölümü |

Başkasının alanında değişiklik gerekiyorsa önce sahibine söyle. Acil bir düzeltmeyse küçük tut ve haber ver.
Her kişi yalnızca kendi görev dosyasındaki kutuları işaretler.

## Kurallar

- Yalnızca Monad testnet (zincir kimliği 10143). Mainnet yok.
- Özel anahtar hiçbir yere commit'lenmez ve sohbete/gruba yapıştırılmaz; yalnızca `.env`'de durur (`.gitignore`'da). Yalnızca bu iş için açılmış, içinde yalnızca test MON olan cüzdanlar kullanılır.
- Commit mesajı `G-xx <işaret>: ne yapıldı` biçiminde. İşaretler: `s` Sabri, `b` Bertan, `ş` Şule. Küçük ve sık commit atın; jüri commit geçmişine bakıyor.
- Push'tan önce `git pull --rebase`. Force push yok. CI (`forge test` ve `node/e2e_local.py`) yeşil kalmalı.
- `data/train.txt` değişmez. Hash'i zincirde; değişirse worker'lar işe katılamaz.
- Kontrat ABI'si değişirse: `cd contracts && forge build && cd .. && python node/cli.py export-abi`.

## Puanlama ve kapı şartları

| Ölçüt | Ağırlık |
|---|---|
| Execution | %24 |
| Zincir gerekliliği / Monad uyumu | %20 |
| Topluluk oyu | %20 |
| Problem ve vaat | %16 |
| Özgünlük | %12 |
| Sunum | %8 |

Eşitlikte önce Execution, sonra zincir uyumu bakılır.

Kapı şartları:

- Etkinlikte yazılmış olmalı (commit geçmişi).
- Testnet'te kodu olan bir kontrat adresi.
- Paylaşılmış repo.
- 90 saniyelik ekran kaydı video.
- Dürüst pitch: manşet iddia gerçekten çalışmalı.

## B planları

- **Makineler birbirini görmüyorsa:** her şey A'da, `BLOB_URL=file://./blobs`, ayrı anahtarlarla (Bertan'ın `scripts/tek_makine.sh`'ı). Yine testnet'te, yine gerçek.
- **RPC sınırına takılıyorsak:** poll aralıklarını büyütün (`--poll 3`), dashboard'u yalnızca tek sekmede açın.
- **Canlı demo çökerse:** video teslimde zaten var. Kayıttaki koşunun explorer linklerini gösterin.
