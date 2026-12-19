"""Imece kontratı için ince web3.py katmanı (web3 v7)."""
import json
import os
import time

from web3 import Web3
from web3.logs import DISCARD

from common import ROOT, SHARED, contract_address, deployment, env, from_b32, to_b32

JOB_STATUS = ("Open", "Running", "Finished", "Abandoned")
WORKER_STATUS = ("None", "Active", "Slashed")
SUB_STATUS = ("None", "Submitted", "Accepted", "Rejected")
DEFAULT_RPC = "https://testnet-rpc.monad.xyz"


def load_abi():
    forge_out = ROOT / "contracts" / "out" / "Imece.sol" / "Imece.json"
    for p in (SHARED / "abi.json", forge_out):
        if p.exists():
            d = json.loads(p.read_text())
            return d["abi"] if isinstance(d, dict) else d
    raise SystemExit("ABI bulunamadı: shared/abi.json yok")


class Chain:
    def __init__(self, key_env="PRIVATE_KEY", w3=None, address=None, need_contract=True):
        self.w3 = w3 or Web3(Web3.HTTPProvider(env("RPC_URL", DEFAULT_RPC), request_kwargs={"timeout": 30}))
        addr = address or (contract_address() if need_contract else os.environ.get("CONTRACT") or deployment().get("contract"))
        self.c = self.w3.eth.contract(address=Web3.to_checksum_address(addr), abi=load_abi(), decode_tuples=True) if addr else None
        self.key_env = key_env
        key = os.environ.get(key_env, "").strip()
        self.acct = self.w3.eth.account.from_key(key) if key else None
        self.explorer = os.environ.get("EXPLORER", "https://testnet.monadvision.com").rstrip("/")
        self._nonce = None
        self.tx_count = 0
        self.tx_seconds = 0.0

    @property
    def me(self):
        if self.acct is None:
            raise SystemExit(f"Özel anahtar yok: .env'de {self.key_env}=0x... tanımlayın")
        return self.acct.address

    # ------------------------------------------------------------------ yazma

    def _sign_and_send(self, tx, name):
        if "gas" in tx and tx["gas"] != 21000:
            tx["gas"] = int(tx["gas"] * 1.25)  # tahmin payı: düşük tahmin "out of gas" ile revert eder
        signed = self.acct.sign_transaction(tx)
        t0 = time.time()
        txh = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        self._nonce += 1
        rcpt = self.w3.eth.wait_for_transaction_receipt(txh, timeout=120, poll_latency=0.1)
        dt = time.time() - t0
        self.tx_count += 1
        self.tx_seconds += dt
        url = f"{self.explorer}/tx/{txh.to_0x_hex()}"
        if rcpt.status != 1:
            raise RuntimeError(f"{name} revert etti: {url}")
        print(f"  ✓ {name:<15} {dt:5.2f} sn  blok {rcpt.blockNumber}  {url}", flush=True)
        return rcpt

    def send(self, fn, value=0, label=None):
        """Fonksiyon çağrısını imzalayıp gönderir, receipt'i bekler ve onay süresini yazar.
        Gas limit tahminle belirlenir: Monad ücreti gas limit üzerinden keser."""
        me = self.me
        try:
            if self._nonce is None:
                self._nonce = self.w3.eth.get_transaction_count(me, "pending")
            tx = fn.build_transaction({"from": me, "value": int(value), "nonce": self._nonce})
            return self._sign_and_send(tx, label or fn.fn_name)
        except Exception:
            self._nonce = None  # bir sonraki gönderimde zincirden yeniden okunur
            raise

    def send_value(self, to, wei):
        me = self.me
        try:
            if self._nonce is None:
                self._nonce = self.w3.eth.get_transaction_count(me, "pending")
            prio = self.w3.eth.max_priority_fee
            base = self.w3.eth.get_block("latest").get("baseFeePerGas", 0)
            tx = {
                "from": me, "to": Web3.to_checksum_address(to), "value": int(wei), "gas": 21000,
                "nonce": self._nonce, "chainId": self.w3.eth.chain_id,
                "maxPriorityFeePerGas": prio, "maxFeePerGas": 2 * base + prio,
            }
            return self._sign_and_send(tx, "transfer")
        except Exception:
            self._nonce = None
            raise

    def deploy(self, abi, bytecode):
        me = self.me
        self._nonce = self.w3.eth.get_transaction_count(me, "pending")
        factory = self.w3.eth.contract(abi=abi, bytecode=bytecode)
        tx = factory.constructor().build_transaction({"from": me, "nonce": self._nonce})
        rcpt = self._sign_and_send(tx, "deploy")
        return rcpt.contractAddress

    def create_job(self, name, dataset_hash, val_commit, rounds, duration, budget_wei, stake_wei, bond_wei):
        fn = self.c.functions.createJob(
            name, to_b32(dataset_hash), to_b32(val_commit), rounds, duration, budget_wei, stake_wei, bond_wei
        )
        rcpt = self.send(fn, value=budget_wei * rounds + bond_wei)
        events = self.c.events.JobCreated().process_receipt(rcpt, errors=DISCARD)
        return events[0]["args"]["jobId"]

    def join_job(self, job_id):
        stake = self.c.functions.getJob(job_id).call().workerStake
        return self.send(self.c.functions.joinJob(job_id), value=stake)

    def start_job(self, job_id, global_hash):
        return self.send(self.c.functions.startJob(job_id, to_b32(global_hash)))

    def submit_update(self, job_id, rnd, update_hash, train_loss_milli):
        return self.send(self.c.functions.submitUpdate(job_id, rnd, to_b32(update_hash), train_loss_milli))

    def report_progress(self, job_id, step, loss_milli):
        return self.send(self.c.functions.reportProgress(job_id, step, loss_milli))

    def finalize_round(self, job_id, rnd, accepted, rejected, next_hash, val_loss_milli, sample):
        fn = self.c.functions.finalizeRound(
            job_id, rnd, list(accepted), list(rejected), to_b32(next_hash), val_loss_milli, sample
        )
        return self.send(fn)

    def claim_timeout(self, job_id):
        return self.send(self.c.functions.claimTimeout(job_id))

    def withdraw(self):
        return self.send(self.c.functions.withdraw())

    def reveal_val_set(self, job_id, val_hash, salt_hex):
        return self.send(self.c.functions.revealValSet(job_id, to_b32(val_hash), to_b32(salt_hex)))

    # ------------------------------------------------------------------ okuma

    def now(self):
        """Zincir saati (yerel saat kaymasından etkilenmemek için)."""
        return self.w3.eth.get_block("latest")["timestamp"]

    def job(self, job_id):
        d = self.c.functions.getJob(job_id).call()._asdict()
        d["status"] = JOB_STATUS[d["status"]]
        for k in ("datasetHash", "valSetCommit", "finalModelHash"):
            d[k] = from_b32(d[k])
        return d

    def workers(self, job_id):
        addrs, infos = self.c.functions.getWorkers(job_id).call()
        out = []
        for i, (a, w) in enumerate(zip(addrs, infos)):
            d = w._asdict()
            d.update(address=a, index=i, status=WORKER_STATUS[d["status"]])
            out.append(d)
        return out

    def rounds(self, job_id):
        out = []
        for i, r in enumerate(self.c.functions.getRounds(job_id).call(), start=1):
            d = r._asdict()
            d.update(round=i, globalHash=from_b32(d["globalHash"]))
            out.append(d)
        return out

    def submissions(self, job_id, rnd):
        addrs, subs = self.c.functions.getSubmissions(job_id, rnd).call()
        out = []
        for a, s in zip(addrs, subs):
            d = s._asdict()
            d.update(address=a, status=SUB_STATUS[d["status"]], updateHash=from_b32(d["updateHash"]))
            out.append(d)
        return out

    def balance(self, addr=None):
        """Kontrattan çekilebilir bakiye (wei)."""
        return self.c.functions.balances(addr or self.me).call()

    def native_balance(self, addr=None):
        return self.w3.eth.get_balance(addr or self.me)

    def total_burned(self):
        return self.c.functions.totalBurned().call()
