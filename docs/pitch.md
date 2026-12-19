# İmece: pitch ve gönderim metinleri

## Gönderim formu notları (blitz.devnads.com, 19 Aralık 13:45'te bakıldı)

Form giriş yapmadan görünmüyor. Aşağıdakiler etkinlik sayfasından ve sitenin herkese açık
`/api/showcase` verisinden (önceki Blitz gönderimlerinin alanları) çıkarıldı. Giriş yapınca formun
kendisiyle karşılaştırın ve farkı buraya yazın.

| Alan (API adı) | Sitede nasıl görünüyor | Not |
|---|---|---|
| `title` | Proje adı | Önceki gönderimlerde 80 karaktere kadar ad var |
| `description` | Kartın tamamı | Tek açıklama alanı; ayrı "kısa açıklama" yok. Önceki gönderimlerde 107 ile 3.395 karakter arası metin var, sınır görülmedi. Kart önizlemesi ilk ~150 karakteri gösteriyor: ilk cümle vaat olsun. Kontrat adresi buraya yazılıyor (ayrı alan yok). |
| `team_members` | Ekip adları | Virgülle: "Sabri Erbaş, Şule Aydın, Bertan Kuzeyli" |
| `github_url` | **CODE** düğmesi | `https://github.com/sabrierbas/hack-agu` |
| `demo_url` | **LIVE** düğmesi | Vercel dashboard URL'si (G-15) |
| `tweet_url` | **DEMO** düğmesi | **Video buraya gidiyor:** önceki ekipler videoyu X'te (Twitter) paylaşıp tweet linkini vermiş. YouTube (liste dışı) linki de büyük ihtimalle kabul edilir; formda kontrol edin. |
| `category` | Etiket | Serbest ya da listeden; ör. "AI / compute" |
| `image_url` | Kart görseli | Görsel yükleniyor (png/jpg/webp). Dashboard ekran görüntüsü, 16:9 |
| `monskills_used` | — | Evet/hayır kutusu |

Zaman: etkinlik sayfasında Hacking 10:45–17:30, oylama ve sunumlar 17:30'da başlıyor. Bizim iç
kapanışımız 16:30 (gönderim en geç 16:20); formun kendi kapanış saatini girişte kontrol edin.

X'te tweet 280 karakter (ücretsiz hesap). Aşağıdaki "kısa metin" bu yüzden ≤ 280.

---

## Vaat

Güvenmediğin bilgisayarlarda model eğit: dürüst çalışan ödülünü alır, hile yapanın teminatı Monad'da yanar.

## Problem

Verisi olan ama GPU'su olmayan bir öğrenci kulübü, tanıdıklarının geceleri boşta duran bilgisayarlarında
model eğitmek istiyor. Ama:

- **Worker hile yapabilir:** eğitmek yerine gürültü gönderip ödülü alır.
- **Worker tembellik edebilir:** modeli hiç eğitmeden geri yollar.
- **İş veren ödemeden kaçabilir:** iş bitince parayı vermez.

Taraflar birbirini tanısa bile kimin dürüst olduğunu kanıtlamanın yolu yok.

## Nasıl çalışır

1. İş veren ödülü ve kendi teminatını Monad'daki kontrata kilitler; worker'lar teminat yatırıp katılır.
2. Her turda worker'lar küçük bir dil modelini kendi verilerinde eğitir, güncellemenin hash'ini ve
   loss'unu zincire yazar.
3. Doğrulayıcı her güncellemeyi gizli tuttuğu doğrulama setinde ölçer: iyi olanların ortalaması yeni
   model olur ve tur ödülünü paylaşır; gürültü ya da eğitilmemiş güncelleme reddedilir, teminatı yanar.

## Neden zincir

- **Emanet ve teminat:** ödül baştan kontratta; iş veren "sonra öderim" diyemez.
- **Otomatik slash:** reddedilen worker'ın teminatı kontratın kendisi tarafından yakılır, iş verene gitmez.
  Kimse reddederek para kazanamaz: tur bütçesi sabit, kimse kabul edilmezse o da yakılır.
- **Değiştirilemez model soy ağacı:** her turun başlangıç modelinin sha256'sı, her güncellemenin hash'i,
  loss'u ve kabul/ret kararı zincirde. İndirdiğin modelin değiştirilmediğini herkes kontrol edebilir.
- **Zaman aşımı koruması:** iş veren turu kapatmadan kaybolursa, süre + 60 sn sonra herkes
  `claimTimeout` çağırır; kalan ödül ve iş verenin teminatı worker'lara bölünür. Testnet kanıtı (iş #2): [claimTimeout tx'i](https://testnet.monadvision.com/tx/0xbc6b58f85833d53e5582fb139937f0915fb407695909d2b8f8892754b02bf9a0).

Zincir olmasa bu güveni bir platform şirketi sağlardı: parayı o tutar, kararı o verir, kayıtları o saklar.

## Neden Monad

Koordinasyon her turda zincirde: katılım, her worker'ın güncellemesi, tur kapanışı ayrı birer tx.

- Hızlı blok ve kesinlik sayesinde tur, eğitimi bekletmeden dakikalar içinde kapanıyor.
  Ethereum L1'de (12 sn blok, ~13 dk kesinlik) her tur dakikalarca beklerdi.
- Canlı ilerleme bile zincire yazılabiliyor (`reportProgress`, her 50 adımda bir).
- Ücret düşük: 6 turluk prova koşusu (27 tx) toplam 0,557 MON gas tuttu (testnet MON'u).

Ölçülen sayılar (kaynak: `docs/zincir.md`; final sütunu 15:45 koşusundan sonra dolacak):

| | Prova (iş #3, 6 tur) | 8 turluk final |
|---|---|---|
| Koşudaki tx sayısı | 27 | [bekliyor] |
| Ortalama onay süresi (gönderimden makbuza) | 1,01 sn | [bekliyor] |
| Bir turun zincirdeki kapanış süresi (eğitim dahil) | 11–22 sn, ort. 14 sn | [bekliyor] |
| Toplam gas / MON | 5.459.365 gas / 0,557 MON | [bekliyor] |

## Dürüst sınırlar ve yol haritası

- **Doğrulayıcı bugün iş verenin kendisi.** Reddederek para kazanamaz (bütçe sabit, kesilen teminat
  yakılır), ama sahte bir worker'la anlaşabilir. Yol haritası: doğrulama setinin sonda açıklanması
  (`revealValSet` kontratta hazır) ve çok doğrulayıcılı komite.
- **Doğrulama seti gizli değil.** Prototipte herkese açık bir metnin son %10'u; hash'i baştan zincire
  taahhüt ediliyor.
- **Blob deposu tek sunucu.** Ağırlık dosyaları zincir dışında, iş verenin makinesinde; hash'leri zincirde
  olduğu için değiştirilirse anlaşılır ama sunucu kapanırsa iş durur. Yol haritası: IPFS.
- Kopyalamaya karşı yalnızca birebir aynı hash engelleniyor; commit-reveal yok.
- Model küçük (karakter düzeyinde mini GPT, CPU'da eğitiliyor). Aynı akış büyük modellerde LoRA
  farklarıyla çalışır, ama bunu bugün göstermiyoruz.
- Yalnızca Monad testnet; denetim yok.

---

## Gönderim formu metinleri

### Başlık

İmece: güvenmediğin bilgisayarlarla teminatlı model eğitimi

### Kısa açıklama (≤ 280 karakter; X paylaşımı ve kartın ilk satırı)

> İmece: güvenmediğin bilgisayarlarda model eğit. Ödül ve teminatlar Monad'daki kontratta; her turun model hash'i ve loss'u zincire yazılıyor. Hileli güncelleme gönderenin teminatı yanıyor, iş veren kaçarsa para worker'lara geçiyor.

(230 karakter.)

### Uzun açıklama (formun `description` alanı)

İmece, güvenmediğin bilgisayarlarda model eğitmeyi sağlar. Dürüst çalışan ödülünü alır, hile yapanın teminatı Monad'da yanar.

Problem: verisi olup GPU'su olmayan bir ekip, tanıdıklarının boştaki bilgisayarlarında model eğitmek ister. Ama worker eğitmek yerine gürültü gönderebilir, hiç eğitmeden geri yollayabilir; iş veren de iş bitince ödemeden kaçabilir.

Nasıl çalışır: İş veren ödülü ve kendi teminatını kontrata kilitler, worker'lar teminat yatırıp katılır. Her turda worker'lar küçük bir dil modelini eğitir ve güncellemenin hash'ini ve loss'unu zincire yazar. Doğrulayıcı her güncellemeyi kendi doğrulama setinde ölçer; iyi olanların ortalaması yeni model olur ve tur ödülünü paylaşır, gürültülü ya da eğitilmemiş güncelleme reddedilir ve teminatı kontrat tarafından yakılır.

Neden zincir: Ödül baştan emanette. Kesilen teminat iş verene değil yakılır, tur bütçesi sabittir; kimse reddederek para kazanamaz. Her turun model hash'i zincirde: değiştirilemez bir model soy ağacı. İş veren turu kapatmadan kaybolursa zaman aşımıyla kalan ödül ve teminatı worker'lara geçer.

Neden Monad: Her katılım, her güncelleme ve her tur kapanışı ayrı bir tx. Testnetteki 6 turluk provada 27 tx, ortalama 1,01 sn onay; bir tur eğitim dahil ortalama 14 sn sürdü, 0,557 MON gas tuttu. Ethereum L1'de her tur dakikalarca beklerdi.

Bugün Monad testnet'te çalışan: kontrat (doğrulanmış), üç dizüstüyle gerçek koşu (provada 6 tur), hilecinin zincirde yakalanıp teminatının yanması, canlı dashboard.

Dürüst sınırlar: doğrulayıcı şimdilik iş verenin kendisi; doğrulama seti gerçekten gizli değil; ağırlıklar tek sunucuda. Yol haritası: doğrulama setinin sonda açıklanması, çok doğrulayıcılı komite, IPFS.

Kontrat (Monad testnet): 0xAf04982694a877107E07FF7b3FE89A1FD5bE7115
Monad Blitz Kayseri'de, 19 Aralık 2026'da yazıldı.

## Topluluk oyu metni

> Tanıdıklarının bilgisayarlarıyla birlikte model eğitiyorsun ama kimseye güvenmek zorunda değilsin. İmece'de hile yapanın teminatı Monad'da yanıyor, iş veren kaçarsa para çalışanlara geçiyor. Videoda hileciyi canlı yakalıyoruz.

**Ekran görüntüsü:** final koşudan dashboard; hilecinin pembe RET satırı ve iniş yapan loss eğrisi aynı
karede. 16:9, 1280 px genişlik. Dosya: `docs/img/dashboard.png` (koşudan sonra eklenecek).
