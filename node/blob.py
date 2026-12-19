"""İçerik adresli blob istemcisi. Dosyanın adı sha256'sıdır; indirilen her dosya doğrulanır.

BLOB_URL=http://<ip>:8000   → blobstore.py sunucusu (çok makine)
BLOB_URL=file://./blobs     → yerel klasör (tek makine yedeği)
"""
import os
import pathlib

import requests

from common import ROOT, sha256_hex


class BlobMissing(Exception):
    """Dosya depoda yok."""


class BlobCorrupt(Exception):
    """Dosyanın hash'i istenen hash'le uyuşmuyor (değiştirilmiş)."""


class BlobStore:
    def __init__(self, url=None):
        self.url = (url or os.environ.get("BLOB_URL") or "file://./blobs").rstrip("/")
        self.dir = None
        if self.url.startswith("file://"):
            p = pathlib.Path(self.url[len("file://"):])
            self.dir = p if p.is_absolute() else ROOT / p
            self.dir.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes) -> str:
        h = sha256_hex(data)
        if self.dir:
            path = self.dir / h
            if not path.exists():
                path.write_bytes(data)
            return h
        r = requests.put(f"{self.url}/blob", data=data, timeout=60)
        r.raise_for_status()
        if r.json()["hash"] != h:
            raise BlobCorrupt("sunucu farklı bir hash döndürdü")
        return h

    def get(self, h: str) -> bytes:
        h = h.removeprefix("0x").lower()
        if self.dir:
            path = self.dir / h
            if not path.exists():
                raise BlobMissing(h)
            data = path.read_bytes()
        else:
            r = requests.get(f"{self.url}/blob/{h}", timeout=60)
            if r.status_code == 404:
                raise BlobMissing(h)
            r.raise_for_status()
            data = r.content
        if sha256_hex(data) != h:
            raise BlobCorrupt(f"{h[:10]}: indirilen dosyanın hash'i tutmuyor")
        return data
