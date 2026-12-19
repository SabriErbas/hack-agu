# web/

Dashboard (statik). İki yerde servis edilir:

- **Yerelde / blob deposuyla:** `node/blobstore.py` bu klasörü sunar ve `/config`, `/abi` uçlarını dinamik üretir (`.env`'den).
- **Vercel'de:** sunucu yok. `vercel.json` `/config` → `config.json`, `/abi` → `abi.json` yönlendirir.

Worker adları (isteğe bağlı): `web/names.json` dosyası `{"0xadres": "Ad"}` biçiminde ya da adres çubuğunda
`?names=0xabc:Ayşe,0xdef:Bertan`. Adresin başı yeter; ad yoksa W1, W2… görünür.

Vercel için elle güncellenecekler:
- `config.json`: kontrat deploy edilince `"contract"` ve `"jobId"` doldurulur. (Doldurmadan da `?contract=0x…&job=1` adres çubuğundan verilebilir.)
- `abi.json`: `shared/abi.json`'ın kopyasıdır. Kontrat değişince yeniden kopyala: `cp shared/abi.json web/abi.json`.
