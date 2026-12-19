# İmece: güvenmediğin bilgisayarlarla teminatlı model eğitimi

- **Video (90 sn):** [VİDEO LİNKİ]
- **Canlı dashboard:** https://dgpu-hack-1b82.vercel.app (final koşu: [`?job=4`](https://dgpu-hack-1b82.vercel.app/?job=4&names=0x89fe:Sabri,0x6bdb:%C5%9Eule,0x22D8:Hileci))
- **Kontrat (Monad testnet):** [`0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`](https://testnet.monadvision.com/address/0xAf04982694a877107E07FF7b3FE89A1FD5bE7115) · ayrıntı: [Deploy edilenler](#deploy-edilenler)

![Final koşu (iş #4): 8 tur, hileci 1. turda slash, val loss 2,34 → 1,75](docs/img/dashboard.png)

İş veren ödülü ve kendi teminatını Monad üzerindeki kontrata kilitler. Tanıdıkların bilgisayarları
(worker) teminat yatırıp küçük bir dil modelini turlar halinde eğitir. Her turun başlangıç modelinin
hash'i, gönderilen güncellemelerin hash'i ve loss'u, kabul/ret kararları ve modelin ürettiği örnek
metin zincire yazılır. Hileli güncelleme gönderenin teminatı yakılır; iş veren turu kapatmadan
kaçarsa kalan ödül ve teminatı worker'lara geçer.

Monad Blitz Kayseri'de, 19 Aralık 2026'da yazıldı (Claude Code yardımıyla). Plan: `docs/plan.html`;
takip ve kararlar: [`hack-agu_plan`](https://github.com/SabriErbas/hack-agu_plan). Ekip görev dağılımı:
plan deposunda [`gorevler/`](https://github.com/SabriErbas/hack-agu_plan/tree/main/gorevler). GPU bilgisini veren
`agent/gpu-info.mjs` önceki iskeletten kaldı (sağlayıcı tarafı için temel).

## Ne çalışıyor

| Parça | Durum |
|---|---|
| `contracts/src/Imece.sol` | Emanet, iki taraflı teminat, tur durumu, slash, zaman aşımı, pull-payment, canlı ilerleme, doğrulama seti taahhüdü |
| `contracts/test/Imece.t.sol` | 8 Foundry testi; derleniyor, `forge test` ile çalıştırın |
| `node/` | Doğrulayıcı (doğrulama + FedAvg), worker (dürüst / `--cheat` / `--lazy`), blob deposu, CLI |
| `web/` | Dashboard: her şeyi kontratın view fonksiyonlarından okur |
| Yerel prova | Hardhat düğümünde 6 tur: val loss 4,33 → 1,80; hileci 1. turda slash; ödüller çekildi |
| Monad testnet | Üç dizüstüyle 6 turluk prova (iş #3): val loss 4,33 → 1,81; hileci 1. turda slash; `claimTimeout` doğrulandı (iş #2) |

Canlı dashboard: https://dgpu-hack-1b82.vercel.app · Zincir metrikleri ve tx listesi: [`docs/zincir.md`](docs/zincir.md).

## Mimari

```
 dizüstü A (iş veren)                 Monad testnet                 dizüstü B, C (worker'lar)
 validator.py  ── iş aç, tur kapat ──▶  Imece.sol  ◀── teminat, hash + loss ──  worker.py
 blobstore.py  ◀──── gönderimleri okur ─┘  emanet · teminat · hash zinciri   ──▶ ödül / slash
      ▲                                                                              │
      └──────────── ağırlık dosyaları (sha256 ile adreslenir, zincir dışında) ◀───────┘
```

Bir tur: worker global modeli indirir ve sha256'sını zincirdekiyle karşılaştırır, kendi veri
parçasında K adım eğitir, güncellemeyi yükleyip `submitUpdate` çağırır. Doğrulayıcı her güncellemeyi
yalnızca kendisinde duran `data/val.txt` üzerinde ölçer. Loss patlarsa (gürültü) ya da ağırlık
değişmemişse (tembellik) ret ve slash; kabul edilenlerin ortalaması yeni global model olur.
Tolerans (`ACCEPT_TOLERANCE`) ile slash sınırı (`SLASH_MARGIN`) arasında kalan güncellemeler
ödülsüz bırakılır, böylece dürüst worker'ın teminatı yanmaz. Tur bütçesi kabul edilenlere bölünür,
kimse kabul edilmezse yakılır.

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp -n .env.example .env    # -n: var olan .env'nin (ve içindeki anahtarın) üzerine yazmaz
```

Kontrat için Foundry (forge ≥ 1.8.0). forge-std bir git submodule'üdür:

```bash
curl -L https://foundry.paradigm.xyz | bash && foundryup
git submodule update --init      # ya da: git clone --recurse-submodules ...
cd contracts && forge test -vv
```

## Monad testnet'te demo

1. **Cüzdanlar.** `python node/cli.py new-wallet` ile 4 test cüzdanı: iş veren, W1, W2, hileci.
   İş verene blitz.devnads.com ya da faucet.monad.xyz'den MON alın, dağıtın:
   `python node/cli.py fund 0xADRES 0.3`. Her makinenin `.env`'sine kendi `PRIVATE_KEY`'ini yazın.
2. **Kontrat.**
   `cd contracts && forge create src/Imece.sol:Imece --rpc-url monad --private-key $PRIVATE_KEY --broadcast`
   Çıkan adresi herkesin `.env`'sine `CONTRACT=` olarak yazın. Doğrulama:
   `forge verify-contract <ADRES> src/Imece.sol:Imece --chain 10143 --verifier sourcify --verifier-url https://sourcify-api-monad.blockvision.org/`
   (Foundry yoksa: `python node/cli.py deploy`.)
3. **Veri.** `python node/prepare_data.py shakespeare` (1,1 MB, garanti) ya da
   `python node/prepare_data.py wiki Kayseri "Erciyes Dağı" ...`. `train.txt` repoya girer ve herkeste
   aynı olmalı (hash'i zincirde); `val.txt` yalnızca dizüstü A'da kalır.
4. **İş.** Dizüstü A: `python node/cli.py create-job --rounds 8 --duration 90` → `JOB_ID`'yi herkese verin.
5. **Dizüstü A:** `python node/blobstore.py` (dashboard: `http://<A-ip>:8000`) ve
   `python node/validator.py --min-workers 3`
6. **Dizüstü B:** `python node/worker.py`
   **Dizüstü C:** `python node/worker.py` ve `python node/worker.py --key-env CHEATER_KEY --cheat`
7. Terminal özeti: `python node/cli.py status`

İş veren kaçarsa senaryosu: doğrulayıcıyı `--abandon-at 3` ile başlatın; tur süresi + 60 sn sonra
herhangi biri `python node/cli.py claim-timeout` çağırır, kalan ödül ve iş veren teminatı worker'lara bölünür.

Canlı ilerleme (Monad'ın hızını gösteren ekstra): worker'ı `--progress-every 50` ile başlatın; her 50
adımda zincire `reportProgress` yazar, dashboard'daki "Canlı loss" sütunu dolar.

## Deploy edilenler

| | |
|---|---|
| Kontrat | `Imece` |
| Ağ | Monad testnet (zincir kimliği 10143) |
| Adres | [`0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`](https://testnet.monadvision.com/address/0xAf04982694a877107E07FF7b3FE89A1FD5bE7115) |
| Deploy tx | [`0x34507ff1b3b283dc…`](https://testnet.monadvision.com/tx/0x34507ff1b3b283dc925bcc3ea25ef37016e9c3daee46416f5d9ec9f8e953e040) (blok 89487796, gas 2.691.571) |
| Deploy eden | `0x89fe…8ECD` (Sabri) |
| Doğrulama | Sourcify, **exact match** (oluşturma ve çalışma kodu) |
| Kaynak | `contracts/src/Imece.sol`, commit `547db2f` (8/8 test geçiyor) |

`shared/deployment.json` bu adresi tutar; düğümler ve dashboard oradan okur. Vercel'deki dashboard `web/config.json`'dan okur. **Kontrat değişirse yeniden deploy gerekir; bu bölüm, `deployment.json` ve `config.json` birlikte güncellenir.**

## MON harcamadan test

```bash
pip install "web3[tester]>=7,<8"
python node/e2e_local.py          # bellek içi EVM'de 3 tur + iş verenin kaçtığı ikinci iş
python node/simulate.py --rounds 4 # zincirsiz: 2 dürüst, 1 hileci, 1 tembel worker
```

## Kontrat arayüzü değişirse

`cd contracts && forge build && cd .. && python node/cli.py export-abi`. Bu komut `shared/abi.json`'u
(Python ve dashboard bunu okur) ve `shared/Imece.bin`'i günceller.

## Bilinen sınırlar

- Doğrulayıcı iş verenin kendisi. Reddederek para kazanamaz: tur bütçesi sabit, kesilen teminat yakılıyor.
  Ama sahte bir worker'la anlaşabilir. Yol haritası: doğrulama setinin sonda açıklanması
  (`revealValSet` hazır) ve çok doğrulayıcılı komite.
- Prototipte doğrulama seti gerçekten gizli değil: herkese açık bir metnin son %10'u.
- Küçük veride (≈ 300 bin karakterin altı) model veriyi ezberler ve dürüst güncellemeler de
  reddedilebilir. Provada 41 bin karakterlik Türkçe metinle bu yaşandı. Daha büyük veri kullanın ya da
  `ACCEPT_TOLERANCE`'ı artırıp `LOCAL_STEPS`'i düşürün.
- Kopyaya karşı yalnızca birebir aynı hash engelleniyor; commit-reveal yok.
- Blob deposu tek sunucu (IPFS yol haritasında). İş başlamadan worker'ın teminatını geri alma yolu yok.

## Monad notları

- Ücret gas limit üzerinden kesilir. Gas limit tahminin %25 fazlası verilir; daha düşük tahminde
  Hardhat'te "out of gas" görüldü.
- Ödemeler `call{value:}` ile ve çekme (pull) deseniyle yapılır: Monad'da `transfer()`'ın 2300 gas'ı
  soğuk SLOAD'a yetmez.
- Dashboard `eth_getLogs` kullanmaz (public RPC'de log aralığı dar); toplu view fonksiyonlarını 1,5 sn'de bir okur.
- Public RPC saniyede ~20 istek kabul eder. Makineler farklı RPC kullanabilir:
  `https://rpc-testnet.monadinfra.com`, `https://rpc.ankr.com/monad_testnet`.

Veri kaynağı: `data/SOURCE.txt`.
