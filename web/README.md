# web/

Dashboard (statik). İki yerde servis edilir:

- **Yerelde / blob deposuyla:** `node/blobstore.py` bu klasörü sunar ve `/config`, `/abi` uçlarını dinamik üretir (`.env`'den).
- **Vercel'de:** sunucu yok. `vercel.json` `/config` → `config.json`, `/abi` → `abi.json` yönlendirir.

Vercel için elle güncellenecekler:
- `config.json`: kontrat deploy edilince `"contract"` ve `"jobId"` doldurulur. (Doldurmadan da `?contract=0x…&job=1` adres çubuğundan verilebilir.)
- `abi.json`: `shared/abi.json`'ın kopyasıdır. Kontrat değişince yeniden kopyala: `cp shared/abi.json web/abi.json`.
