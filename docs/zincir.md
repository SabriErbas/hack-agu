# İmece: zincir metrikleri (Monad testnet)

Bu dosya Şule'nin pitch ve videosu için sayıların tek kaynağıdır (`docs/pitch.md`, `docs/video.md`).
Sayılar **gerçek testnet işlemlerinden** çıkarılır; elle sayı uydurulmaz. Kontrat:
[`0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`](https://testnet.monadvision.com/address/0xAf04982694a877107E07FF7b3FE89A1FD5bE7115), Monad testnet (10143).

**Durum:** duman testi, 15:00 provası ve **final koşu (iş #4, 8 tur, üç makine) ölçüldü**. Final sayılar tabloda ve aşağıdaki otomatik bölümde. Yeni bir koşu olursa
aşağıdaki "Yenileme" bölümündeki komutu çalıştır.

## Pitch'e girecek sayılar

`docs/pitch.md` tablosunun karşılıkları. **"Duman testi"** sütunu ölçülmüş değerdir; **"8 turluk koşu"** sütunu final koşudan sonra doldurulur.

| Pitch satırı | Duman testi (iş #1, 3 tur) | Prova (iş #3, 6 tur, 15:05) | **Final (iş #4, 8 tur, 15:35)** |
|---|---|---|---|
| Koşudaki tx sayısı | 18 | 27 | **34** (3 katılım, 17 güncelleme, 8 tur kapanışı, 3 çekim, 1 `revealValSet`, 1 `startJob`, 1 `createJob`) |
| Ortalama onay süresi (gönderimden makbuza) | 0,82 sn (Bertan'ın log'u) | 1,01 sn (B log'u, 10 tx) | **0,96 sn** (B makinesi log'ları, 12 tx; en kısa 0,24, en uzun 1,22) |
| Bir turun zincirdeki kapanış süresi | 12–13 sn | 11–22 sn (ort. 14,0) | **10–17 sn**, ortalama 12,8 (ilk tur 17 sn; eğitim dahil) |
| Toplam gas / MON (ücret) | 3.420.825 gas / 0,349 MON | 5.459.365 gas / 0,557 MON | **6.953.144 gas / 0,709 MON** |
| Ortalama blok aralığı | ~0,30 sn | ~0,30 sn | ~0,30 sn |
| Slash | hileci 1. turda | hileci 1. turda | **hileci 1. turda, 0,02 MON teminatı yandı** |
| Doğrulama val loss | 4,328 → 2,095 | 4,328 → 1,814 (Bertan) | **2,339 (1. tur sonrası) → 1,750 (8. tur sonrası)**; iki dürüst worker 8/8 kabul |

Prova ve final, üç makineli gerçek koşulardı (A: iş veren ve doğrulayıcı, B: W1 + hileci, C: Şule). Finalde W1'in yerel loss'u 2,338 → 1,547 düştü; W1 ve Şule 8/8 turda kabul aldı, ikisi de 0,04 MON kazandı (`gunluk/2026-12-19/final-status.txt`).

İş #1'in toplam maliyeti `~0,369 MON` ise gas ücretine (0,349) **yanan teminat** (hileciden 0,02 MON) eklenince çıkar (Bertan'ın hesabı).

### Ön hesap tuttu mu?

Final öncesi tahmin 33 tx ve ~0,68–0,74 MON idi (`1 createJob + 3 joinJob + 1 startJob + 17 submitUpdate + 8 finalizeRound + 3 withdraw`).
Gerçek: **34 tx ve 0,709 MON**; fark, finalde eklenen tek `revealValSet` işlemi (doğrulama setinin açıklanması).

<!-- OLC:BASLA -->
_Son ölçüm: blok 89511491, 91 işlem, 4 iş; kontrat `0xAf04982694a877107E07FF7b3FE89A1FD5bE7115`. Betik: `python scripts/zincir_olc.py`._

### Özet

| | Değer |
|---|---|
| Toplam işlem | **91** (0 başarısız) |
| Toplam gas (kullanılan) | 17.799.176 |
| Toplam ücret | **1.81552 MON** (gas limit × fiyat) |
| Ort. işlem ücreti | 0.01995 MON |
| Gas fiyatı | 102 gwei |
| Ortalama blok aralığı (ölçüm penceresi) | ~0.30 sn (19724 blok / 5949 sn; zaman damgası saniye çözünürlüklü) |
| `Slashed` olayı | 3 |
| `RoundFinalized` olayı | 18 |
| `JobClosed` olayı | 4 |
| `Withdrawn` olayı | 11 |

### İşlev başına gas ve ücret

| İşlev | Adet | Gas limit (ort.) | Kullanılan gas (ort.) | Ücret / işlem |
|---|---|---|---|---|
| `submitUpdate` | 41 | 167.103 | 167.103 | 0.01704 MON |
| `finalizeRound` | 18 | 401.639 | 401.639 | 0.04097 MON |
| `joinJob` | 11 | 139.033 | 139.033 | 0.01418 MON |
| `withdraw` | 11 | 52.368 | 52.368 | 0.00534 MON |
| `createJob` | 4 | 198.999 | 198.999 | 0.02030 MON |
| `startJob` | 4 | 150.507 | 150.507 | 0.01535 MON |
| `claimTimeout` | 1 | 138.183 | 138.183 | 0.01409 MON |
| `revealValSet` | 1 | 76.808 | 76.808 | 0.00783 MON |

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

### İş #4 (blok 89509589–89511328)

- **34 işlem**: 1× `createJob`, 3× `joinJob`, 1× `startJob`, 17× `submitUpdate`, 8× `finalizeRound`, 3× `withdraw`, 1× `revealValSet`
- Ücret: **0.70922 MON**; ilk işlemden sonuncuya 525 sn
- **Tur süreleri** (başlatma/önceki kapanıştan `finalizeRound`a, eğitim dahil): 17 sn, 10 sn, 13 sn, 12 sn, 14 sn, 12 sn, 12 sn, 12 sn (ort. 12.8 sn)

| Blok | Zaman (UTC+3) | İşlev | Gas | Tx |
|---|---|---|---|---|
| 89509589 | 15:33:20 | `createJob` | 193.261 | [`7b967098a1…`](https://testnet.monadvision.com/tx/0x7b967098a181c9344f02eb873b9417f9b7b44b21fb980b081273b4a31810c76e) |
| 89510903 | 15:39:57 | `joinJob` | 146.792 | [`68e7b50e5a…`](https://testnet.monadvision.com/tx/0x68e7b50e5a3fe6e0f3898e12fabf72f2e24018b8aee6247b8baaf485cdb9ec45) |
| 89510909 | 15:39:58 | `joinJob` | 125.457 | [`a93dbea81f…`](https://testnet.monadvision.com/tx/0xa93dbea81f9f377b24909617c008f30091f1f3edc20e9befa16d9835ee06e6bf) |
| 89510922 | 15:40:02 | `joinJob` | 125.457 | [`14518753d4…`](https://testnet.monadvision.com/tx/0x14518753d4c5c6cb63c41f22db3ed584b4784c4f48b92efb1d9e224a683b581c) |
| 89510941 | 15:40:08 | `startJob` | 150.507 | [`6f04de2bc6…`](https://testnet.monadvision.com/tx/0x6f04de2bc6b41d2a3d497a2119faea17a7b5427ac91bf7ae8ba418143f5cea63) |
| 89510951 | 15:40:11 | `submitUpdate` | 167.105 | [`5e58991d90…`](https://testnet.monadvision.com/tx/0x5e58991d90018ee917f990740772d3c58ef09bc364990432e45416d4fec8945c) |
| 89510966 | 15:40:16 | `submitUpdate` | 167.105 | [`6b078784ba…`](https://testnet.monadvision.com/tx/0x6b078784ba52e3d1628f5fee5bfd974dc462c57dd8748370d86cb4b9bd96418c) |
| 89510984 | 15:40:21 | `submitUpdate` | 167.105 | [`34ed2f089a…`](https://testnet.monadvision.com/tx/0x34ed2f089a9a37396faa3481b687a92fa318d9df9d711098b36f01985806266a) |
| 89510996 | 15:40:25 | `finalizeRound` | 453.162 | [`052bf3b44c…`](https://testnet.monadvision.com/tx/0x052bf3b44cbaf811fa567a3554e1315b86a5e29b5a0a4960d9147a87b4c224a1) |
| 89511019 | 15:40:32 | `submitUpdate` | 167.105 | [`35eebf9ee4…`](https://testnet.monadvision.com/tx/0x35eebf9ee42512dd60ccf1bf89a200c52a9b2072fa4d9164a9cd6e4f79ab72c0) |
| 89511025 | 15:40:33 | `submitUpdate` | 167.105 | [`f023adbd16…`](https://testnet.monadvision.com/tx/0xf023adbd16f05073456352192fc8d5b2bc915ab329badbc9c1a0adfb87d67425) |
| 89511032 | 15:40:35 | `finalizeRound` | 374.253 | [`5f03ac4d26…`](https://testnet.monadvision.com/tx/0x5f03ac4d26b9e62ccbe6e9c623c54405f5bbc1fb1f406711d1e3305b8c10299f) |
| 89511057 | 15:40:43 | `submitUpdate` | 167.105 | [`5b61246183…`](https://testnet.monadvision.com/tx/0x5b61246183992d73ddb27d2de5af47ad75d923bb9f8dbbc37d05205bdad5bc30) |
| 89511058 | 15:40:43 | `submitUpdate` | 167.105 | [`65f66ad1c7…`](https://testnet.monadvision.com/tx/0x65f66ad1c79e515bc84401773d34a14b14e6d8a0597c146a834fdede7c92138f) |
| 89511072 | 15:40:48 | `finalizeRound` | 374.283 | [`ce2bc17cf1…`](https://testnet.monadvision.com/tx/0xce2bc17cf152b5ef52971f97ddffb3af28702e90e4f10c07b266d06e1b1cfc56) |
| 89511099 | 15:40:56 | `submitUpdate` | 167.105 | [`7466e14cd6…`](https://testnet.monadvision.com/tx/0x7466e14cd6655ab65cf6905a813da0a2dbd52dccb64cf1b6a0b8b9036df4deae) |
| 89511101 | 15:40:56 | `submitUpdate` | 167.105 | [`75213dd79e…`](https://testnet.monadvision.com/tx/0x75213dd79ea0a7eabc0d0dd50c4353bf31cd9a2677eea2e27d0fe1689b8dc60b) |
| 89511113 | 15:41:00 | `finalizeRound` | 374.268 | [`da45459ed0…`](https://testnet.monadvision.com/tx/0xda45459ed0b0fe61ae28bf7f8f5e496918c56181f32b6a2fc66e26f3cbd85bad) |
| 89511137 | 15:41:07 | `submitUpdate` | 167.105 | [`0b15720e69…`](https://testnet.monadvision.com/tx/0x0b15720e69be984e26fbe845c1381d07f97ad7174403a75d771d6616fc43c351) |
| 89511145 | 15:41:10 | `submitUpdate` | 167.105 | [`1717d6473d…`](https://testnet.monadvision.com/tx/0x1717d6473dd880f66a820229113ca1a87d27e603f70c29a67160da5db360e599) |
| 89511159 | 15:41:14 | `finalizeRound` | 374.298 | [`7a85b608ca…`](https://testnet.monadvision.com/tx/0x7a85b608ca182ec3858dc60fef8129165e7d3011a683d0611ace6da833b810c9) |
| 89511182 | 15:41:21 | `submitUpdate` | 167.105 | [`f381b645a7…`](https://testnet.monadvision.com/tx/0xf381b645a7d5011b27406d200c63e6b5cd463f7abf5bb514c815dc2f2aa9f991) |
| 89511186 | 15:41:22 | `submitUpdate` | 167.105 | [`25386ee60c…`](https://testnet.monadvision.com/tx/0x25386ee60c233a643a5d72496c66ef348b520f21fdb2fa07af9bac2e02b2363c) |
| 89511200 | 15:41:26 | `finalizeRound` | 374.268 | [`6c4b321a8b…`](https://testnet.monadvision.com/tx/0x6c4b321a8b4c49afbb8ed1c2f97ebb859cd78f1587887997f7f187bbb7c89fbd) |
| 89511227 | 15:41:34 | `submitUpdate` | 167.105 | [`083ba73708…`](https://testnet.monadvision.com/tx/0x083ba7370885f58a95b6617df8023779ca5cadc8c759951fca8f08310dffecc7) |
| 89511227 | 15:41:34 | `submitUpdate` | 167.105 | [`22a897e285…`](https://testnet.monadvision.com/tx/0x22a897e2850a9a86923a7987d57cf6df6ea4bd617a8f4bbd6c1f23f4755bddaa) |
| 89511240 | 15:41:38 | `finalizeRound` | 374.283 | [`57d43a2456…`](https://testnet.monadvision.com/tx/0x57d43a24568dcf72ba471a6a117568ab23a500a39ade8f70ba29ed24fdd48a68) |
| 89511265 | 15:41:46 | `submitUpdate` | 167.105 | [`a273759abd…`](https://testnet.monadvision.com/tx/0xa273759abd8106b1ffc6c8afe51122d3c00e57952d0a2c5eccc879388853c1da) |
| 89511269 | 15:41:47 | `submitUpdate` | 167.105 | [`bc758e0f6d…`](https://testnet.monadvision.com/tx/0xbc758e0f6decc9699c18db4cc754a9a1fdbed86949f2ec329315f562ff4aefa4) |
| 89511279 | 15:41:50 | `finalizeRound` | 438.158 | [`885f4498fa…`](https://testnet.monadvision.com/tx/0x885f4498fab92ce4b80aac8980cfa5ba072e50418ed7caabdfc44c2092ccc67e) |
| 89511286 | 15:41:52 | `withdraw` | 52.368 | [`213b940df0…`](https://testnet.monadvision.com/tx/0x213b940df05542550c8f5221ac4abe46d459026f7318a6bdc91012c959e74f91) |
| 89511287 | 15:41:52 | `withdraw` | 52.368 | [`29dec758f5…`](https://testnet.monadvision.com/tx/0x29dec758f547039c1967864cb8f6279f9e8cedb268f74ea02908c80adfc4ebef) |
| 89511287 | 15:41:52 | `withdraw` | 52.368 | [`ac8dd8742f…`](https://testnet.monadvision.com/tx/0xac8dd8742f937c7b7312d89a8dd39bdc54677eb15dfa7e9649f003d0fd0e9a24) |
| 89511328 | 15:42:05 | `revealValSet` | 76.808 | [`1d4084a202…`](https://testnet.monadvision.com/tx/0x1d4084a202ab808977b7fbd1a1616f9c1eb21bc3076d74b66d6600a524026129) |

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

Her katılım, her güncelleme ve her tur kapanışı ayrı bir işlem. Finalde 8 turluk iş **34 işlemle** kapandı: tur başına ortalama **12,8 sn**, bunun 4–5 sn'si eğitim.
Her işlem yaklaşık **1 sn** içinde onaylandı ve bütün iş **~0,71 MON** gas tuttu (testnet MON'u). Bu hız sayesinde koordinasyon eğitimi bekletmiyor: doğrulayıcı güncellemeleri okuyor, hash ve loss zincire yazılıyor,
hileli güncelleme aynı turda slash'leniyor (iş #1, blok `89491659`, `Slashed` olayı, 0,02 MON yandı; finalde de aynı: iş #4 tur 1). İş veren kaçarsa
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
- Duman testinin onay süresi (0,82 sn) Bertan'ın log'larından alındı. Prova ve finaldeki (1,01 ve 0,96 sn) B makinesinin log'larından ve depodadır (`gunluk/2026-12-19/loglar/`); A ve C log'ları sayıya dahil değil.
- **W1'in yerel loss'ları provayla birebir aynı** (2,338, 2,058, 1,879…). Neden: eğitim tohumu `sha256(tur:adres)` ile türetiliyor (`node/worker.py`), aynı tur ve adres için eğitim deterministik. Bu bir hata değil, tekrarlanabilirlik.
- Final onay örnekleri yalnızca B makinesine ait (12 tx); 34 işlemin tamamının ortalaması değil.

## Yenileme (koşulardan sonra)

```bash
cd ~/Masaüstü/hack-agu && . .venv/bin/activate
python scripts/zincir_olc.py            # "OLC" işaretleri arasını yeniden yazar
python scripts/zincir_olc.py --print    # yalnızca ekrana bas
git add docs/zincir.md scripts/zincir_olc.py && git commit -m "G-?? s: zincir metrikleri güncellendi" && git push
```

Betik halka açık RPC'lerde 429 alırsa kendiliğinden bekleyip yedek uca geçer; yine de olmazsa 30 sn sonra yeniden dene.
Sonra `docs/pitch.md` ve `docs/video.md`'deki `[SABRİ: …]` yer tutucuları bu dosyadan doldurulur.
