"""Zincirsiz simülasyon: 2 dürüst worker + 1 hileci + 1 tembel, birkaç tur.

Model, doğrulama ve FedAvg mantığını zincir ve ağ olmadan dener (B'nin ilk dönüm noktası).

  python node/simulate.py --rounds 4 --steps 100
"""
import argparse
import time

import ml
from common import DATA


def main():
    ap = argparse.ArgumentParser(description="Zincirsiz eğitim simülasyonu")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--steps", type=int, default=100)
    a = ap.parse_args()

    text = (DATA / "train.txt").read_text(encoding="utf-8")
    vocab = ml.Vocab(text)
    data, val = vocab.encode(text), vocab.encode((DATA / "val.txt").read_text(encoding="utf-8"))
    roles = ["honest", "honest", "cheat", "lazy"]
    model = ml.new_model(len(vocab), seed=0)
    print(f"model {ml.CFG}, {ml.n_params(model):,} parametre, sözlük {len(vocab)} karakter")

    for rnd in range(1, a.rounds + 1):
        base_val = ml.evaluate(model, val)
        good, t0 = [], time.time()
        for i, role in enumerate(roles):
            m = ml.from_bytes(ml.to_bytes(model), len(vocab))
            seed = 1000 * rnd + i
            if role == "honest":
                ml.train_local(m, ml.shard(data, i, len(roles)), steps=a.steps, seed=seed)
            elif role == "cheat":
                ml.add_noise(m, std=0.3, seed=seed)
            else:
                ml.add_noise(m, std=1e-7, seed=seed)
            ok, why = ml.judge(base_val, ml.evaluate(m, val), ml.max_delta(m, model))
            print(f"  tur {rnd} {role:<6} {'KABUL' if ok else 'RET  '} {why}")
            if ok:
                good.append(m)
        model = ml.fedavg(good) if good else model
        print(f"tur {rnd}: val {base_val:.3f} → {ml.evaluate(model, val):.3f} ({time.time() - t0:.1f} sn) · "
              f"{ml.sample(model, vocab, seed=rnd)[:90]}")


if __name__ == "__main__":
    main()
