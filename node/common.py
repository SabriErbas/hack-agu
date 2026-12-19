"""Ortak yardımcılar: .env okuma, yollar, hash ve birim dönüşümleri."""
import hashlib
import json
import math
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SHARED = ROOT / "shared"
DEPLOYMENT = SHARED / "deployment.json"


def load_env(path=ROOT / ".env"):
    """Basit .env okuyucu (python-dotenv gerekmez). Ortamda zaten olan değeri ezmez."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        val = val.split(" #", 1)[0].strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), val)


load_env()


def env(key, default=None):
    val = os.environ.get(key) or default
    if val is None:
        sys.exit(f"{key} tanımlı değil: .env dosyasına ekleyin (bkz. .env.example)")
    return val


def deployment():
    return json.loads(DEPLOYMENT.read_text()) if DEPLOYMENT.exists() else {}


def save_deployment(**kv):
    d = deployment()
    d.update(kv)
    SHARED.mkdir(exist_ok=True)
    DEPLOYMENT.write_text(json.dumps(d, indent=2) + "\n")


def contract_address():
    addr = os.environ.get("CONTRACT") or deployment().get("contract")
    if not addr:
        sys.exit("Kontrat adresi yok: .env'ye CONTRACT=0x... ekleyin ya da `python node/cli.py deploy` çalıştırın")
    return addr


def job_id(arg=None):
    jid = arg or os.environ.get("JOB_ID") or deployment().get("jobId")
    if not jid:
        sys.exit("İş numarası yok: --job verin, .env'ye JOB_ID ekleyin ya da `python node/cli.py create-job` çalıştırın")
    return int(jid)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def to_b32(h: str) -> bytes:
    return bytes.fromhex(h.removeprefix("0x"))


def from_b32(b) -> str:
    return bytes(b).hex()


def short(h: str) -> str:
    return h.removeprefix("0x")[:10]


def addr_short(a: str) -> str:
    return f"{a[:6]}…{a[-4:]}"


def milli(x: float) -> int:
    """Loss'u zincir için uint32'ye çevirir (× 1000). NaN/sonsuz → en büyük değer."""
    if not math.isfinite(x):
        return 2**32 - 1
    return max(0, min(int(round(x * 1000)), 2**32 - 1))


def mon(wei: int) -> str:
    return f"{wei / 1e18:.4f}".rstrip("0").rstrip(".")
