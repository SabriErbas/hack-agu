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

from blob import BlobStore
from chain import Chain, load_abi
from common import SHARED, sha256_hex
from validator import ValidatorNode
from worker import WorkerNode

PROVERBS = [
    "Damlaya damlaya göl olur.", "Bir elin nesi var, iki elin sesi var.", "Birlikten kuvvet doğar.",
    "Komşu komşunun külüne muhtaçtır.", "Az olsun, öz olsun.", "Sakla samanı, gelir zamanı.",
    "Ağaç yaşken eğilir.", "Bugünün işini yarına bırakma.", "Emek olmadan yemek olmaz.",
    "İşleyen demir pas tutmaz.", "Erciyes'in karı erimez, Kayseri'nin pastırması bitmez.",
]


def main():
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
    print("İŞ 2 OK: iş veren kaçtı, claimTimeout ile kalan ödül + teminat worker'lara geçti")
    print("\nE2E OK")


if __name__ == "__main__":
    main()
