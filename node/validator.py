"""Doğrulayıcı / iş veren düğümü (dizüstü A).

Yeterli worker katılınca başlangıç modelini yükleyip işi başlatır. Her turda gelen
güncellemeleri indirir (sha256 doğrulanır), yalnızca kendisinde duran doğrulama setinde
ölçer, kabul edilenlerin ortalamasını alır (FedAvg) ve kararı zincire yazar.

  python node/validator.py --min-workers 3
  python node/validator.py --abandon-at 3    # demo: 3. turda "kaçar", worker'lar claimTimeout çağırır
"""
import argparse
import os
import pathlib
import time

import ml
from blob import BlobCorrupt, BlobMissing, BlobStore
from chain import Chain
from common import DATA, addr_short, job_id, milli, mon, short


class ValidatorNode:
    def __init__(self, chain, blobs, job, min_workers=2, tol=ml.TOLERANCE, abandon_at=0,
                 train_path=DATA / "train.txt", val_path=DATA / "val.txt", slash_margin=ml.SLASH_MARGIN):
        self.ch, self.blobs, self.job = chain, blobs, job
        self.min_workers, self.tol, self.slash_margin, self.abandon_at = min_workers, tol, slash_margin, abandon_at
        self.vocab = ml.Vocab(pathlib.Path(train_path).read_text(encoding="utf-8"))
        self.val = self.vocab.encode(pathlib.Path(val_path).read_text(encoding="utf-8"))
        if len(self.val) < 4 * ml.CFG["block"]:
            raise SystemExit("data/val.txt çok kısa")
        self._last = None
        self._active_cache_key = None
        self._cached_active = None
        self._clock_round = None
        self._clock_offset = 0.0
        self._rpc_logged = False

    def log(self, msg):
        print(f"[doğrulayıcı] {msg}", flush=True)

    def note(self, msg):
        if msg != self._last:
            self.log(msg)
            self._last = msg

    def _finish(self):
        if not self._rpc_logged:
            self.ch.log_rpc_summary("doğrulayıcı")
            self._rpc_logged = True
        return "done"

    def _past_deadline(self, rnd, deadline):
        if not self.ch.is_http:
            return self.ch.now() > deadline
        if self._clock_round != rnd:
            chain_now = self.ch.now()
            self._clock_offset = chain_now - time.time()
            self._clock_round = rnd
            return chain_now > deadline
        if time.time() + self._clock_offset < deadline - 3:
            return False
        chain_now = self.ch.now()
        self._clock_offset = chain_now - time.time()
        return chain_now > deadline

    def tick(self):
        j = self.ch.job(self.job)
        if j["requester"] != self.ch.me:
            raise SystemExit("Bu anahtar bu işin iş vereni değil")

        if j["status"] == "Open":
            self._active_cache_key = None
            self._cached_active = None
            self._clock_round = None
            workers = self.ch.workers(self.job)
            if len(workers) < self.min_workers:
                self.note(f"{len(workers)}/{self.min_workers} worker katıldı, bekleniyor")
                return "waiting"
            model = ml.new_model(len(self.vocab), seed=0)
            h = self.blobs.put(ml.to_bytes(model))
            self.log(f"{len(workers)} worker hazır. Başlangıç modeli {short(h)}: "
                     f"{ml.n_params(model):,} parametre, val loss {ml.evaluate(model, self.val):.3f}")
            self.ch.start_job(self.job, h)
            return "started"

        if j["status"] != "Running":
            self._active_cache_key = None
            self._cached_active = None
            self._clock_round = None
            self.log(f"iş kapandı ({j['status']}); final model {short(j['finalModelHash'])}; "
                     f"{self.ch.tx_count} tx, ortalama onay {self.ch.tx_seconds / max(1, self.ch.tx_count):.2f} sn")
            bal = self.ch.balance()
            if bal:
                self.log(f"teminat iadesi çekiliyor: {mon(bal)} MON")
                self.ch.withdraw()
            return self._finish()

        rnd = j["currentRound"]
        if self.abandon_at and rnd >= self.abandon_at:
            self.log(f"DEMO: iş veren {rnd}. turda kaçıyor. Süre + 60 sn sonra herkes "
                     f"`python node/cli.py claim-timeout` çağırabilir")
            return self._finish()
        cache_key = (j["status"], rnd)
        if self._cached_active is None or self._active_cache_key != cache_key:
            self._cached_active = [w for w in self.ch.workers(self.job) if w["status"] == "Active"]
            self._active_cache_key = cache_key
        active = self._cached_active
        subs = [s for s in self.ch.submissions(self.job, rnd) if s["status"] == "Submitted"]
        if len(subs) < len(active) and not self._past_deadline(rnd, j["roundDeadline"]):
            self.note(f"tur {rnd}: {len(subs)}/{len(active)} güncelleme geldi")
            return "waiting"
        return self.finalize(rnd, subs)

    def finalize(self, rnd, subs):
        vocab_size = len(self.vocab)
        base = ml.from_bytes(self.blobs.get(self.ch.rounds(self.job)[rnd - 1]["globalHash"]), vocab_size)
        base_val = ml.evaluate(base, self.val)
        self.log(f"tur {rnd}: {len(subs)} güncelleme doğrulanıyor (tur başı val loss {base_val:.3f})")
        accepted, rejected, good = [], [], []
        unrewarded = 0
        labels = {ml.ACCEPT: "KABUL   ", ml.UNREWARDED: "ÖDÜLSÜZ ", ml.SLASH: "RET     "}
        for s in subs:
            model = None
            try:
                data = self.blobs.get(s["updateHash"])
            except (BlobMissing, BlobCorrupt) as e:
                decision, why = ml.SLASH, f"dosya doğrulanamadı ({e})"
            else:
                try:
                    model = ml.from_bytes(data, vocab_size)
                    if ml.has_nonfinite_params(model):
                        decision, why = ml.SLASH, "geçersiz model (NaN/sonsuz ağırlık)"
                    else:
                        decision, why = ml.judge(
                            base_val, ml.evaluate(model, self.val), ml.max_delta(model, base),
                            self.tol, self.slash_margin,
                        )
                except Exception as e:  # bozuk/uyumsuz model dosyası
                    decision, why = ml.SLASH, f"geçersiz model dosyası ({type(e).__name__})"
            if decision == ml.ACCEPT:
                accepted.append(s["address"])
                good.append(model)
            elif decision == ml.SLASH:
                rejected.append(s["address"])
            else:
                unrewarded += 1
            self.log(f"   {labels[decision]} {addr_short(s['address'])}  "
                     f"iddia edilen loss {s['trainLoss'] / 1000:.3f} · {why}")

        new = ml.fedavg(good) if good else base
        new_val = ml.evaluate(new, self.val)
        text = ml.sample(new, self.vocab, seed=rnd)
        new_hash = self.blobs.put(ml.to_bytes(new))
        self.ch.finalize_round(self.job, rnd, accepted, rejected, new_hash, milli(new_val), text)
        counts = f"{len(accepted)} kabul, {unrewarded} ödülsüz, {len(rejected)} ret" if unrewarded else \
                 f"{len(accepted)} kabul, {len(rejected)} ret"
        self.log(f"tur {rnd} kapandı: val {base_val:.3f} → {new_val:.3f} · "
                 f"{counts} · örnek: {text[:70]}")
        return "finalized"


def main():
    ap = argparse.ArgumentParser(description="Imece doğrulayıcı / iş veren düğümü")
    ap.add_argument("--key-env", default="PRIVATE_KEY", help="iş verenin özel anahtarını tutan ortam değişkeni")
    ap.add_argument("--job", type=int, help="iş numarası (varsayılan: JOB_ID ya da shared/deployment.json)")
    ap.add_argument("--min-workers", type=int, default=int(os.environ.get("MIN_WORKERS") or 2))
    ap.add_argument("--tol", type=float, default=ml.TOLERANCE, help="val loss artış toleransı")
    ap.add_argument("--slash-margin", type=float, default=ml.SLASH_MARGIN, help="val loss artış slash sınırı")
    ap.add_argument("--abandon-at", type=int, default=0, help="demo: bu turda kaç (0 = kapalı)")
    ap.add_argument("--poll", type=float, default=float(os.environ.get("POLL_SECONDS") or 1.5),
                    help="zinciri okuma aralığı (sn)")
    a = ap.parse_args()

    node = ValidatorNode(Chain(a.key_env), BlobStore(), job_id(a.job), a.min_workers, a.tol, a.abandon_at,
                         slash_margin=a.slash_margin)
    node.log(f"başladı: iş #{node.job}, en az {a.min_workers} worker, tolerans {a.tol}, slash sınırı {a.slash_margin}")
    try:
        while True:
            try:
                state = node.tick()
            except KeyboardInterrupt:
                raise
            except Exception as e:  # ağ/RPC hatasında karar verme, tekrar dene
                node.log(f"hata: {e}; 3 sn sonra tekrar")
                state = "error"
                time.sleep(3)
            if state == "done":
                break
            if state == "waiting":
                time.sleep(a.poll)
    finally:
        if not node._rpc_logged:
            node.ch.log_rpc_summary("doğrulayıcı")
            node._rpc_logged = True


if __name__ == "__main__":
    main()
