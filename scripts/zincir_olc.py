#!/usr/bin/env python3
"""Imece kontratının zincirdeki işlemlerinden gas, ücret ve süre sayılarını çıkarır;
docs/zincir.md içindeki <!-- OLC:BASLA --> ... <!-- OLC:BITIS --> arasını yeniden yazar.

Kullanım (repo kökünden, venv açık):
  python scripts/zincir_olc.py                    # docs/zincir.md'yi günceller
  python scripts/zincir_olc.py --print            # dosyaya yazmadan ekrana basar
  python scripts/zincir_olc.py --from-block N     # N'den sonraki işlere bak (varsayılan: deploy bloğu)
Kontrat adresi shared/deployment.json'dan, RPC'ler yedekli listeden gelir (halka açık RPC 429 verebilir).
"""
import argparse, json, re, sys, time
from collections import defaultdict
from pathlib import Path
from web3 import Web3

ROOT = Path(__file__).resolve().parent.parent
DEPLOY_BLOCK = 89487796
RPCS = ["https://monad-testnet.drpc.org", "https://rpc.ankr.com/monad_testnet", "https://10143.rpc.thirdweb.com"]
BASLA, BITIS = "<!-- OLC:BASLA -->", "<!-- OLC:BITIS -->"


def call(fn, tries=14):
    for i in range(tries):
        try:
            return fn(Web3(Web3.HTTPProvider(RPCS[i % len(RPCS)], request_kwargs={"timeout": 15})))
        except Exception:
            time.sleep(1.5)
    raise SystemExit("RPC'ler cevap vermedi (429?). Biraz bekleyip yeniden dene.")


def fmt_mon(wei):
    return f"{wei / 1e18:.5f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-block", type=int, default=DEPLOY_BLOCK)
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()

    addr = Web3.to_checksum_address(json.loads((ROOT / "shared/deployment.json").read_text())["contract"])
    abi = json.loads((ROOT / "shared/abi.json").read_text())
    fsel, esel = {}, {}
    for e in abi:
        sig = f'{e["name"]}({",".join(i["type"] for i in e["inputs"])})'
        if e["type"] == "function":
            fsel[Web3.keccak(text=sig)[:4].hex().removeprefix("0x")] = e["name"]
        elif e["type"] == "event":
            esel[Web3.keccak(text=sig).hex().removeprefix("0x")] = e["name"]

    head = call(lambda w: w.eth.block_number)
    logs, lo = [], a.from_block
    while lo <= head:
        hi = min(lo + 99, head)
        logs += call(lambda w: w.eth.get_logs({"address": addr, "fromBlock": lo, "toBlock": hi}))
        lo = hi + 1

    events = defaultdict(int)
    for l in logs:
        events[esel.get(l["topics"][0].hex().removeprefix("0x"), "?")] += 1
    hashes = sorted({l["transactionHash"] for l in logs}, key=lambda h: 0)

    rows = []
    for h in hashes:
        t = call(lambda w: w.eth.get_transaction(h))
        r = call(lambda w: w.eth.get_transaction_receipt(h))
        b = call(lambda w: w.eth.get_block(r["blockNumber"]))
        rows.append(dict(
            hash=h.hex(), block=r["blockNumber"], ts=b["timestamp"],
            fn=fsel.get(t["input"].hex().removeprefix("0x")[:8], "?"), ok=r["status"] == 1,
            limit=t["gas"], used=r["gasUsed"], price=r["effectiveGasPrice"],
        ))
    rows.sort(key=lambda x: (x["block"], x["hash"]))
    if not rows:
        sys.exit("Bu aralıkta işlem yok.")

    # iş sınırları: her createJob yeni bir iş açar
    jobs, cur = [], None
    for x in rows:
        if x["fn"] == "createJob":
            cur = []; jobs.append(cur)
        if cur is not None:
            cur.append(x)

    def fee(x):  # Monad ücreti gas limit * fiyat üzerinden keser
        return x["limit"] * x["price"]

    out = []
    out.append(f"_Son ölçüm: blok {head}, {len(rows)} işlem, {len(jobs)} iş; kontrat `{addr}`. "
               f"Betik: `python scripts/zincir_olc.py`._\n")

    tot_fee = sum(fee(x) for x in rows); tot_used = sum(x["used"] for x in rows)
    span = rows[-1]["block"] - rows[0]["block"]; secs = rows[-1]["ts"] - rows[0]["ts"]
    out.append("### Özet\n")
    out.append("| | Değer |\n|---|---|")
    out.append(f"| Toplam işlem | **{len(rows)}** ({sum(1 for x in rows if not x['ok'])} başarısız) |")
    out.append(f"| Toplam gas (kullanılan) | {tot_used:,} |".replace(",", "."))
    out.append(f"| Toplam ücret | **{fmt_mon(tot_fee)} MON** (gas limit × fiyat) |")
    out.append(f"| Ort. işlem ücreti | {fmt_mon(tot_fee // len(rows))} MON |")
    out.append(f"| Gas fiyatı | {rows[0]['price'] / 1e9:.0f} gwei |")
    if secs > 0 and span > 0:
        out.append(f"| Ortalama blok aralığı (ölçüm penceresi) | ~{secs / span:.2f} sn ({span} blok / {secs} sn; zaman damgası saniye çözünürlüklü) |")
    for k in ("Slashed", "RoundFinalized", "JobClosed", "Withdrawn"):
        if events.get(k):
            out.append(f"| `{k}` olayı | {events[k]} |")
    out.append("")

    out.append("### İşlev başına gas ve ücret\n")
    agg = defaultdict(list)
    for x in rows:
        agg[x["fn"]].append(x)
    out.append("| İşlev | Adet | Gas limit (ort.) | Kullanılan gas (ort.) | Ücret / işlem |\n|---|---|---|---|---|")
    for fn, xs in sorted(agg.items(), key=lambda kv: -len(kv[1])):
        out.append(f"| `{fn}` | {len(xs)} | {sum(x['limit'] for x in xs) // len(xs):,} | "
                   f"{sum(x['used'] for x in xs) // len(xs):,} | {fmt_mon(sum(fee(x) for x in xs) // len(xs))} MON |".replace(",", "."))
    if all(x["limit"] == x["used"] for x in rows):
        out.append("\n> Bu işlemlerde gas limiti kullanılan gas'a eşit (düğümler limiti tahminden veriyor), bu yüzden limit ile kullanım farkı yok. "
                   "Monad ücreti **limit** üzerinden kestiği için ücret ile kullanılan gas aynı çıkıyor.")
    out.append("")

    for n, j in enumerate(jobs, 1):
        t0, t1 = j[0], j[-1]
        out.append(f"### İş #{n} (blok {t0['block']}–{t1['block']})\n")
        cnt = defaultdict(int)
        for x in j:
            cnt[x["fn"]] += 1
        out.append(f"- **{len(j)} işlem**: " + ", ".join(f"{v}× `{k}`" for k, v in cnt.items()))
        out.append(f"- Ücret: **{fmt_mon(sum(fee(x) for x in j))} MON**; ilk işlemden sonuncuya {t1['ts'] - t0['ts']} sn")
        # tur süreleri: startJob/finalizeRound zaman damgaları
        marks = [x for x in j if x["fn"] in ("startJob", "finalizeRound")]
        durs = [marks[i]["ts"] - marks[i - 1]["ts"] for i in range(1, len(marks)) if marks[i]["fn"] == "finalizeRound"]
        if durs:
            out.append(f"- **Tur süreleri** (başlatma/önceki kapanıştan `finalizeRound`a, eğitim dahil): "
                       + ", ".join(f"{d} sn" for d in durs) + f" (ort. {sum(durs) / len(durs):.1f} sn)")
        out.append("")
        out.append("| Blok | Zaman (UTC+3) | İşlev | Gas | Tx |\n|---|---|---|---|---|")
        for x in j:
            tm = time.strftime("%H:%M:%S", time.gmtime(x["ts"] + 3 * 3600))
            out.append(f"| {x['block']} | {tm} | `{x['fn']}`{'' if x['ok'] else ' ✗'} | {x['used']:,} | "
                       f"[`{x['hash'][:10]}…`](https://testnet.monadvision.com/tx/0x{x['hash'].removeprefix('0x')}) |".replace(",", "."))
        out.append("")

    block = "\n".join(out)
    if a.print:
        print(block); return
    p = ROOT / "docs" / "zincir.md"
    s = p.read_text()
    assert BASLA in s and BITIS in s, "docs/zincir.md içinde OLC işaretleri yok"
    s = re.sub(re.escape(BASLA) + r".*?" + re.escape(BITIS), BASLA + "\n" + block + "\n" + BITIS, s, flags=re.S)
    p.write_text(s)
    print(f"docs/zincir.md güncellendi: {len(rows)} işlem, {len(jobs)} iş, toplam {fmt_mon(tot_fee)} MON")


if __name__ == "__main__":
    main()
