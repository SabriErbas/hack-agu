"""Blob deposu ve dashboard sunucusu (dizüstü A'da çalışır).

PUT /blob          gövde = dosya baytları → {"hash": sha256}
GET /blob/{hash}   dosyanın kendisi
GET /config        dashboard ayarları (gizli bilgi içermez)
GET /abi           kontrat ABI'si
GET /              web/ altındaki dashboard

Çalıştır: python node/blobstore.py   → http://0.0.0.0:8000
"""
import hashlib
import json
import os
import pathlib
import re

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from common import ROOT, SHARED, deployment

STORE = pathlib.Path(os.environ.get("BLOB_DIR") or ROOT / "blobs")
STORE.mkdir(parents=True, exist_ok=True)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
MAX_BYTES = 64 * 1024 * 1024

app = FastAPI(title="Imece blob deposu")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])


@app.put("/blob")
async def put_blob(request: Request):
    data = await request.body()
    if not data or len(data) > MAX_BYTES:
        raise HTTPException(413, "dosya boş ya da çok büyük")
    h = hashlib.sha256(data).hexdigest()
    path = STORE / h
    if not path.exists():
        path.write_bytes(data)
    return {"hash": h, "size": len(data)}


@app.get("/blob/{h}")
def get_blob(h: str):
    h = h.lower().removeprefix("0x")
    if not HEX64.match(h):
        raise HTTPException(400, "geçersiz hash")
    path = STORE / h
    if not path.exists():
        raise HTTPException(404, "bulunamadı")
    return Response(path.read_bytes(), media_type="application/octet-stream")


@app.get("/config")
def config():
    dep = deployment()
    return {
        # RPC_URL özel bir anahtar içerebilir; dashboard'a yalnızca PUBLIC_RPC_URL ya da public RPC gider
        "rpc": os.environ.get("PUBLIC_RPC_URL") or "https://testnet-rpc.monad.xyz",
        "chainId": int(os.environ.get("CHAIN_ID") or 10143),
        "contract": os.environ.get("CONTRACT") or dep.get("contract"),
        "jobId": int(os.environ.get("JOB_ID") or dep.get("jobId") or 0),
        "explorer": os.environ.get("EXPLORER", "https://testnet.monadvision.com"),
    }


@app.get("/abi")
def abi():
    return JSONResponse(json.loads((SHARED / "abi.json").read_text()))


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")

if __name__ == "__main__":
    port = int(os.environ.get("BLOB_PORT") or 8000)
    print(f"Blob deposu ve dashboard: http://0.0.0.0:{port}  (dosyalar: {STORE})", flush=True)
    uvicorn.run(app, host=os.environ.get("BLOB_HOST", "0.0.0.0"), port=port, log_level="warning")
