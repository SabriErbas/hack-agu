"""Yerel uçtan uca test: bellek içi EVM (eth-tester) + yerel blob klasörü.

Gerçek WorkerNode ve ValidatorNode kodunu testnet'e ve MON'a ihtiyaç duymadan çalıştırır:
2 dürüst worker + 1 hileci ile 3 turluk bir iş, ardından iş verenin kaçtığı ikinci bir iş.
Gerekir: pip install "web3[tester]>=7,<8"

  python node/e2e_local.py
"""
import os
import pathlib
import tempfile

from web3 import EthereumTesterProvider, Web3

import ml
from blob import BlobStore
from chain import Chain, load_abi
from common import SHARED, milli, sha256_hex
from validator import ValidatorNode
from worker import WorkerNode

PROVERBS = [
    "Damlaya damlaya göl olur.", "Bir elin nesi var, iki elin sesi var.", "Birlikten kuvvet doğar.",
    "Komşu komşunun külüne muhtaçtır.", "Az olsun, öz olsun.", "Sakla samanı, gelir zamanı.",
    "Ağaç yaşken eğilir.", "Bugünün işini yarına bırakma.", "Emek olmadan yemek olmaz.",
    "İşleyen demir pas tutmaz.", "Erciyes'in karı erimez, Kayseri'nin pastırması bitmez.",
]


def check_judge_policy():
    """ml.judge üç yönlü politika ve NaN/Inf ağırlık birim kontrolleri."""
    assert ml.judge(3.0, 2.5, 0.05, tol=0.3, slash_margin=1.0)[0] == ml.ACCEPT
    assert ml.judge(3.0, 3.3, 0.05, tol=0.3, slash_margin=1.0)[0] == ml.ACCEPT
    assert ml.judge(3.0, 3.5, 0.05, tol=0.3, slash_margin=1.0)[0] == ml.UNREWARDED
    assert ml.judge(3.0, 4.0, 0.05, tol=0.3, slash_margin=1.0)[0] == ml.UNREWARDED
    assert ml.judge(3.0, 4.01, 0.05, tol=0.3, slash_margin=1.0)[0] == ml.SLASH
    assert ml.judge(3.0, 7.0, 0.5, tol=0.3, slash_margin=1.0)[0] == ml.SLASH
    assert ml.judge(3.0, 3.0, 1e-7, tol=0.3, slash_margin=1.0)[0] == ml.SLASH
    assert ml.judge(3.0, 2.0, 0.0, tol=0.3, slash_margin=1.0)[0] == ml.SLASH
    for bad in (float("nan"), float("inf"), float("-inf")):
        assert ml.judge(3.0, bad, 0.05)[0] == ml.SLASH
        assert ml.judge(3.0, 2.5, bad)[0] == ml.SLASH

    clean = ml.new_model(16, seed=0)
    assert not ml.has_nonfinite_params(clean)
    nan_model = ml.from_bytes(ml.to_bytes(clean), 16)
    nan_model.head.weight.data[0, 0] = float("nan")
    assert ml.has_nonfinite_params(nan_model)
    assert ml.judge(3.0, 2.5, ml.max_delta(nan_model, clean))[0] == ml.SLASH
    inf_model = ml.from_bytes(ml.to_bytes(clean), 16)
    inf_model.head.weight.data[0, 0] = float("inf")
    assert ml.has_nonfinite_params(inf_model)
    print("POLİTİKA BİRİM OK: kabul / ödülsüz / slash / tembel / NaN-Inf")


def make_middle_band_model(base, val, base_val, tol, slash_margin):
    """Val loss'u kesinlikle (base_val + tol, base_val + slash_margin] aralığında olan model üretir."""
    target_lo, target_hi = base_val + tol + 0.05, base_val + slash_margin - 0.05
    lo, hi = 0.0, 0.3
    for _ in range(16):
        mid = (lo + hi) / 2
        cand = ml.from_bytes(ml.to_bytes(base), base.vocab_size)
        ml.add_noise(cand, std=mid, seed=42)
        v = ml.evaluate(cand, val)
        if target_lo <= v <= target_hi:
            return cand, v
        if v < target_lo:
            lo = mid
        else:
            hi = mid
    raise AssertionError(f"orta bant model üretilemedi (base_val={base_val:.3f})")


def main():
    check_judge_policy()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="imece-e2e-"))
    lines = [PROVERBS[(i * 7) % len(PROVERBS)] for i in range(1500)]
    (tmp / "train.txt").write_text("\n".join(lines[:1300]) + "\n", encoding="utf-8")
    (tmp / "val.txt").write_text("\n".join(lines[1300:]) + "\n", encoding="utf-8")
    paths = dict(train_path=tmp / "train.txt")

    w3 = Web3(EthereumTesterProvider())
    tester = w3.provider.ethereum_tester
    for name, key in zip(["REQ", "W1", "W2", "CHEAT", "ANYONE"], tester.backend.account_keys):
        os.environ[f"E2E_{name}_KEY"] = key.to_hex()

    bytecode = (SHARED / "Imece.bin").read_text().strip()
    addr = Chain("E2E_REQ_KEY", w3=w3, need_contract=False).deploy(load_abi(), bytecode)
    req = Chain("E2E_REQ_KEY", w3=w3, address=addr)
    blobs = BlobStore("file://" + str(tmp / "blobs"))
    eth = Web3.to_wei

    def new_job(rounds, duration):
        return req.create_job("e2e", sha256_hex((tmp / "train.txt").read_bytes()), "11" * 32, rounds, duration,
                              eth("0.05", "ether"), eth("0.1", "ether"), eth("0.2", "ether"))

    # ---------------------------------------------------------------- 1) normal iş, hileci yakalanır
    jid = new_job(rounds=3, duration=600)
    workers = [WorkerNode(Chain(f"E2E_{n}_KEY", w3=w3, address=addr), blobs, jid, steps=40, mode=m, **paths)
               for n, m in (("W1", "honest"), ("W2", "honest"), ("CHEAT", "cheat"))]
    validator = ValidatorNode(req, blobs, jid, min_workers=3, val_path=tmp / "val.txt", **paths)
    done = set()
    for _ in range(100):
        if validator.tick() == "done":
            done.add("validator")
        for w in workers:
            if w.tag not in done and w.tick() == "done":
                done.add(w.tag)
        if len(done) == 4:
            break
    j = req.job(jid)
    ws = {w["address"]: w for w in req.workers(jid)}
    honest = [workers[0].ch.me, workers[1].ch.me]
    cheat = workers[2].ch.me
    rounds = req.rounds(jid)
    assert j["status"] == "Finished", j["status"]
    assert ws[cheat]["status"] == "Slashed" and ws[cheat]["rejected"] == 1, ws[cheat]
    assert all(ws[h]["accepted"] == 3 and req.balance(h) == 0 for h in honest), "dürüst worker'lar ödülünü çekmeli"
    assert rounds[-1]["valLoss"] < rounds[0]["valLoss"], [r["valLoss"] for r in rounds]
    assert req.total_burned() == eth("0.1", "ether")
    print(f"\nİŞ 1 OK: val loss {[r['valLoss'] / 1000 for r in rounds]} · hileci slash'lendi · ödüller çekildi\n")

    # ---------------------------------------------------------------- 2) iş veren kaçar, claimTimeout
    jid2 = new_job(rounds=2, duration=30)
    w1 = Chain("E2E_W1_KEY", w3=w3, address=addr)
    w2 = Chain("E2E_W2_KEY", w3=w3, address=addr)
    w1.join_job(jid2)
    w2.join_job(jid2)
    req.start_job(jid2, "22" * 32)
    deadline = req.job(jid2)["roundDeadline"]
    tester.time_travel(deadline + 61)
    tester.mine_blocks(1)
    Chain("E2E_ANYONE_KEY", w3=w3, address=addr).claim_timeout(jid2)
    share = (2 * eth("0.05", "ether") + eth("0.2", "ether")) // 2
    assert req.job(jid2)["status"] == "Abandoned"
    assert w1.balance() == share + eth("0.1", "ether"), w1.balance()
    print("İŞ 2 OK: iş veren kaçtı, claimTimeout ile kalan ödül + teminat worker'lara geçti\n")

    # ---------------------------------------------------------------- 3) üç yönlü politika: ödülsüz yanmaz, hileci/NaN yanar
    jid3 = new_job(rounds=1, duration=600)
    mid_ch = Chain("E2E_W1_KEY", w3=w3, address=addr)
    nan_ch = Chain("E2E_W2_KEY", w3=w3, address=addr)
    ch3 = Chain("E2E_CHEAT_KEY", w3=w3, address=addr)
    mid_bal_before = req.balance(mid_ch.me)
    burned_before = req.total_burned()
    for c in (mid_ch, nan_ch, ch3):
        c.join_job(jid3)

    val3 = ValidatorNode(req, blobs, jid3, min_workers=3, tol=0.3, slash_margin=1.0,
                         val_path=tmp / "val.txt", **paths)
    assert val3.tick() == "started"
    base_hash = req.rounds(jid3)[0]["globalHash"]
    base_model = ml.from_bytes(blobs.get(base_hash), len(val3.vocab))
    base_val = ml.evaluate(base_model, val3.val)

    # Orta bant (base + tol < val <= base + slash_margin): ödülsüz kalmalı, teminatı yanmamalı
    mid_model, mid_val = make_middle_band_model(base_model, val3.val, base_val, val3.tol, val3.slash_margin)
    assert base_val + val3.tol < mid_val <= base_val + val3.slash_margin
    mid_ch.submit_update(jid3, 1, blobs.put(ml.to_bytes(mid_model)), milli(mid_val))

    # NaN ağırlıklı model: her zaman slash'lenmeli
    nan_model = ml.from_bytes(ml.to_bytes(base_model), len(val3.vocab))
    nan_model.tok.weight.data[0, 0] = float("nan")
    nan_ch.submit_update(jid3, 1, blobs.put(ml.to_bytes(nan_model)), 1000)

    # Gürültülü hileci (val ≈ 7): slash'lenmeli
    cheat_model = ml.from_bytes(ml.to_bytes(base_model), len(val3.vocab))
    ml.add_noise(cheat_model, std=0.3, seed=666)
    ch3.submit_update(jid3, 1, blobs.put(ml.to_bytes(cheat_model)), 1000)

    assert val3.tick() == "finalized"
    assert req.job(jid3)["status"] == "Finished"
    ws3 = {w["address"]: w for w in req.workers(jid3)}
    subs3 = {s["address"]: s for s in req.submissions(jid3, 1)}
    assert ws3[mid_ch.me]["status"] == "Active", ws3[mid_ch.me]
    assert ws3[mid_ch.me]["accepted"] == 0 and ws3[mid_ch.me]["rejected"] == 0, ws3[mid_ch.me]
    assert ws3[mid_ch.me]["earned"] == 0, ws3[mid_ch.me]
    assert subs3[mid_ch.me]["status"] == "Submitted", subs3[mid_ch.me]
    assert req.balance(mid_ch.me) - mid_bal_before == eth("0.1", "ether"), "ödülsüz worker teminatını geri almalı"
    assert ws3[ch3.me]["status"] == "Slashed" and ws3[ch3.me]["rejected"] == 1, ws3[ch3.me]
    assert ws3[nan_ch.me]["status"] == "Slashed" and ws3[nan_ch.me]["rejected"] == 1, ws3[nan_ch.me]
    # 2 slash teminatı (0.2) + kabul olmadığı için yakılan tur bütçesi (0.05) = 0.25 MON; mid_ch teminatı yanmadı
    assert req.total_burned() - burned_before == eth("0.25", "ether"), req.total_burned() - burned_before
    print(f"İŞ 3 OK: orta bant (val {mid_val:.3f}) ÖDÜLSÜZ kaldı ve teminatı korundu · hileci ve NaN slash'lendi")
    print("\nE2E OK")


if __name__ == "__main__":
    main()
