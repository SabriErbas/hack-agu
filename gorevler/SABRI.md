# Sabri: zincir, deploy, cüzdanlar, depo bakımı

Önce [`ORTAK.md`](ORTAK.md)'yi oku.

- **İşaretin:** `s`
- **Demodaki makinen:** B (W1 ve hileci)
- **Dokunduğun yerler:** `contracts/`, `shared/`, `.github/`, `docs/zincir.md`, README'deki "Deploy edilenler" bölümü, plan deposu
- **Kritik yol sende:** kontrat 14:15'te testnet'te olmazsa kimse testnet'te deneme yapamaz.
- Makinende Foundry 1.11.0 kurulu (`~/.foundry/bin`). Yeni terminalde bulunmazsa PATH'e ekle.

Pulse iskeleti main'den kaldırıldı (git geçmişinde duruyor):

- `Makefile` ve `scripts/` artık yok; `make check` / `make deploy` çalışmaz. Yerlerine `python node/cli.py ...` komutları geldi.
- `foundry.toml` artık solc 0.8.28 + cancun kullanıyor.
- OpenZeppelin submodule'ü çıkarıldı; İmece onu kullanmıyor.

Plan deposundaki `gunluk/2026-12-19/SABRI-YAPILACAKLAR.md`'nin yerini bu dosya aldı.

## [ ] 1. Kurulum ve testler (13:50)

```bash
git pull --rebase && git submodule update --init
cd contracts && forge build && forge test -vv && cd ..
python3 -m venv .venv && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp -n .env.example .env.yeni    # mevcut .env'nin ÜZERİNE YAZMA: içinde cüzdan anahtarın var
```

Mevcut `~/Masaüstü/hack-agu/.env` dosyanı koru. `.env.yeni`'deki eksik satırları (`EXPLORER`, `BLOB_URL`, `LOCAL_STEPS`, `TORCH_THREADS`…) ona elle ekle, sonra `.env.yeni`'yi sil.

**Kabul:** 8 test geçiyor ve `python node/cli.py --help` çalışıyor.

## [ ] 2. G-03 Cüzdanlar ve MON (14:00)

1. Cüzdanlar:
   - **`PRIVATE_KEY` (deploy ve W1):** zaten var olan cüzdanın kalır (`0x89fe…8ECD`, anahtarı `.env`'de).
   - **`CHEATER_KEY` (hileci):** `python node/cli.py new-wallet` ile yeni bir cüzdan aç.

   Anahtarlar yalnızca `.env`'ye yazılır.
2. Bertan'dan (iş veren, makine A) ve Şule'den (W2, makine C) yalnızca adreslerini al.
3. MON al: etkinliğin blitz.devnads.com'daki token'ları ya da https://faucet.monad.xyz. Bakiyeyi `python node/cli.py balance` ile kontrol et.
4. Dağıt: `python node/cli.py fund <adres> <miktar>`.

Bütçe hesabı:

- Varsayılan `create-job` iş verenden 0,6 MON kilitler (8 tur × 0,05 ödül + 0,2 teminat). Her worker 0,1 teminat yatırır. Hilecinin teminatı her işte yanar.
- Üç iş açılacak (duman testi, prova, final). Bertan duman testinde ayrıca kendi test cüzdanlarını fonlayacak.
- Kabaca dağıtım: Bertan ~2,5 MON, Şule ~0,3, sende W1 ~0,3 ve hileci ~0,4.
- Monad ücreti kullanılan gaza değil **gas limit**'e göre keser. İlk birkaç tx'in ücretine explorer'dan bak.
- MON azsa herkese daha küçük iş açmasını söyle: `create-job --budget 0.01 --stake 0.02 --bond 0.05`.

**Kabul:** dört cüzdanın bakiyesi explorer'da görünüyor.

## [ ] 3. G-05 Deploy ve doğrulama (14:15)

```bash
source .env
cd contracts
forge create src/Imece.sol:Imece --rpc-url monad --private-key $PRIVATE_KEY --broadcast
forge verify-contract <ADRES> src/Imece.sol:Imece --chain 10143 \
  --verifier sourcify --verifier-url https://sourcify-api-monad.blockvision.org/
cast call <ADRES> "jobCount()(uint256)" --rpc-url monad    # 0 dönmeli
```

Sonra:

1. `shared/deployment.json` dosyasına `{"chainId": 10143, "contract": "<ADRES>"}` yaz. `jobId` koyma; işleri Bertan açar. Düğümler ve dashboard adresi bu dosyadan okur.
2. README'ye "Deploy edilenler" bölümü ekle: adres, https://testnet.monadvision.com/address/<ADRES> linki, deploy tx'i ve doğrulama durumu.
3. Commit: `G-05 s: Imece Monad testnet'te (<kısa adres>)`, push. Adresi gruba yaz.

`forge create` sorun çıkarırsa yedek yol: `python node/cli.py deploy`. Bu komut `shared/Imece.bin`'i yükler ve `deployment.json`'u kendisi yazar. Bu durumda doğrulama "partial match" çıkabilir; bu da yeterli.

**Kabul:** explorer'da kontrat kodu doğrulanmış görünüyor ve Bertan `git pull` ile adresi alabiliyor.

## [ ] 4. Plan deposunu güncelle (14:30)

`../hack-agu_plan/PLAN.md` dosyasında:

- K-01 = İmece (README'nin ilk paragrafından tek cümle).
- İşaret tablosuna `b` Bertan ve `ş` Şule.
- G-01, G-02, G-03, G-04, G-05, G-08, G-11 durumları. G-08'deki testler CI'da geçti; G-11'deki cevaplar etkinlik PDF'inde var.
- G-06'nın yeni tanımı: "testnet'te düğümlerden ilk tur kapandı".
- G-07 alt görevleri ve bu klasördeki dosyalara link.

Plan deposunu ayrı commit'le ve pushla.

## [ ] 5. B makinesini hazırla (14:45)

`.env` dosyasına şunları yaz:

```
RPC_URL=https://rpc-testnet.monadinfra.com    # Bertan'ın RPC dağılımına göre
BLOB_URL=http://<A'nın IP'si>:8000
TORCH_THREADS=2                              # aynı makinede iki worker var
```

Bertan'ın açtığı bir işe iki terminalden katıl:

```bash
python node/worker.py --job <N>
python node/worker.py --key-env CHEATER_KEY --cheat --job <N>
```

**Kabul:** W1 kabul alıyor, hileci 1. turda slash'leniyor. Log'daki tur başına eğitim süresini Bertan'a bildir.

## [ ] 6. Zincir metrikleri: `docs/zincir.md` (15:15, Şule'nin pitch'i için)

Duman testi ve 15:00 koşusundan (explorer, `cast receipt <tx> --rpc-url monad` ve düğüm log'larındaki "✓ … X sn" satırları) şunları çıkar:

- iş başına tx sayısı,
- `createJob`, `joinJob`, `submitUpdate`, `finalizeRound` için gas limit, kullanılan gas ve MON ücreti,
- ortalama onay süresi.

Bunun altına, gerçek sayılarla "Neden zincir, neden Monad" paragrafı yaz: her güncelleme bir tx; turlar dakikalar içinde kapanıyor; slash ve emanet kontratta. Örnek tx linkleri ekle.

**Kabul:** Şule bu dosyadan pitch'e ve videoya sayı alabiliyor.

## [ ] 7. G-12 Temiz klon doğrulaması (15:15–15:30)

1. Başka bir klasöre `git clone --recurse-submodules ...` ile klonla ve README'yi baştan izle: venv, `.env.example`.
2. `cd contracts && forge test`, ardından `pip install "web3[tester]>=7,<8" && python node/e2e_local.py`.
3. Çalışmayan adımı README'de düzelt ya da sahibine bildir.

## [ ] 8. Demo koşuları (15:00 ve 15:45)

- Makine B senin. Final koşuda hilecinin terminali ekranda görünsün (video için).
- Koşudan sonra worker'lar ödülü kendiliğinden çeker. Çekmezlerse `python node/cli.py withdraw` ve `python node/cli.py --key-env CHEATER_KEY withdraw` komutlarını çalıştır.

## Yapma

- 14:30'dan sonra kontratı ekip onayı olmadan değiştirme. Değişirse redeploy gerekir, herkesin adresi ve işi sıfırlanır.
- Özel anahtarları gruba ya da sohbete yapıştırma.
