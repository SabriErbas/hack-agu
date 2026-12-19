"""Imece kontratı için ince web3.py katmanı (web3 v7)."""
import json
import os
import random
import threading
import time

import requests
from eth_typing import URI
from web3 import Web3
from web3.exceptions import ProviderConnectionError, RequestTimedOut, TimeExhausted, Web3RPCError
from web3.logs import DISCARD

from common import ROOT, SHARED, contract_address, deployment, env, from_b32, to_b32

JOB_STATUS = ("Open", "Running", "Finished", "Abandoned")
WORKER_STATUS = ("None", "Active", "Slashed")
SUB_STATUS = ("None", "Submitted", "Accepted", "Rejected")
DEFAULT_RPC = "https://testnet-rpc.monad.xyz"

TRANSIENT_RPC_CODES = {-32005, -32016, 429}
TRANSIENT_RPC_PHRASES = (
    "rate limit",
    "ratelimit",
    "too many requests",
    "requests per second",
    "compute units per second",
    "429",
    "timeout",
    "timed out",
    "temporarily unavailable",
    "service unavailable",
    "bad gateway",
    "gateway timeout",
    "server busy",
    "overloaded",
    "try again later",
)
ALREADY_KNOWN_PHRASES = (
    "already known",
    "known transaction",
    "already in mempool",
    "transaction already exists",
)
NONCE_TOO_LOW_PHRASES = (
    "nonce too low",
    "nonce is too low",
)


class _StaleNonceError(Exception):
    """Önbellekteki nonce eski; zincirden yenilenip yeniden imzalanmalı."""


def parse_rpc_urls(raw=None):
    """Virgülle ayrılmış RPC_URL değerini temiz bir URL listesine çevirir."""
    text = raw if raw is not None else env("RPC_URL", DEFAULT_RPC)
    urls = [u.strip() for u in str(text).split(",") if u.strip()]
    return urls or [DEFAULT_RPC]


def _backoff_delay(attempt, base=0.5, cap=8.0):
    delay = min(cap, base * (2 ** attempt))
    return delay * random.uniform(0.85, 1.15)


def _http_status(exc):
    if isinstance(exc, requests.HTTPError):
        resp = getattr(exc, "response", None)
        return getattr(resp, "status_code", None)
    return None


def _is_transient_http_exception(exc):
    if isinstance(exc, requests.HTTPError):
        status = _http_status(exc)
        return status is None or status in (408, 429) or status >= 500
    return isinstance(
        exc,
        (
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ContentDecodingError,
            TimeoutError,
            ConnectionError,
            OSError,
            json.JSONDecodeError,
            RequestTimedOut,
            ProviderConnectionError,
        ),
    )


def _is_transient_rpc_error_dict(error):
    if not isinstance(error, dict):
        return False
    code = error.get("code")
    msg = str(error.get("message") or "").lower()
    if code in TRANSIENT_RPC_CODES:
        return True
    return any(p in msg for p in TRANSIENT_RPC_PHRASES)


def _is_transient_exception(exc):
    if _is_transient_http_exception(exc):
        return True
    if isinstance(exc, Web3RPCError):
        rpc_resp = getattr(exc, "rpc_response", None)
        if isinstance(rpc_resp, dict) and _is_transient_rpc_error_dict(rpc_resp.get("error")):
            return True
        msg = str(exc).lower()
        return any(p in msg for p in TRANSIENT_RPC_PHRASES)
    if isinstance(exc, ValueError) and exc.args and isinstance(exc.args[0], dict):
        return _is_transient_rpc_error_dict(exc.args[0])
    return False


def _short_err(exc):
    status = _http_status(exc)
    if status is not None:
        return f"HTTP {status}"
    name = type(exc).__name__
    text = str(exc).splitlines()[0][:80] if str(exc) else ""
    return f"{name}: {text}" if text else name


def _short_rpc_err(err):
    code = err.get("code")
    msg = str(err.get("message") or "").splitlines()[0][:80]
    return f"RPC {code}: {msg}" if code is not None else msg


class RPCCounter:
    """Provider başına RPC istek sayacı; periyodik olarak istek/sn log'lar."""

    def __init__(self, log_interval=None):
        if log_interval is None:
            raw = os.environ.get("RPC_LOG_INTERVAL")
            log_interval = float(raw) if raw not in (None, "") else 30.0
        self.log_interval = max(0.0, float(log_interval))
        now = time.monotonic()
        self.started_at = now
        self.window_start = now
        self.total = 0
        self.window_count = 0
        self._lock = threading.Lock()

    def record(self, count=1):
        msg = None
        with self._lock:
            self.total += count
            self.window_count += count
            if self.log_interval > 0:
                now = time.monotonic()
                dt = now - self.window_start
                if dt >= self.log_interval:
                    rps = self.window_count / dt
                    msg = f"[rpc] {rps:.2f} istek/sn ({self.window_count} istek / {dt:.1f} sn)"
                    self.window_start = now
                    self.window_count = 0
        if msg:
            print(msg, flush=True)

    def stats(self):
        with self._lock:
            elapsed = max(time.monotonic() - self.started_at, 1e-6)
            total = self.total
        return total, elapsed, total / elapsed

    def log_summary(self, label=None):
        total, elapsed, rps = self.stats()
        prefix = f"[rpc {label}]" if label else "[rpc]"
        print(f"{prefix} {rps:.2f} istek/sn ({total} istek / {elapsed:.1f} sn)", flush=True)
        return total, elapsed, rps


def _ensure_rpc_counter(provider):
    """Herhangi bir web3 provider'ına (HTTP ya da eth-tester) tek bir sayaç bağlar."""
    counter = getattr(provider, "_rpc_counter", None)
    if counter is not None:
        return counter
    counter = RPCCounter()
    provider._rpc_counter = counter
    orig_make_request = provider.make_request

    def counted_make_request(method, params, _orig=orig_make_request, _counter=counter):
        _counter.record()
        return _orig(method, params)

    provider.make_request = counted_make_request
    return counter


class FailoverHTTPProvider(Web3.HTTPProvider):
    """İstek sayacı, üstel geri çekilme ve çoklu RPC uç geçişi olan HTTPProvider."""

    def __init__(self, urls, request_kwargs=None, max_retries=6, log_interval=None, **kwargs):
        self._urls = parse_rpc_urls(urls) if isinstance(urls, str) else [u.strip() for u in urls if u.strip()]
        if not self._urls:
            self._urls = [DEFAULT_RPC]
        self._url_index = 0
        self._max_retries = max(1, int(max_retries))
        self._lock = threading.Lock()
        self._cached_chain_id_resp = None
        self._rpc_counter = RPCCounter(log_interval=log_interval)
        kwargs.setdefault("exception_retry_configuration", None)
        super().__init__(
            endpoint_uri=self._urls[0],
            request_kwargs=request_kwargs or {"timeout": 30},
            **kwargs,
        )

    def _rotate_endpoint(self, reason):
        if len(self._urls) <= 1:
            return False
        with self._lock:
            self._url_index = (self._url_index + 1) % len(self._urls)
            new_url = self._urls[self._url_index]
            self.endpoint_uri = URI(new_url)
        shown = new_url.split("?", 1)[0]
        print(f"[rpc] hata ({reason}), yedek uca geçiliyor: {shown}", flush=True)
        return True

    def make_request(self, method, params):
        if method == "eth_chainId" and self._cached_chain_id_resp is not None:
            return dict(self._cached_chain_id_resp)
        is_send_tx = (method == "eth_sendRawTransaction")
        attempts = len(self._urls) if is_send_tx else max(self._max_retries, len(self._urls))
        for attempt in range(attempts):
            self._rpc_counter.record()
            try:
                response = super().make_request(method, params)
            except Exception as exc:
                status = _http_status(exc)
                transient = _is_transient_http_exception(exc)
                auth_or_missing = (
                    status in (401, 403, 404)
                    and len(self._urls) > 1
                    and attempt < len(self._urls) - 1
                )
                if not transient and not auth_or_missing:
                    raise
                reason = _short_err(exc)
                if auth_or_missing:
                    # HTTP 401/403/404: istek düğüme ulaşmadan reddedildi; yedek uca güvenle geçilir.
                    self._rotate_endpoint(reason)
                    time.sleep(0.2)
                    continue
                if is_send_tx:
                    # Yayın denenmiş olabilir; idempotent tekrarı Chain._sign_and_send yönetir.
                    self._rotate_endpoint(reason)
                    raise
                if attempt >= attempts - 1:
                    raise
                rotated = self._rotate_endpoint(reason)
                delay = _backoff_delay(attempt)
                if not rotated:
                    print(f"[rpc] geçici hata ({reason}), {delay:.1f} sn sonra tekrar", flush=True)
                time.sleep(delay)
                continue

            if isinstance(response, dict) and isinstance(response.get("error"), dict):
                err = response["error"]
                if _is_transient_rpc_error_dict(err):
                    reason = _short_rpc_err(err)
                    if is_send_tx:
                        self._rotate_endpoint(reason)
                        return response
                    if attempt >= attempts - 1:
                        return response
                    rotated = self._rotate_endpoint(reason)
                    delay = _backoff_delay(attempt)
                    if not rotated:
                        print(f"[rpc] geçici RPC hatası ({reason}), {delay:.1f} sn sonra tekrar", flush=True)
                    time.sleep(delay)
                    continue
            if method == "eth_chainId" and isinstance(response, dict) and "result" in response:
                self._cached_chain_id_resp = dict(response)
            return response


def load_abi():
    forge_out = ROOT / "contracts" / "out" / "Imece.sol" / "Imece.json"
    for p in (SHARED / "abi.json", forge_out):
        if p.exists():
            d = json.loads(p.read_text())
            return d["abi"] if isinstance(d, dict) else d
    raise SystemExit("ABI bulunamadı: shared/abi.json yok")


class Chain:
    def __init__(self, key_env="PRIVATE_KEY", w3=None, address=None, need_contract=True):
        if w3 is not None:
            self.w3 = w3
        else:
            provider = FailoverHTTPProvider(parse_rpc_urls(), request_kwargs={"timeout": 30})
            self.w3 = Web3(provider)
        self._rpc_counter = _ensure_rpc_counter(self.w3.provider)
        addr = address or (contract_address() if need_contract else os.environ.get("CONTRACT") or deployment().get("contract"))
        self.c = self.w3.eth.contract(address=Web3.to_checksum_address(addr), abi=load_abi(), decode_tuples=True) if addr else None
        self.key_env = key_env
        key = os.environ.get(key_env, "").strip()
        self.acct = self.w3.eth.account.from_key(key) if key else None
        self.explorer = os.environ.get("EXPLORER", "https://testnet.monadvision.com").rstrip("/")
        self._nonce = None
        self._chain_id = None
        self.tx_count = 0
        self.tx_seconds = 0.0

    @property
    def is_http(self):
        return isinstance(self.w3.provider, Web3.HTTPProvider)

    @property
    def me(self):
        if self.acct is None:
            raise SystemExit(f"Özel anahtar yok: .env'de {self.key_env}=0x... tanımlayın")
        return self.acct.address

    def rpc_stats(self):
        """(toplam_istek, geçen_saniye, istek_bolu_saniye) döndürür."""
        return self._rpc_counter.stats()

    def log_rpc_summary(self, label=None):
        """Toplam RPC istek/sn özetini log'lar ve (toplam, saniye, istek/sn) döndürür."""
        return self._rpc_counter.log_summary(label=label)

    def _get_chain_id(self):
        if self._chain_id is None:
            self._chain_id = self.w3.eth.chain_id
        return self._chain_id

    # ------------------------------------------------------------------ yazma

    def _wait_receipt(self, txh, timeout=120):
        poll_latency = 0.5 if self.is_http else 0.1
        deadline = time.monotonic() + timeout
        attempt = 0
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                tx_hex = txh.to_0x_hex() if hasattr(txh, "to_0x_hex") else str(txh)
                raise TimeExhausted(f"Transaction {tx_hex} is not in the chain after {timeout} seconds")
            try:
                return self.w3.eth.wait_for_transaction_receipt(
                    txh, timeout=remaining, poll_latency=poll_latency
                )
            except TimeExhausted:
                raise
            except Exception as e:
                if not _is_transient_exception(e):
                    raise
                remaining_after = deadline - time.monotonic()
                if remaining_after <= 0:
                    raise
                delay = min(_backoff_delay(attempt), remaining_after)
                print(f"[rpc] receipt beklerken geçici hata ({_short_err(e)}), {delay:.1f} sn sonra tekrar", flush=True)
                time.sleep(delay)
                attempt += 1

    def _sign_and_send(self, tx, name):
        tx = dict(tx)
        if "gas" in tx and tx["gas"] != 21000:
            tx["gas"] = int(tx["gas"] * 1.25)  # tahmin payı: düşük tahmin "out of gas" ile revert eder
        signed = self.acct.sign_transaction(tx)
        expected_hash = signed.hash
        t0 = time.time()

        txh = None
        broadcast_attempted = False
        max_attempts = 4
        for attempt in range(max_attempts):
            try:
                txh = self.w3.eth.send_raw_transaction(signed.raw_transaction)
                break
            except Exception as e:
                msg = str(e).lower()
                if any(p in msg for p in ALREADY_KNOWN_PHRASES):
                    print(f"[rpc] {name}: işlem zaten düğümde, receipt bekleniyor", flush=True)
                    txh = expected_hash
                    break
                if any(p in msg for p in NONCE_TOO_LOW_PHRASES):
                    if broadcast_attempted:
                        print(f"[rpc] {name}: nonce too low (önceki deneme ulaşmış olabilir), receipt bekleniyor", flush=True)
                        txh = expected_hash
                        break
                    raise _StaleNonceError(str(e)) from e
                if _is_transient_exception(e) and attempt < max_attempts - 1:
                    broadcast_attempted = True
                    delay = _backoff_delay(attempt)
                    print(
                        f"[rpc] {name}: gönderimde geçici hata ({_short_err(e)}), "
                        f"{delay:.1f} sn sonra aynı işlem tekrar deneniyor",
                        flush=True,
                    )
                    time.sleep(delay)
                    continue
                raise

        if txh is None:
            txh = expected_hash

        rcpt = self._wait_receipt(txh, timeout=120)
        self._nonce = tx["nonce"] + 1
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
        name = label or fn.fn_name
        for attempt in range(2):
            try:
                if self._nonce is None:
                    self._nonce = self.w3.eth.get_transaction_count(me, "pending")
                tx = fn.build_transaction({
                    "from": me, "value": int(value), "nonce": self._nonce, "chainId": self._get_chain_id(),
                })
                return self._sign_and_send(tx, name)
            except _StaleNonceError:
                self._nonce = None
                if attempt == 0:
                    print(f"[rpc] {name}: önbellekteki nonce eski, zincirden yenileniyor", flush=True)
                    continue
                raise
            except Exception:
                self._nonce = None  # bir sonraki gönderimde zincirden yeniden okunur
                raise

    def send_value(self, to, wei):
        me = self.me
        for attempt in range(2):
            try:
                if self._nonce is None:
                    self._nonce = self.w3.eth.get_transaction_count(me, "pending")
                prio = self.w3.eth.max_priority_fee
                base = self.w3.eth.get_block("latest").get("baseFeePerGas", 0)
                tx = {
                    "from": me, "to": Web3.to_checksum_address(to), "value": int(wei), "gas": 21000,
                    "nonce": self._nonce, "chainId": self._get_chain_id(),
                    "maxPriorityFeePerGas": prio, "maxFeePerGas": 2 * base + prio,
                }
                return self._sign_and_send(tx, "transfer")
            except _StaleNonceError:
                self._nonce = None
                if attempt == 0:
                    print("[rpc] transfer: önbellekteki nonce eski, zincirden yenileniyor", flush=True)
                    continue
                raise
            except Exception:
                self._nonce = None
                raise

    def deploy(self, abi, bytecode):
        me = self.me
        try:
            self._nonce = self.w3.eth.get_transaction_count(me, "pending")
            factory = self.w3.eth.contract(abi=abi, bytecode=bytecode)
            tx = factory.constructor().build_transaction({
                "from": me, "nonce": self._nonce, "chainId": self._get_chain_id(),
            })
            rcpt = self._sign_and_send(tx, "deploy")
            return rcpt.contractAddress
        except Exception:
            self._nonce = None
            raise

    def create_job(self, name, dataset_hash, val_commit, rounds, duration, budget_wei, stake_wei, bond_wei):
        fn = self.c.functions.createJob(
            name, to_b32(dataset_hash), to_b32(val_commit), rounds, duration, budget_wei, stake_wei, bond_wei
        )
        rcpt = self.send(fn, value=budget_wei * rounds + bond_wei)
        events = self.c.events.JobCreated().process_receipt(rcpt, errors=DISCARD)
        return events[0]["args"]["jobId"]

    def join_job(self, job_id, stake=None):
        if stake is None:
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
