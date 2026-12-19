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
    ap.add_argument("--tol", type=float, default=ml.TOLERANCE)
    ap.add_argument("--slash-margin", type=float, default=ml.SLASH_MARGIN)
    a = ap.parse_args()

    train_path, val_path = DATA / "train.txt", DATA / "val.txt"
    if not train_path.exists():
        raise SystemExit(f"{train_path} bulunamadı: önce `python node/prepare_data.py shakespeare` çalıştırın")
    text = train_path.read_text(encoding="utf-8")
    if val_path.exists():
        val_text = val_path.read_text(encoding="utf-8")
    else:
        print(f"not: {val_path} yok; simülasyon için train.txt'nin son %10'u doğrulama seti olarak ayrılıyor "
              f"(gerçek koşu için `python node/prepare_data.py shakespeare` çalıştırın)")
        cut = int(len(text) * 0.9)
        nl = text.rfind("\n", 0, cut)
        cut = nl if nl > 0 else cut
        text, val_text = text[:cut], text[cut:]

    vocab = ml.Vocab(text)
    data, val = vocab.encode(text), vocab.encode(val_text)
    if len(val) < 4 * ml.CFG["block"]:
        raise SystemExit("doğrulama verisi çok kısa")

    roles = ["honest", "honest", "cheat", "lazy"]
    labels = {ml.ACCEPT: "KABUL   ", ml.UNREWARDED: "ÖDÜLSÜZ ", ml.SLASH: "RET     "}
    model = ml.new_model(len(vocab), seed=0)
    init_val = ml.evaluate(model, val)
    print(f"model {ml.CFG}, {ml.n_params(model):,} parametre, sözlük {len(vocab)} karakter, "
          f"tolerans {a.tol}, slash sınırı {a.slash_margin}")

    honest_accepted = 0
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
            if ml.has_nonfinite_params(m):
                decision, why = ml.SLASH, "geçersiz model (NaN/sonsuz ağırlık)"
            else:
                decision, why = ml.judge(
                    base_val, ml.evaluate(m, val), ml.max_delta(m, model), a.tol, a.slash_margin
                )
            print(f"  tur {rnd} {role:<6} {labels[decision]} {why}")
            if role in ("cheat", "lazy"):
                assert decision == ml.SLASH, f"tur {rnd} {role} slash'lenmeliydi, karar: {decision} ({why})"
            else:
                assert decision != ml.SLASH, f"tur {rnd} dürüst worker slash'lendi: {why}"
                if decision == ml.ACCEPT:
                    honest_accepted += 1
            if decision == ml.ACCEPT:
                good.append(m)
        model = ml.fedavg(good) if good else model
        end_val = ml.evaluate(model, val)
        print(f"tur {rnd}: val {base_val:.3f} → {end_val:.3f} ({time.time() - t0:.1f} sn) · "
              f"{ml.sample(model, vocab, seed=rnd)[:90]}")

    assert honest_accepted > 0, "hiç dürüst güncelleme kabul edilmedi"
    final_val = ml.evaluate(model, val)
    assert final_val < init_val, f"val loss düşmedi: {init_val:.3f} → {final_val:.3f}"
    print(f"\nSİMÜLASYON OK: val loss {init_val:.3f} → {final_val:.3f} · hileci ve tembel her turda slash, "
          f"dürüst worker hiç yanmadı")


if __name__ == "__main__":
    main()
