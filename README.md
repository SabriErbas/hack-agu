# hack-agu

Monad Blitz Kayseri v2 (19 Aralık 2026) hackathon projesinin **kod** deposu. Plan, karar ve takip ayrı depoda: [`hack-agu_plan`](https://github.com/SabriErbas/hack-agu_plan) (yerelde `~/Masaüstü/hack-agu_plan`).

> **Bu README, depoyu ilk kez gören bir Claude hesabı (ya da insan) için yazıldı.** Kodlamaya başlamadan önce plan deposundaki `README.md` ve `PLAN.md`'yi oku. Ne yapılacağı, kimin neyi aldığı ve kararlar orada; burada yalnızca nasıl kurulur, nasıl çalışır ve kod kuralları var. Çelişkide plan deposundaki `PLAN.md` geçerlidir.

## Proje

**Fikir:** henüz seçilmedi (plan deposunda K-01). Seçilince buraya tek cümleyle yazılır: *"Kullanıcı X yapar, Monad'da Y olur."*

**Durum:** genel iskelet ve altyapı hazır (G-04): örnek kontrat `Pulse`, canlı olay akışlı arayüz, deploy/ABI otomasyonu, CI. Fikir yönü: kullanılmayan GPU'ların Monad'da yönetilmesi (planlama başka bir üyede). Henüz testnet'e deploy edilmedi (G-05, cüzdanda MON yok). Ayrıntı: plan deposunda `gunluk/2026-12-19/ALTYAPI-RAPORU.md`.

## Ağ: Monad testnet

| | |
|---|---|
| Zincir kimliği | `10143` |
| Para birimi | `MON` |
| RPC | `https://testnet-rpc.monad.xyz` (yedek: `https://rpc-testnet.monadinfra.com`; sınır 20 istek/sn) |
| Explorer | https://testnet.monadvision.com, https://testnet.monadscan.com |
| Faucet | https://faucet.monad.xyz |

Ayrıntı ve kaynaklar: plan deposunda `arastirma/monad-blitz-kayseri.md`. viem'de: `import { monadTestnet } from 'viem/chains'` (viem ≥ 2.40.0).

## Kurallar (değiştirme)

1. **Yalnızca testnet.** Mainnet'e deploy yok, mainnet anahtarı yok.
2. **Özel anahtar commit'lenmez.** Anahtarlar `.env`'de durur (`.gitignore`'da). Repo'ya yalnızca `.env.example` girer, değerleri boştur. Bu iş için ayrılmış, içinde yalnızca testnet MON olan bir cüzdan kullan.
3. **Küçük ve sık commit.** Mesaj plan deposundaki görev kimliğiyle ve işaretle başlar: `G-05 s: ilk kontrat deploy edildi`. Her görev bitince push.
4. **Önce uçtan uca en ince dilim.** Deploy edilmiş bir kontrat + arayüzden atılan bir işlem çalışmadan özellik ekleme.
5. **Deploy edilen adresleri** aşağıdaki "Deploy edilenler" tablosuna yaz; arayüz bu adresleri okur.
6. **Temiz klon çalışmalı:** `.env.example` + bu README'deki komutlarla başka makinede ayağa kalkmayan şey bitmiş sayılmaz.

## Kurulum

Önerilen yığın (karar: plan K-02; değişirse burası güncellenir):

- Kontratlar: **Foundry** + Solidity (Monad docs'ta "Solidity için önerilen")
- Arayüz: TypeScript + **viem** (+ wagmi), Vite ya da Next.js
- Paket yöneticisi: pnpm

```bash
# Foundry (bir kez)
curl -L https://foundry.paradigm.xyz | bash && foundryup
forge --version

# Node/pnpm
node -v            # kurulu olmalı
npm i -g pnpm      # ya da: corepack enable

# Depo
git clone --recurse-submodules https://github.com/SabriErbas/hack-agu.git   # forge-std ve OpenZeppelin submodule
cd hack-agu
cp .env.example .env     # sonra .env'i doldur (anahtarı kimseyle paylaşma)
```

> Sabri'nin makinesinde (CachyOS, 19 Ara) kuruldu: Foundry 1.11.0 (`~/.foundry/bin`), pnpm 12.30.1 (`~/.local/bin`, `npm i -g --prefix ~/.local pnpm`), node 26.15.0. Pacman deposunda ikisi de yok. Yeni terminalde bulunmazsa PATH'e `~/.foundry/bin` ve `~/.local/bin` ekle.

## Klasör yapısı

```text
contracts/                 Foundry projesi (Solidity 0.8.30, evm prague)
  src/Pulse.sol            örnek kontrat (OpenZeppelin Ownable); fikre göre değişir
  test/  script/Deploy.s.sol   testler ve deploy betiği (PRIVATE_KEY env'den)
  lib/                     forge-std, openzeppelin-contracts (git submodule)
web/                       Vite + React 19 + TypeScript + wagmi 3 + viem + Tailwind 4
  src/config.ts            wagmi ayarı, kontrat adresleri, explorer linkleri
  src/abi/<Ad>.ts          OTOMATİK üretilir (make abi): elle düzenleme
  src/deployments.json     OTOMATİK yazılır (make deploy): {chainId: {Kontrat: adres}}, commit'lenir
  src/App.tsx              cüzdan bağla, ağ değiştir, işlem at, canlı olay akışı
  vercel.json              Vercel ayarı
agent/gpu-info.mjs         bu makinedeki GPU'ları nvidia-smi ile JSON verir (sağlayıcı tarafı için temel)
scripts/                   sync-abi, sync-deployments, deploy, new-wallet, check-env
.github/workflows/ci.yml   her push'ta forge test + web derlemesi
Makefile                   kısayollar (aşağıda)
.env.example               RPC_URL, CHAIN_ID, PRIVATE_KEY (kopyala: .env, git'e girmez)
```

## Sık kullanılan komutlar

```bash
make check     # araçlar, RPC, cüzdan, bakiye
make wallet    # yeni testnet cüzdanı üret (.env'e yazar, yalnızca adresi basar); sonra faucet.monad.xyz
make test      # forge test
make deploy    # derle → testnet'e deploy → adresleri ve ABI'leri web'e işle
make abi       # yalnızca ABI'leri yenile (kontrat değişince)
make dev       # arayüz: http://localhost:5173
make web-build # üretim derlemesi
node agent/gpu-info.mjs --pretty   # bu makinedeki GPU bilgisi
```

Yeni kontrat eklemek: `contracts/src/Yeni.sol` → `script/Deploy.s.sol`'a deploy satırı → `make deploy` → `web/src/config.ts`'te `PULSE_ADDRESS` kalıbıyla adres oku, `web/src/abi/Yeni.ts`'i import et.
Yerel deneme (anvil): `anvil` + `RPC_URL=http://127.0.0.1:8545 CHAIN_ID=31337 scripts/deploy.sh`; sonra `web/src/deployments.json`'daki 31337 satırını commit'leme.

## Canlıya alma (Vercel)

Arayüz (`web/`) Vercel'e yayınlanır; kontrat zaten zincirde. **İki yol, ilki önerilen:**

**A) GitHub bağlantısı (önerilen, her push otomatik yayınlanır)**
1. vercel.com'a GitHub hesabıyla gir, **Add New → Project**, `hack-agu` reposunu seç (private repo için Vercel'in GitHub uygulamasına bu repo izni verilmeli).
2. **Root Directory = `web`** yap. Framework Vite olarak algılanır (`web/vercel.json` zaten ayarlı).
3. Ortam değişkeni **gerekmez**: adresler `web/src/deployments.json`'dan gelir (`make deploy` yazar, commit'lenir). İsteğe bağlı: `VITE_RPC_URL`. Özel anahtar **asla** girilmez; `VITE_` ile başlayan her şey tarayıcıya gömülür.
4. Deploy. Kontratı yeniden deploy edince `deployments.json`'ı commit'le; Vercel kendiliğinden yeniden yayınlar.

**B) CLI (hızlı deneme)**
```bash
cd web
vercel login                  # tarayıcıda onay, bir kez
vercel link                   # projeyi oluştur/bağla
vercel --prod
```

Notlar: Vercel hesabı ve proje sahipliği kimde olacak karar gerektirir. Demo linkini jüriye ve oylayanlara vermek için production URL'sini `PLAN.md`'ye yaz. Wi-Fi sorunlarına karşı yerel `pnpm dev` de yedek olarak hazır dursun.

## Deploy edilenler

| Kontrat | Ağ | Adres | Explorer | Commit |
|---|---|---|---|---|
| (henüz yok) | Monad testnet (10143) | | | |

## Başka bir Claude hesabına verilecek başlangıç promptları

Plan deposundaki `README.md`'de bağlam yükleme, görev alma, karar kaydı, gün sonu ve demo promptları var. Kod tarafı için ek prompt:

```text
hack-agu (kod) ve hack-agu_plan (plan) depolarını oku: önce plan deposundaki README.md ve PLAN.md, sonra bu README.
<G-xx> görevini al (PLAN.md'de Sorumlu ve Durum'u güncelleyip push et), sonra kodu hack-agu'da yaz.
Kurallar: sadece Monad testnet, özel anahtar asla commit'lenmez, küçük sık commit ("G-xx <işaret>: ...").
İş bitince kabul ölçütünü gerçekten çalıştırıp doğrula, sonra PLAN.md'de Durum'u [x] yap ve bu README'deki
"Deploy edilenler", "Klasör yapısı" ve "Komutlar" bölümlerini gerçek duruma göre güncelle.
```

## Güncelleme kuralı (bu README için)

Yığın, komut, klasör yapısı ya da adres değişirse **aynı commit'te** burayı güncelle. Plan deposundaki README ile çelişki bırakma.
