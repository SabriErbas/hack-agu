"""Worker düğümü.

İş açıksa teminatla katılır. Her turda global modeli indirir, hash'ini zincirdekiyle
doğrular, kendi veri parçasında eğitir, güncellemeyi yükleyip hash + loss'u zincire yazar.
İş bitince kazancını otomatik çeker.

  python node/worker.py                                  # .env'deki PRIVATE_KEY ile
  python node/worker.py --key-env CHEATER_KEY --cheat    # demo: eğitmeden gürültü gönderen hileci
  python node/worker.py --progress-every 50              # her 50 adımda zincire canlı ilerleme
"""
import argparse
import hashlib
import os
import pathlib
import time

import ml
from blob import BlobStore
from chain import Chain
from common import DATA, addr_short, job_id, milli, mon, sha256_hex, short


class WorkerNode:
    def __init__(self, chain, blobs, job, steps=150, mode="honest", progress_every=0,
                 train_path=DATA / "train.txt", lr=2e-3):
        self.ch, self.blobs, self.job = chain, blobs, job
        self.steps, self.mode, self.progress_every, self.lr = steps, mode, progress_every, lr
        raw = pathlib.Path(train_path).read_bytes()
        self.data_hash = sha256_hex(raw)
        text = raw.decode("utf-8")
        self.vocab = ml.Vocab(text)
        self.data = self.vocab.encode(text)
        self.done_round = 0
        self.checked = False
        self.tag = f"{mode} {addr_short(chain.me)}"
        self._last = None
        self._cached_workers = None
        self._workers_cache_key = None
        self._open_wait_ticks = 0
        self._expired_round = 0
        self._pending_submission = None  # (rnd, update_hash, loss)
        self._rpc_logged = False

    def log(self, msg):
        print(f"[worker {self.tag}] {msg}", flush=True)

    def note(self, msg):
        """Bekleme mesajlarını yalnızca değiştiklerinde basar."""
        if msg != self._last:
            self.log(msg)
            self._last = msg

    def _finish(self):
        if not self._rpc_logged:
            self.ch.log_rpc_summary(f"worker {self.tag}")
            self._rpc_logged = True
        return "done"

    def _get_workers(self, j):
        status, rnd = j["status"], j["currentRound"]
        if status == "Running":
            key = (status, rnd)
            if self._cached_workers is None or self._workers_cache_key != key:
                self._cached_workers = self.ch.workers(self.job)
                self._workers_cache_key = key
            return self._cached_workers
        if status == "Open":
            key = ("Open", 0)
            if self._cached_workers is not None and self._workers_cache_key == key:
                already_joined = any(w["address"] == self.ch.me for w in self._cached_workers)
                if already_joined:
                    self._open_wait_ticks += 1
                    if self._open_wait_ticks % 3 != 0:
                        return self._cached_workers
            self._cached_workers = self.ch.workers(self.job)
            self._workers_cache_key = key
            return self._cached_workers
        self._cached_workers = self.ch.workers(self.job)
        self._workers_cache_key = (status, rnd)
        return self._cached_workers

    def tick(self):
        j = self.ch.job(self.job)
        if not self.checked:
            if j["datasetHash"] != self.data_hash:
                raise SystemExit("data/train.txt zincirdeki datasetHash ile uyuşmuyor: iş verenle aynı dosyayı kullanın")
            self.checked = True

        if j["status"] in ("Finished", "Abandoned"):
            self._expired_round = 0
            self._pending_submission = None
            bal = self.ch.balance()
            self.log(f"iş kapandı ({j['status']}); çekilebilir bakiye {mon(bal)} MON")
            if bal:
                self.ch.withdraw()
            return self._finish()

        workers = self._get_workers(j)
        mine = next((w for w in workers if w["address"] == self.ch.me), None)

        if j["status"] == "Open":
            self._expired_round = 0
            self._pending_submission = None
            if mine is None:
                self.log(f"işe katılıyorum, teminat {mon(j['workerStake'])} MON")
                # Önbelleği join öncesi temizle: RPC hatası olsa bile bir sonraki tick zinciri yeniden okur
                self._cached_workers = None
                self._workers_cache_key = None
                self._open_wait_ticks = 0
                self.ch.join_job(self.job, stake=j["workerStake"])
            else:
                self.note(f"katıldım; iş verenin başlatması bekleniyor ({len(workers)} worker)")
            return "waiting"
        if mine is None:
            self.log("bu işe katılmamışım ve iş başlamış; çıkıyorum")
            return self._finish()
        if mine["status"] == "Slashed":
            self.log("teminatım yakıldı (slash); çıkıyorum")
            return self._finish()

        rnd = j["currentRound"]
        if self._pending_submission is not None and self._pending_submission[0] != rnd:
            self._pending_submission = None
        if rnd <= self.done_round:
            self.note(f"tur {rnd}: gönderdim, doğrulayıcı bekleniyor")
            return "waiting"
        if rnd == self._expired_round:
            self.note(f"tur {rnd}: süre doldu, sonraki tur bekleniyor")
            return "waiting"
        if self.ch.now() > j["roundDeadline"]:
            self._expired_round = rnd
            self._pending_submission = None
            self.note(f"tur {rnd}: süre doldu, sonraki tur bekleniyor")
            return "waiting"
        if self.ch.submissions(self.job, rnd)[mine["index"]]["status"] != "None":
            self.done_round = rnd  # yeniden başlatılmış düğüm: bu tur zaten gönderilmiş
            self._pending_submission = None
            return "waiting"

        if self._pending_submission is not None:
            _, update_hash, loss = self._pending_submission
            self.log(f"tur {rnd}: önceki güncelleme {short(update_hash)} yeniden gönderiliyor")
        else:
            global_hash = self.ch.rounds(self.job)[rnd - 1]["globalHash"]
            t0 = time.time()
            model = ml.from_bytes(self.blobs.get(global_hash), len(self.vocab))  # sha256 burada doğrulanır
            seed = int.from_bytes(hashlib.sha256(f"{rnd}:{self.ch.me}".encode()).digest()[:4], "big")
            if self.mode == "cheat":
                ml.add_noise(model, std=0.3, seed=seed)  # eğitim yok, gürültü var
                loss = 1.0                               # zincire sahte, iddialı bir loss yazar
            elif self.mode == "lazy":
                ml.add_noise(model, std=1e-7, seed=seed)  # hash değişsin diye minicik oynama
                loss = 2.0
            else:
                data = ml.shard(self.data, mine["index"], len(workers))

                def on_step(step, value):
                    if self.progress_every and step % self.progress_every == 0:
                        try:
                            self.ch.report_progress(self.job, (rnd - 1) * self.steps + step, milli(value))
                        except Exception as e:
                            self.log(f"ilerleme bildirimi atlandı (geçici hata): {e}")

                loss = ml.train_local(model, data, steps=self.steps, lr=self.lr, seed=seed, on_step=on_step)
            update_hash = self.blobs.put(ml.to_bytes(model))
            self._pending_submission = (rnd, update_hash, loss)
            self.log(f"tur {rnd}: loss {loss:.3f}, {time.time() - t0:.1f} sn → güncelleme {short(update_hash)}")

        self.ch.submit_update(self.job, rnd, update_hash, milli(loss))
        self._pending_submission = None
        self.done_round = rnd
        return "submitted"


def main():
    ap = argparse.ArgumentParser(description="Imece worker düğümü")
    ap.add_argument("--key-env", default="PRIVATE_KEY", help="özel anahtarı tutan ortam değişkeninin adı")
    ap.add_argument("--job", type=int, help="iş numarası (varsayılan: JOB_ID ya da shared/deployment.json)")
    ap.add_argument("--steps", type=int, default=int(os.environ.get("LOCAL_STEPS") or 150), help="tur başına yerel adım")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--cheat", action="store_true", help="demo: eğitmeden gürültü gönderir")
    mode.add_argument("--lazy", action="store_true", help="demo: eğitmeden modeli geri yollar")
    ap.add_argument("--progress-every", type=int, default=int(os.environ.get("PROGRESS_EVERY") or 0),
                    help="her N adımda zincire ilerleme yaz (0 = kapalı)")
    ap.add_argument("--poll", type=float, default=float(os.environ.get("POLL_SECONDS") or 2.0),
                    help="zinciri okuma aralığı (sn)")
    a = ap.parse_args()

    mode_name = "cheat" if a.cheat else "lazy" if a.lazy else "honest"
    node = WorkerNode(Chain(a.key_env), BlobStore(), job_id(a.job), steps=a.steps, mode=mode_name,
                      progress_every=a.progress_every)
    node.log(f"başladı: iş #{node.job}, tur başına {a.steps} adım, model {ml.CFG}")
    try:
        while True:
            try:
                state = node.tick()
            except KeyboardInterrupt:
                raise
            except Exception as e:  # geçici RPC/ağ hatalarında düğüm ayakta kalsın
                node.log(f"hata: {e}; 3 sn sonra tekrar")
                state = "error"
                time.sleep(3)
            if state == "done":
                break
            if state == "waiting":
                time.sleep(a.poll)
    finally:
        if not node._rpc_logged:
            node.ch.log_rpc_summary(f"worker {node.tag}")
            node._rpc_logged = True


if __name__ == "__main__":
    main()
