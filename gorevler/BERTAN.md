# Bertan: düğümler, ağ, testnet koşusu

Önce [`ORTAK.md`](ORTAK.md)'yi oku.

- **İşaretin:** `b`
- **Demodaki makinen:** A. İş veren cüzdanı, `blobstore.py` (blob deposu + dashboard) ve `validator.py` burada çalışır.
- **Dokunduğun yerler:** `node/`, `data/`, `scripts/`, `requirements.txt`, `.env.example`

Execution (%24) en çok bu işe bağlı. Canlı demoda üç makinede testnet'te turlar kapanmalı, hileci yanmalı ve dürüst worker **asla** yanmamalı.

Sabri'nin deploy'u gelince (`git pull` sonrası `shared/deployment.json`'da adres görünür) 2. ve 3. görevleri bırak, önce 4. görevi yap. Testnet'te çıkacak sorunlar daha önemli.

## [ ] 1. A makinesi ve ağ (13:50)

1. README'deki "Kurulum" adımları, ardından `cp -n .env.example .env` (`-n`: var olan `.env`'nin üzerine yazmaz).
2. `python node/cli.py new-wallet` çalıştır. Anahtarı `.env`'ye `PRIVATE_KEY` olarak yaz (iş veren). Adresi Sabri'ye ver.
3. `python node/prepare_data.py shakespeare` çalıştır. Bu komut `val.txt`'yi de üretir; `val.txt` gitignore'da, yalnızca sende kalır. `sha256sum data/train.txt` sonucu `c70e13e67ecd015c…6332a3b7` olmalı (zincire yazılacak hash). Değişirse `git checkout data/train.txt`.
4. `python node/blobstore.py` çalıştır. B ve C'den `curl http://<A'nın IP'si>:8000/config` ile erişimi dene. Erişilmiyorsa:
   - güvenlik duvarı: `sudo ufw allow 8000/tcp` ya da firewalld eşdeğeri (sudo'yu kendin çalıştır),
   - mekân Wi-Fi'ında istemci yalıtımı varsa telefon hotspot'u.

**Kabul:** B ve C'den `/config` JSON dönüyor. A'nın IP'sini gruba yaz.

## [ ] 2. G-07a RPC istek bütçesi ve dayanıklılık (14:30)

**Sorun:** aynı ağdaki herkes tek IP'den çıkar; public RPC saniyede ~20 istek kabul eder. Şu anki kabaca yük:

| Süreç | Poll aralığı | Her turda okunanlar | Yaklaşık yük |
|---|---|---|---|
| Worker (`worker.py`, `tick`) | 1,5 sn | `getJob` + `getWorkers`, aşamaya göre `getRounds` / `latest block` / `getSubmissions` | ~2–3 istek/sn |
| Doğrulayıcı | 1 sn | | ~3 istek/sn |
| Dashboard | 1,5 sn | 6 çağrı | ~4 istek/sn |

Üç worker, doğrulayıcı ve bir dashboard ≈ 15 istek/sn; tx gönderimleri ve receipt beklemeleri de buna eklenir. Sınıra çok yakın.

Yapılacaklar:

- **Ölç:** her süreç 30 sn'de bir kaç istek/sn yaptığını log'lasın. `node/chain.py`'deki provider'a bir sayaç ekle (web3 v7 middleware ya da `make_request` sarmalayıcı).
- **Azalt:**
  - Değişmeyen veriyi her tick'te okuma. Ör. iş `Running` ve tur değişmemişse worker `getWorkers`'ı atlasın.
  - Bekleme durumlarında poll'u büyüt: `POLL_SECONDS` env; varsayılan worker 2 sn, doğrulayıcı 1,5 sn.
- **Hatalara dayan:** 429, 5xx ve zaman aşımında üstel geri çekilme (web3 v7 `HTTPProvider(exception_retry_configuration=...)` ya da sarmalayıcı).
- **Yedek RPC:** `RPC_URL` virgülle birden çok uç alabilsin; hata veren uçtan sıradakine geçilsin. Uçları doğrula (`eth_chainId` = 10143):
  - `https://testnet-rpc.monad.xyz`
  - `https://rpc-testnet.monadinfra.com`
  - `https://rpc.ankr.com/monad_testnet`

  Çalışmayan varsa ORTAK.md'deki makine-RPC dağılımını güncelle ve gruba yaz. Bu dağılım istisna olarak ORTAK.md'de; o bölümü sen düzenleyebilirsin.
- **`Chain.send`:** tx gönderildikten sonra RPC hata verip aynı nonce ile yeniden gönderilirse "nonce too low" ya da "already known" gelebilir. Bunu hata saymadan receipt'i bekle. Monad'da bekleyen tx `getTransactionByHash` ile görünmez; receipt beklemek doğru yol.
- **RPC hatası kimseyi cezalandırmasın:** doğrulayıcı ağ hatasında finalize'ı yeniden dener, gönderimi reddetmez (şu an böyle; koru). Worker RPC hatası yüzünden gönderimi kaçırmasın.

**Kabul:**

- `python node/e2e_local.py` geçiyor.
- Log'larda istek/sn görünüyor.
- 3 worker + doğrulayıcı + 1 dashboard toplamı ≤ 12 istek/sn.

## [ ] 3. G-07b Doğrulayıcı politikası: dürüst worker yanmasın (14:45)

Yerel provada 41 bin karakterlik Türkçe veride dürüst worker'lar 3. turda veriyi ezberledi. Val loss toleransı (o zaman 0,15) aştı ve slash'lendiler. Tolerans 0,3'e çıkarıldı, veri 1 MB'a büyütüldü; risk azaldı ama sıfır değil. Kontrat zaten iki listeye de girmeyen gönderime izin veriyor: ödül yok, ceza yok.

`ml.judge` ve `validator.py` şu üç kararı versin:

- **Ret ve slash:**
  - blob yok, bozuk ya da hash tutmuyor,
  - model geçersiz (şekil uyuşmuyor ya da NaN),
  - tembel (max delta < 1e-6),
  - `val > base + SLASH_MARGIN` (env, varsayılan 1,0).
- **Kabul:** `val ≤ base + ACCEPT_TOLERANCE` (0,3).
- **Arada:** iki listeye de koyma; log'a `ÖDÜLSÜZ` yaz.

Ayrıca:

- `simulate.py` ve `e2e_local.py` beklentilerini güncelle. Hileci (val ≈ 7) hâlâ slash'lenmeli. `simulate.py` henüz hiç çalıştırılmadı: önce bir kez olduğu gibi çalıştır, bozuksa düzelt.
- `.env.example`'a `SLASH_MARGIN=1.0` ekle. README'nin doğrulama açıklamasına bir cümle ekle (README'de küçük bir ekleme; Şule'ye haber ver).
- Şule'ye dashboard'da "ödülsüz" gösterimini haber ver (SULE.md görev 4).

**Kabul:** `python node/simulate.py --rounds 4` ve `python node/e2e_local.py` geçiyor.

## [ ] 4. G-06 Testnet duman testi, tek makine (14:50)

1. `git pull` ile Sabri'nin `shared/deployment.json`'unu al.
2. Kendi iş veren cüzdanından üç test cüzdanına MON gönder (`python node/cli.py fund <adres> 0.15`). Anahtarlarını `.env`'ye `W1_KEY`, `W2_KEY`, `CH_KEY` olarak yaz.
3. `scripts/tek_makine.sh` yaz: blob deposu, doğrulayıcı, 2 worker ve hileci hepsi A'da, ayrı log dosyalarına yazar. Ctrl-C hepsini kapatır. Anahtarları `.env`'den adla okur; dosyada anahtar olmaz. Bu betik B planı olarak da kalır (ORTAK.md).
4. `python node/cli.py create-job --rounds 3 --duration 60` (MON azsa Sabri'nin söylediği küçük miktarlarla). Ardından betiği çalıştır ve dashboard'u `http://localhost:8000`'de izle.
5. Ölç: tx onay süresi, tur başına eğitim süresi, iş başına harcanan MON. Tur süresini ve `LOCAL_STEPS`'i en yavaş dizüstüne göre ayarla: eğitim, tur süresinin en fazla %40'ı olsun.

**Kabul:** 3 tur testnet'te kapandı, hileci slash'lendi, ödüller çekildi. Ölçümleri gruba ve Sabri'ye yaz; tx linkleri Sabri'nin `docs/zincir.md`'sine gider.

## [ ] 5. 15:00 üç makineli koşu (koşuyu sen yönetirsin)

1. `python node/cli.py create-job --rounds 6 --duration <ölçtüğün süre>`. `JOB_ID`'yi gruba yaz.
2. `python node/validator.py --job <N> --min-workers 3` (W1, W2 ve hileci).
3. Çıkan sorunları sahiplerine dağıt. 15:30'da özellik dondurma.

## [ ] 6. (P2) İş veren kaçarsa senaryosu testnet'te

1. Ayrı bir iş aç ve doğrulayıcıyı `--abandon-at 2` ile çalıştır.
2. Tur süresi + 60 sn sonra `python node/cli.py claim-timeout --job <N>`.
3. Kalan ödülün ve iş veren teminatının worker'lara geçtiğini doğrula.

Explorer linkini Şule'ye ver (pitch'te ek kanıt).

## [ ] 7. 15:45 final koşu

1. Şule'nin `docs/video.md` senaryosuna göre oynanır.
2. Koşu bitince `python node/cli.py reveal-valset --job <N>` çalıştır: doğrulama seti taahhüdünü açar, denetim izi bırakır.
3. `python node/cli.py status --job <N>` çıktısını sakla.

## Yapma

- `data/train.txt`'yi değiştirme: hash'i zincirde.
- `data/val.txt`'yi ve `data/val.salt`'ı commit'leme.
- Kontrata dokunma. Orası Sabri'nin alanı ve 14:30'da dondu.
