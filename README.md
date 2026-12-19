# hack-agu

Monad Blitz Kayseri v2 (19 Aralık 2026) hackathon projesinin **kod** deposu. Plan, karar ve takip ayrı depoda: [`hack-agu_plan`](https://github.com/SabriErbas/hack-agu_plan) (yerelde `~/Masaüstü/hack-agu_plan`).

> **Bu README, depoyu ilk kez gören bir Claude hesabı (ya da insan) için yazıldı.** Kodlamaya başlamadan önce plan deposundaki `README.md` ve `PLAN.md`'yi oku. Ne yapılacağı, kimin neyi aldığı ve kararlar orada; burada yalnızca nasıl kurulur, nasıl çalışır ve kod kuralları var. Çelişkide plan deposundaki `PLAN.md` geçerlidir.

## Proje

**Fikir:** henüz seçilmedi (plan deposunda K-01). Seçilince buraya tek cümleyle yazılır: *"Kullanıcı X yapar, Monad'da Y olur."*

**Durum:** iskelet bekleniyor (plan: G-04).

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
git clone https://github.com/SabriErbas/hack-agu.git
cd hack-agu
cp .env.example .env     # sonra .env'i doldur (anahtarı kimseyle paylaşma)
```

> Sabri'nin makinesinde (CachyOS, 19 Ara) kuruldu: Foundry 1.11.0 (`~/.foundry/bin`), pnpm 12.30.1 (`~/.local/bin`, `npm i -g --prefix ~/.local pnpm`), node 26.15.0. Pacman deposunda ikisi de yok. Yeni terminalde bulunmazsa PATH'e `~/.foundry/bin` ve `~/.local/bin` ekle.

## Klasör yapısı

İskelet kurulunca doldurulur (plan: G-04). Hedef:

```text
contracts/   Foundry projesi (src/, test/, script/)
web/         arayüz
.env.example boş değerli ortam değişkenleri (RPC_URL, PRIVATE_KEY, ...)
```

## Sık kullanılan komutlar

İskelet kurulunca doğrulanıp güncellenir. Beklenen:

```bash
cd contracts && forge build && forge test
forge script script/Deploy.s.sol --rpc-url $RPC_URL --private-key $PRIVATE_KEY --broadcast   # testnet
cd ../web && pnpm install && pnpm dev
```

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
