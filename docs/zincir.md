# İmece: zincir metrikleri (Monad testnet)

Bu dosya Şule'nin pitch ve videosu için sayıların tek kaynağıdır (`docs/pitch.md`, `docs/video.md`).
Sayılar **gerçek testnet işlemlerinden** çıkarılır; elle sayı uydurulmaz. Kontrat:
[`0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`](https://testnet.monadvision.com/address/0xAf04982694a877107E07FF7b3FE89A1FD5bE7115), Monad testnet (10143).

**Durum:** duman testi (3 tur, tek makine) ve **15:00 provası (6 tur, üç makine)** ölçüldü. **15:45 final koşusu henüz yok**; koşu bitince
aşağıdaki "Yenileme" bölümündeki komutu çalıştır, pitch tablosunu o sayılarla güncelle.

## Pitch'e girecek sayılar

`docs/pitch.md` tablosunun karşılıkları. **"Duman testi"** sütunu ölçülmüş değerdir; **"8 turluk koşu"** sütunu final koşudan sonra doldurulur.

| Pitch satırı | Duman testi (iş #1, 3 tur, 14:02) | **Prova (iş #3, 6 tur, 15:05)** | 8 turluk final |
|---|---|---|---|
| Koşudaki tx sayısı | 18 | **27** (3 katılım, 13 güncelleme, 6 tur kapanışı, 3 çekim) | `[bekliyor]` |
| Ortalama onay süresi (gönderimden makbuza) | 0,82 sn (Bertan'ın log'u) | **1,01 sn** (B makinesi log'ları, 10 tx; en kısa 0,44, en uzun 1,17) | `[bekliyor]` |
| Bir turun zincirdeki kapanış süresi | 12–13 sn | **11–22 sn**, ortalama 14,0 (ilk tur 22 sn; eğitim dahil) | `[bekliyor]` |
| Toplam gas / MON (ücret) | 3.420.825 gas / 0,349 MON | **5.459.365 gas / 0,557 MON** | `[bekliyor]` |
| Ortalama blok aralığı | ~0,30 sn | ~0,30 sn | `[bekliyor]` |
| Slash | hileci 1. turda | hileci 1. turda, teminatı yandı | `[bekliyor]` |

Prova, üç makineli gerçek koşuydu (B: W1 + hileci, C: Şule, A: iş veren ve doğrulayıcı). Loss, W1'in log'una göre 2,338 → 1,620 düştü; W1 ödülünü çekti.

İş #1'in toplam maliyeti `~0,369 MON` ise gas ücretine (0,349) **yanan teminat** (hileciden 0,02 MON) eklenince çıkar (Bertan'ın hesabı).

### 8 turluk koşu için ön hesap (ölçüm değil)

Tx sayısı koşuya bağlıdır. Duman testindeki akışla (3 worker, hileci 1. turda slash'lenir ve çekim yapmaz) 8 tur için:
`1 createJob + 3 joinJob + 1 startJob + (3 + 7×2) submitUpdate + 8 finalizeRound + 3 withdraw = 33 tx`.
İşlev başına gerçek ücretlerle bu yaklaşık **0,74 MON**, prova işinin işlem başına ortalamasıyla (0,0206 MON) **~0,68 MON** gas eder. Bu bir tahmindir (provada aynı formül 27 tx verdi ve tuttu); gerçek sayı koşudan sonra aşağıdaki otomatik bölümde çıkar.

<!-- OLC:BASLA -->
_Son ölçüm: blok 89505207, 57 işlem, 3 iş; kontrat `0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`. Betik: `python scripts/zincir_olc.py`._

### Özet

| | Değer |
|---|---|
| Toplam işlem | **57** (0 başarısız) |
| Toplam gas (kullanılan) | 10.846.032 |
| Toplam ücret | **1.10630 MON** (gas limit × fiyat) |
| Ort. işlem ücreti | 0.01941 MON |
| Gas fiyatı | 102 gwei |
| Ortalama blok aralığı (ölçüm penceresi) | ~0.30 sn (12688 blok / 3827 sn; zaman damgası saniye çözünürlüklü) |
| `Slashed` olayı | 2 |
| `RoundFinalized` olayı | 10 |
| `JobClosed` olayı | 3 |
| `Withdrawn` olayı | 8 |

### İşlev başına gas ve ücret

| İşlev | Adet | Gas limit (ort.) | Kullanılan gas (ort.) | Ücret / işlem |
|---|---|---|---|---|
| `submitUpdate` | 24 | 167.101 | 167.101 | 0.01704 MON |
| `finalizeRound` | 10 | 409.253 | 409.253 | 0.04174 MON |
| `joinJob` | 8 | 141.458 | 141.458 | 0.01443 MON |
| `withdraw` | 8 | 52.368 | 52.368 | 0.00534 MON |
| `createJob` | 3 | 200.912 | 200.912 | 0.02049 MON |
| `startJob` | 3 | 150.507 | 150.507 | 0.01535 MON |
| `claimTimeout` | 1 | 138.183 | 138.183 | 0.01409 MON |

> Bu işlemlerde gas limiti kullanılan gas'a eşit (düğümler limiti tahminden veriyor), bu yüzden limit ile kullanım farkı yok. Monad ücreti **limit** üzerinden kestiği için ücret ile kullanılan gas aynı çıkıyor.

### İş #1 (blok 89491604–89491751)

- **18 işlem**: 1× `createJob`, 3× `joinJob`, 1× `startJob`, 7× `submitUpdate`, 3× `finalizeRound`, 3× `withdraw`
- Ücret: **0.34892 MON**; ilk işlemden sonuncuya 45 sn
- **Tur süreleri** (başlatma/önceki kapanıştan `finalizeRound`a, eğitim dahil): 12 sn, 12 sn, 13 sn (ort. 12.3 sn)

| Blok | Zaman (UTC+3) | İşlev | Gas | Tx |
|---|---|---|---|---|
| 89491604 | 14:02:56 | `createJob` | 216.171 | [`5f7d81aef3…`](https://testnet.monadvision.com/tx/0x5f7d81aef32d94e527d2b5f8694bda7e4c92636dc6d6ed85bcb1ac837558bd89) |
| 89491615 | 14:02:59 | `joinJob` | 146.792 | [`77d1a68422…`](https://testnet.monadvision.com/tx/0x77d1a6842229dd119dc7339e7f965f17e17f70bbaef129d2a581820ed3a638a5) |
| 89491616 | 14:03:00 | `joinJob` | 146.792 | [`491d2603ad…`](https://testnet.monadvision.com/tx/0x491d2603ad188d6f7c10ad4b496100117538c500e12502e429418aded4ac8ee1) |
| 89491616 | 14:03:00 | `joinJob` | 146.792 | [`6d5388a90a…`](https://testnet.monadvision.com/tx/0x6d5388a90a9ed556cc11dbcbb871f467ab6ad26a2dda64df34375009a55767aa) |
| 89491621 | 14:03:01 | `startJob` | 150.507 | [`6549a4ae5c…`](https://testnet.monadvision.com/tx/0x6549a4ae5ccc4750f692d4a423b71e75540adef0ed940a21ae5a3ddfe459144f) |
| 89491629 | 14:03:04 | `submitUpdate` | 167.105 | [`422265c5ac…`](https://testnet.monadvision.com/tx/0x422265c5ac58961b1a6e106121d12f301e43cdb1b05ed02223a4f305f52ac1d5) |
| 89491648 | 14:03:09 | `submitUpdate` | 167.105 | [`cacf5879fb…`](https://testnet.monadvision.com/tx/0xcacf5879fb56b24dbf7a2ca248217522dc72595fb1c388e7bdfa6df99862caa3) |
| 89491650 | 14:03:10 | `submitUpdate` | 167.105 | [`fb8caa3e3a…`](https://testnet.monadvision.com/tx/0xfb8caa3e3af10600cb7076e5d302ba9a1c253a1c83701f805593b4052becd2cd) |
| 89491659 | 14:03:13 | `finalizeRound` | 474.596 | [`aa0e8d9444…`](https://testnet.monadvision.com/tx/0xaa0e8d94449098573dbcb05888ebac25792d1b1ec0594e995f05d7c75dd0c286) |
| 89491681 | 14:03:19 | `submitUpdate` | 167.105 | [`e07608d8ee…`](https://testnet.monadvision.com/tx/0xe07608d8eed1e5410312b6da02ce882ca99c5437cdd5ed8a12f03aebcd564b3a) |
| 89491689 | 14:03:22 | `submitUpdate` | 167.075 | [`00f79a277c…`](https://testnet.monadvision.com/tx/0x00f79a277ca01b856f2ca6e93650c9a3adc817a01de4862575aff0ddc3fd693c) |
| 89491698 | 14:03:25 | `finalizeRound` | 374.253 | [`909d199320…`](https://testnet.monadvision.com/tx/0x909d199320a4ab3ebe7c0fea1c09a9e53c5fa13d0a87c8a12cfc75d16c094e68) |
| 89491727 | 14:03:33 | `submitUpdate` | 167.075 | [`10ebf58bb2…`](https://testnet.monadvision.com/tx/0x10ebf58bb2c9a394aebe5b6f32d5bf54bd5615da9c9002893a3bf9de9ad1618c) |
| 89491729 | 14:03:34 | `submitUpdate` | 167.105 | [`20677ed354…`](https://testnet.monadvision.com/tx/0x20677ed3548babf10126dce3344c6e3eccb19cd65fe3f47c24ade8f5cd111ab8) |
| 89491743 | 14:03:38 | `finalizeRound` | 438.143 | [`781c8cfb79…`](https://testnet.monadvision.com/tx/0x781c8cfb790d7176c6cd8b2052b1d943fa7a689b3826ed20eeafb203ae6406a0) |
| 89491749 | 14:03:40 | `withdraw` | 52.368 | [`7bcaf3e144…`](https://testnet.monadvision.com/tx/0x7bcaf3e1447a9ca243747df1368d0e392bcfe87c7152cad7b5c476abd0c1045a) |
| 89491749 | 14:03:40 | `withdraw` | 52.368 | [`e6fd75aace…`](https://testnet.monadvision.com/tx/0xe6fd75aace3274b6532686ff45c5123edb892bd91d0378719cd50f6a26de2e85) |
| 89491751 | 14:03:41 | `withdraw` | 52.368 | [`d4e38fd856…`](https://testnet.monadvision.com/tx/0xd4e38fd856c7536f5b266fa3727ab16ce1b2a109807d89d2eeadcb4fb50d820d) |

### İş #2 (blok 89492035–89492375)

- **12 işlem**: 1× `createJob`, 2× `joinJob`, 1× `startJob`, 4× `submitUpdate`, 1× `finalizeRound`, 1× `claimTimeout`, 2× `withdraw`
- Ücret: **0.20052 MON**; ilk işlemden sonuncuya 103 sn
- **Tur süreleri** (başlatma/önceki kapanıştan `finalizeRound`a, eğitim dahil): 9 sn (ort. 9.0 sn)

| Blok | Zaman (UTC+3) | İşlev | Gas | Tx |
|---|---|---|---|---|
| 89492035 | 14:05:06 | `createJob` | 193.306 | [`d13e96b5f6…`](https://testnet.monadvision.com/tx/0xd13e96b5f632728b65732bfe0a4753b302c8dfdf466a77d46035c0ff26aad83f) |
| 89492054 | 14:05:12 | `joinJob` | 146.792 | [`6046315b67…`](https://testnet.monadvision.com/tx/0x6046315b6733c90679c0eecfd8af4cc1ff8da64ee3dc58058cc915564ac879d9) |
| 89492054 | 14:05:12 | `joinJob` | 146.792 | [`d12ff20a10…`](https://testnet.monadvision.com/tx/0xd12ff20a108cb3f8bc6626b78e523ffab7d672c86ba6b1aab2b5935fd3cb9b37) |
| 89492061 | 14:05:14 | `startJob` | 150.507 | [`5e27676b07…`](https://testnet.monadvision.com/tx/0x5e27676b07259009fd65d138f653e6541818df8b73bf9ff81f0e5e4dcbc2eb39) |
| 89492075 | 14:05:18 | `submitUpdate` | 167.105 | [`16779e2e37…`](https://testnet.monadvision.com/tx/0x16779e2e373e9495cc2455c07fd85ef00eef6fca8fe2af8bc008e0070509b26f) |
| 89492075 | 14:05:18 | `submitUpdate` | 167.090 | [`73ebafeced…`](https://testnet.monadvision.com/tx/0x73ebafeced6ad2ccecb989b6df1581374c6981154429c252cb67db03b659ebd1) |
| 89492090 | 14:05:23 | `finalizeRound` | 417.121 | [`2e156230e6…`](https://testnet.monadvision.com/tx/0x2e156230e6175466516e38ff4c0b4cc1b3007050e551c60d2bea23394b5abaf4) |
| 89492100 | 14:05:26 | `submitUpdate` | 167.105 | [`47e16e95d7…`](https://testnet.monadvision.com/tx/0x47e16e95d78540293b335595ef5efea009c33099e7fce7389c3397c013470b64) |
| 89492106 | 14:05:28 | `submitUpdate` | 167.105 | [`a89e8b1298…`](https://testnet.monadvision.com/tx/0xa89e8b129866e644b92c9dae217f1fec8b24df6ae4a2ced4c8ab3b0baa56d8f6) |
| 89492366 | 14:06:46 | `claimTimeout` | 138.183 | [`bc6b58f858…`](https://testnet.monadvision.com/tx/0xbc6b58f85833d53e5582fb139937f0915fb407695909d2b8f8892754b02bf9a0) |
| 89492373 | 14:06:48 | `withdraw` | 52.368 | [`f526fa0020…`](https://testnet.monadvision.com/tx/0xf526fa00206b99797dbb490a42dfc99992cd3185d26d7a2df2e7cd46386ce56b) |
| 89492375 | 14:06:49 | `withdraw` | 52.368 | [`1a657d763c…`](https://testnet.monadvision.com/tx/0x1a657d763c3620d42e58b4735b4347c007ae03ec54d41a6a9cddb44b92d73409) |

### İş #3 (blok 89503779–89504292)

- **27 işlem**: 1× `createJob`, 3× `joinJob`, 1× `startJob`, 13× `submitUpdate`, 6× `finalizeRound`, 3× `withdraw`
- Ücret: **0.55686 MON**; ilk işlemden sonuncuya 155 sn
- **Tur süreleri** (başlatma/önceki kapanıştan `finalizeRound`a, eğitim dahil): 22 sn, 13 sn, 11 sn, 12 sn, 13 sn, 13 sn (ort. 14.0 sn)

| Blok | Zaman (UTC+3) | İşlev | Gas | Tx |
|---|---|---|---|---|
| 89503779 | 15:04:08 | `createJob` | 193.261 | [`b6c8c34dd9…`](https://testnet.monadvision.com/tx/0xb6c8c34dd956182bdf36b21ab1b086273ebbb3013792d6cb822eae4b0b4814fd) |
| 89503934 | 15:04:55 | `joinJob` | 146.792 | [`c303f31fcf…`](https://testnet.monadvision.com/tx/0xc303f31fcf3b16ea1c60c464d60939846278ec2a7f8712dd5f1f564225993592) |
| 89503937 | 15:04:56 | `joinJob` | 125.457 | [`f0f8002ff0…`](https://testnet.monadvision.com/tx/0xf0f8002ff0187992d9f21b2b30fd3673bd3e617c6f86bc58543c52438d51eac4) |
| 89503992 | 15:05:12 | `joinJob` | 125.457 | [`f19036b258…`](https://testnet.monadvision.com/tx/0xf19036b258489057c9f551a00993a40b586821e1f82a0ecb8399928d6eb36836) |
| 89504001 | 15:05:15 | `startJob` | 150.507 | [`273b3fbe23…`](https://testnet.monadvision.com/tx/0x273b3fbe233b02f19e98d653badb9d56ac9e54b4c5a9ee002663fcdeb4da209f) |
| 89504011 | 15:05:18 | `submitUpdate` | 167.105 | [`a8212e6ee5…`](https://testnet.monadvision.com/tx/0xa8212e6ee54543d5934341259af9d840b786023d870e53907c2f93ce4bef7ae1) |
| 89504032 | 15:05:24 | `submitUpdate` | 167.105 | [`a14d31b243…`](https://testnet.monadvision.com/tx/0xa14d31b2433b0631cb28f34cb16594a39b7a284ff1a8e382a90e8553e16374d0) |
| 89504065 | 15:05:34 | `submitUpdate` | 167.105 | [`c027737f40…`](https://testnet.monadvision.com/tx/0xc027737f40ce4f7d12bfa58b869ea46840ee353044976def3c396a8b0988780e) |
| 89504074 | 15:05:37 | `finalizeRound` | 453.162 | [`e959fa6f07…`](https://testnet.monadvision.com/tx/0xe959fa6f07b6648294516621d72c771a3c780e126a55eddd98a66219670c987a) |
| 89504101 | 15:05:45 | `submitUpdate` | 167.105 | [`2ec5f3b329…`](https://testnet.monadvision.com/tx/0x2ec5f3b329dec6992ba86f081bdc8e4bdd03402b86b9d206c20ab82f044861b9) |
| 89504108 | 15:05:47 | `submitUpdate` | 167.105 | [`6c75b17719…`](https://testnet.monadvision.com/tx/0x6c75b17719b7e3fef789122e0cdd0016bff383da93adf52c9f003164fb86d613) |
| 89504117 | 15:05:50 | `finalizeRound` | 374.253 | [`7625f2d58c…`](https://testnet.monadvision.com/tx/0x7625f2d58cfb228117e9eb6dea4fe63360d5ecfd8d17f08ea3bdb8866cb9b533) |
| 89504138 | 15:05:56 | `submitUpdate` | 167.105 | [`853e5144ef…`](https://testnet.monadvision.com/tx/0x853e5144efff43d9ea17185aa86ffc2bbff10d046e49ff7103b181545f550bac) |
| 89504146 | 15:05:59 | `submitUpdate` | 167.105 | [`f3fca01ec5…`](https://testnet.monadvision.com/tx/0xf3fca01ec54889fe28f41b76dc5466b72b36831595c16e0b8d9eae57557e5078) |
| 89504154 | 15:06:01 | `finalizeRound` | 374.283 | [`c53373a842…`](https://testnet.monadvision.com/tx/0xc53373a842d82dea22470422720f7218bbc4f1c84e48e6373f4ede85c9f1fbdf) |
| 89504173 | 15:06:07 | `submitUpdate` | 167.105 | [`4eb60855de…`](https://testnet.monadvision.com/tx/0x4eb60855de18ddb4a1914aa62ab522c9116710e1cee81be136c8b4ca2c2666e0) |
| 89504184 | 15:06:10 | `submitUpdate` | 167.105 | [`ffd5baab38…`](https://testnet.monadvision.com/tx/0xffd5baab38ad68d5fa85105ca569f44d03c7f8ccea10e96114368838616967c6) |
| 89504192 | 15:06:13 | `finalizeRound` | 374.268 | [`650e2a6425…`](https://testnet.monadvision.com/tx/0x650e2a6425d6542e91f7a0597817ee4928f72257083ee9f4ff78e20701e7aec9) |
| 89504219 | 15:06:21 | `submitUpdate` | 167.105 | [`e2de31cbae…`](https://testnet.monadvision.com/tx/0xe2de31cbaeb24cec3bbe6191e13737595e366fb293e86751589733506b78b393) |
| 89504227 | 15:06:23 | `submitUpdate` | 167.105 | [`1b50f46562…`](https://testnet.monadvision.com/tx/0x1b50f4656256fe549134ba08e69aabbd02128f6d1297048931eb959dd7de43dc) |
| 89504238 | 15:06:26 | `finalizeRound` | 374.298 | [`3155b9c732…`](https://testnet.monadvision.com/tx/0x3155b9c732e84d553c0abe573b7d8b935e71a765e92dac3497b98ce7a686b3aa) |
| 89504263 | 15:06:34 | `submitUpdate` | 167.105 | [`c26605127b…`](https://testnet.monadvision.com/tx/0xc26605127bcf6730b068c641b2ecf8a0c6e9acf46b44c2a4af4b2e74a99f94b7) |
| 89504273 | 15:06:37 | `submitUpdate` | 167.105 | [`b054426094…`](https://testnet.monadvision.com/tx/0xb0544260940161791db9dbd0234ebd1014d07af266f1168adaba927bbca42028) |
| 89504281 | 15:06:39 | `finalizeRound` | 438.158 | [`bc81bf1654…`](https://testnet.monadvision.com/tx/0xbc81bf1654778cb7957d37d2b3c2ce466b6408afd9d86cdfca855ba875a204a5) |
| 89504288 | 15:06:42 | `withdraw` | 52.368 | [`0dcbb6cce5…`](https://testnet.monadvision.com/tx/0x0dcbb6cce53844b5c7f77c37d4c7d01b8a006c376753c7a034c33c865a068579) |
| 89504288 | 15:06:42 | `withdraw` | 52.368 | [`581fe28b09…`](https://testnet.monadvision.com/tx/0x581fe28b09f2d090d37fb40d50a8dc501c06c03da0b1cdddf6f6d9e74bdecb9e) |
| 89504292 | 15:06:43 | `withdraw` | 52.368 | [`62e5d522d1…`](https://testnet.monadvision.com/tx/0x62e5d522d130e9872f2af1db0f8b8ff92881a519465d06963a63c7e9754a3a44) |

<!-- OLC:BITIS -->

## Onay süresi nereden geliyor

Zincirden yalnızca **blok zamanı** (saniye çözünürlüklü) okunur; "gönderimden makbuza" süresini **düğümlerin kendi log'u** ölçer
(`✓ createJob 0.92 sn …` satırları). Duman testi (Bertan, `6514906`, 18 tx):

| | Süre |
|---|---|
| Ortalama onay (tüm tx) | 0,82 sn (doğrulayıcı tarafı: 0,83 sn) |
| `createJob` | 0,92 sn |
| `startJob` | 0,90 sn |
| `finalizeRound` | 1,05 / 0,26 / 1,12 sn |
| `withdraw` | 0,44 sn |

Ek bağımsız ölçüm (Sabri'nin `cli.py fund` transferleri, halka açık RPC, 19 Ara): 0,18 / 0,40 / 0,66 sn.
Bunlar **kaynağı log olan** sayılardır; log dosyaları depoya girmiyor, 15:00 ve 15:45 koşularında log'u `gunluk/` altına kopyalayın ki
sayı doğrulanabilsin.

## "Neden zincir, neden Monad" (taslak; final sayılarla güncellenecek)

Her katılım, her güncelleme ve her tur kapanışı ayrı bir işlem. Duman testinde 3 turluk iş **18 işlemle 45 sn'de** kapandı:
tur başına yaklaşık 12 sn, bunun 5–6 sn'si eğitim. Her işlem yaklaşık **0,8 sn** içinde onaylandı ve bütün iş
**~0,35 MON** gas tuttu. Bu hız sayesinde koordinasyon eğitimi bekletmiyor: doğrulayıcı güncellemeleri okuyor, hash ve loss zincire yazılıyor,
hileli güncelleme aynı turda slash'leniyor (iş #1, blok `89491659`, `Slashed` olayı, 0,02 MON yandı). İş veren kaçarsa
`claimTimeout` ile (iş #2, blok `89492366`) kalan ödül ve teminat worker'lara geçti. Yani emanet, teminat ve slash **kontratta**;
bir platform şirketine güvenmek gerekmiyor.

Kıyas olarak pitch'teki "Ethereum L1'de 12 sn blok, ~13 dk kesinlik" ifadesi genel bilgidir, **bu projede ölçülmedi**; sunumda "yaklaşık" diye söyleyin.

## Örnek işlemler (explorer'da gösterilecek)

| Ne | Tx |
|---|---|
| Kontrat deploy (gas 2.691.571, ~0,27 MON) | [`0x34507ff1…e040`](https://testnet.monadvision.com/tx/0x34507ff1b3b283dc925bcc3ea25ef37016e9c3daee46416f5d9ec9f8e953e040) |
| `createJob` (iş #1) | [`0x5f7d81ae…bd89`](https://testnet.monadvision.com/tx/0x5f7d81aef32d94e527d2b5f8694bda7e4c92636dc6d6ed85bcb1ac837558bd89) |
| `finalizeRound` + `Slashed` (hileci yakıldı, iş #1 tur 1) | [`0xaa0e8d94…c286`](https://testnet.monadvision.com/tx/0xaa0e8d94449098573dbcb05888ebac25792d1b1ec0594e995f05d7c75dd0c286) |
| `claimTimeout` (iş veren kaçtı, iş #2) | blok 89492366; tam liste otomatik bölümdeki iş #2 tablosunda |

## Sınırlar (pitch'te dürüst olun)

- **Testnet.** Ücretler testnet MON'u; gerçek maliyet değildir. Gas fiyatı 102 gwei idi ve zamanla değişir.
- **Gas limiti = kullanılan gas.** Düğümler limiti tahminden veriyor. Monad ücreti **limit** üzerinden kestiği için bu iki sayı aynı.
- **Zaman damgaları saniye çözünürlüklü**, blok aralığı (~0,30 sn) yaklaşık bir ortalamadır.
- **Tur süresi eğitim ve doğrulayıcı poll aralığını içerir**, saf zincir süresi değildir. Saf zincir gecikmesi için onay süresi sütununa bakın.
- Duman testi **tek makinede** koştu; üç makineli koşuda RPC sınırı (429) ve ağ gecikmesi sayıları değiştirebilir.
- Onay süreleri (0,82 sn) Bertan'ın log'larından alındı ve bağımsız doğrulanmadı.

## Yenileme (koşulardan sonra)

```bash
cd ~/Masaüstü/hack-agu && . .venv/bin/activate
python scripts/zincir_olc.py            # "OLC" işaretleri arasını yeniden yazar
python scripts/zincir_olc.py --print    # yalnızca ekrana bas
git add docs/zincir.md scripts/zincir_olc.py && git commit -m "G-?? s: zincir metrikleri güncellendi" && git push
```

Betik halka açık RPC'lerde 429 alırsa kendiliğinden bekleyip yedek uca geçer; yine de olmazsa 30 sn sonra yeniden dene.
Sonra `docs/pitch.md` ve `docs/video.md`'deki `[SABRİ: …]` yer tutucuları bu dosyadan doldurulur.
