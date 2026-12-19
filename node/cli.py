"""Yardımcı komutlar.

  python node/cli.py new-wallet                 # test cüzdanı üretir
  python node/cli.py deploy                     # kontratı yükler (forge yoksa)
  python node/cli.py fund 0xADRES 0.5           # MON gönderir
  python node/cli.py create-job --rounds 8 --duration 90 --budget 0.05 --stake 0.1 --bond 0.2
  python node/cli.py status                     # işin özeti (terminal dashboard'u)
  python node/cli.py withdraw | claim-timeout | reveal-valset | balance | export-abi
"""
import argparse
import json
import secrets
import sys
import time

from web3 import Web3

from chain import DEFAULT_RPC, Chain
from common import DATA, ROOT, SHARED, addr_short, env, job_id, mon, save_deployment, sha256_hex, short

FORGE_OUT = ROOT / "contracts" / "out" / "Imece.sol" / "Imece.json"
SRC = ROOT / "contracts" / "src" / "Imece.sol"


def cmd_new_wallet(a):
    from eth_account import Account
    acct = Account.create()
    print(f"Adres        : {acct.address}")
    print(f"Özel anahtar : {acct.key.to_0x_hex()}")
    print("Sadece test için. .env'ye yazın, repoya koymayın; faucet'ten ya da `fund` ile MON yükleyin.")


def _artifact():
    if FORGE_OUT.exists():
        d = json.loads(FORGE_OUT.read_text())
        return d["abi"], d["bytecode"]["object"], "forge build çıktısı"
    recorded = (SHARED / "Imece.src.sha256").read_text().strip() if (SHARED / "Imece.src.sha256").exists() else ""
    if recorded != sha256_hex(SRC.read_bytes()):
        sys.exit("shared/Imece.bin kaynak koddan eski: `forge build` sonra `python node/cli.py export-abi` çalıştırın")
    return json.loads((SHARED / "abi.json").read_text()), (SHARED / "Imece.bin").read_text().strip(), "shared/Imece.bin"


def cmd_export_abi(a):
    if not FORGE_OUT.exists():
        sys.exit("Önce contracts/ içinde `forge build` çalıştırın")
    d = json.loads(FORGE_OUT.read_text())
    (SHARED / "abi.json").write_text(json.dumps(d["abi"], indent=1))
    (SHARED / "Imece.bin").write_text(d["bytecode"]["object"].removeprefix("0x"))
    (SHARED / "Imece.src.sha256").write_text(sha256_hex(SRC.read_bytes()))
    print("shared/abi.json ve shared/Imece.bin güncellendi")


def cmd_deploy(a):
    abi, bytecode, source = _artifact()
    ch = Chain(a.key_env, need_contract=False)
    print(f"Kontrat yükleniyor ({source}) · {ch.me}")
    addr = ch.deploy(abi, bytecode)
    save_deployment(contract=addr, chainId=ch.w3.eth.chain_id)
    print(f"Imece: {addr}\n{ch.explorer}/address/{addr}\nshared/deployment.json güncellendi; .env'ye CONTRACT={addr}")


def cmd_fund(a):
    ch = Chain(a.key_env, need_contract=False)
    ch.send_value(a.to, Web3.to_wei(a.amount, "ether"))


def cmd_balance(a):
    ch = Chain(a.key_env, need_contract=False)
    addr = Web3.to_checksum_address(a.address) if a.address else ch.me
    msg = f"{addr}: cüzdanda {mon(ch.native_balance(addr))} MON"
    if ch.c is not None:
        msg += f" · kontratta çekilebilir {mon(ch.balance(addr))} MON"
    print(msg)


def cmd_create_job(a):
    ch = Chain(a.key_env)
    train, val = (DATA / "train.txt").read_bytes(), (DATA / "val.txt").read_bytes()
    salt = secrets.token_hex(32)
    (DATA / "val.salt").write_text(salt)  # gizli; revealValSet için saklanır
    commit = Web3.solidity_keccak(["bytes32", "bytes32"], [bytes.fromhex(sha256_hex(val)), bytes.fromhex(salt)])
    budget, stake, bond = (Web3.to_wei(x, "ether") for x in (a.budget, a.stake, a.bond))
    print(f"İş açılıyor: {a.rounds} tur × {a.budget} MON ödül + {a.bond} MON iş veren teminatı, "
          f"worker teminatı {a.stake} MON, tur süresi {a.duration} sn")
    jid = ch.create_job(a.name, sha256_hex(train), commit.hex(), a.rounds, a.duration, budget, stake, bond)
    save_deployment(contract=ch.c.address, jobId=jid)
    print(f"İş #{jid} açıldı. shared/deployment.json güncellendi (ya da .env'ye JOB_ID={jid}).")


def cmd_join(a):
    Chain(a.key_env).join_job(job_id(a.job))


def cmd_withdraw(a):
    ch = Chain(a.key_env)
    bal = ch.balance()
    if not bal:
        sys.exit("Çekilecek bakiye yok")
    print(f"{mon(bal)} MON çekiliyor")
    ch.withdraw()


def cmd_claim_timeout(a):
    ch = Chain(a.key_env)
    jid = job_id(a.job)
    j = ch.job(jid)
    wait = j["roundDeadline"] + 60 - ch.now()
    if wait >= 0:
        print(f"Zaman aşımına {wait + 1} sn var; bekleniyor…")
        time.sleep(wait + 2)
    ch.claim_timeout(jid)
    print("İş Abandoned: kalan ödül ve iş veren teminatı aktif worker'lara bölündü")


def cmd_reveal_valset(a):
    ch = Chain(a.key_env)
    val_hash = sha256_hex((DATA / "val.txt").read_bytes())
    ch.reveal_val_set(job_id(a.job), val_hash, (DATA / "val.salt").read_text().strip())
    print(f"Doğrulama seti hash'i açıklandı: {val_hash}")


def cmd_status(a):
    ch = Chain(a.key_env)
    jid = job_id(a.job)
    j = ch.job(jid)
    left = j["roundDeadline"] - ch.now()
    print(f"İş #{jid} «{j['name']}» · {j['status']} · tur {j['currentRound']}/{j['numRounds']}"
          + (f" · kalan {left} sn" if j["status"] == "Running" else ""))
    print(f"  tur ödülü {mon(j['roundBudget'])} · worker teminatı {mon(j['workerStake'])} · "
          f"iş veren teminatı {mon(j['requesterBond'])} · yakılan (tüm kontrat) {mon(ch.total_burned())} MON")
    print(f"  veri {short(j['datasetHash'])} · final model {short(j['finalModelHash'])}")
    print("\n  Worker'lar")
    for w in ch.workers(jid):
        print(f"   {addr_short(w['address'])}  {w['status']:<8} kabul {w['accepted']}  ret {w['rejected']}  "
              f"kazanç {mon(w['earned'])}  son loss {w['lastLoss'] / 1000:.3f}")
    print("\n  Turlar (model soy ağacı)")
    for r in ch.rounds(jid):
        val = f"{r['valLoss'] / 1000:.3f}" if r["finalized"] else "  …  "
        print(f"   {r['round']:>2}  başlangıç {short(r['globalHash'])}  val {val}  {r['sample'][:60]}")
    if j["status"] == "Running":
        print(f"\n  Tur {j['currentRound']} gönderimleri")
        for s in ch.submissions(jid, j["currentRound"]):
            print(f"   {addr_short(s['address'])}  {s['status']:<9} {short(s['updateHash'])}  loss {s['trainLoss'] / 1000:.3f}")


def main():
    ap = argparse.ArgumentParser(description="Imece yardımcı komutları")
    ap.add_argument("--key-env", default="PRIVATE_KEY")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("new-wallet").set_defaults(f=cmd_new_wallet)
    sub.add_parser("deploy").set_defaults(f=cmd_deploy)
    sub.add_parser("export-abi").set_defaults(f=cmd_export_abi)
    p = sub.add_parser("fund")
    p.add_argument("to")
    p.add_argument("amount", help="MON")
    p.set_defaults(f=cmd_fund)
    p = sub.add_parser("balance")
    p.add_argument("address", nargs="?")
    p.set_defaults(f=cmd_balance)
    p = sub.add_parser("create-job")
    p.add_argument("--name", default="imece-demo")
    p.add_argument("--rounds", type=int, default=8)
    p.add_argument("--duration", type=int, default=90, help="tur süresi (sn)")
    p.add_argument("--budget", default="0.05", help="tur başına ödül (MON)")
    p.add_argument("--stake", default="0.1", help="worker teminatı (MON)")
    p.add_argument("--bond", default="0.2", help="iş veren teminatı (MON)")
    p.set_defaults(f=cmd_create_job)
    for name, f in (("join", cmd_join), ("claim-timeout", cmd_claim_timeout),
                    ("reveal-valset", cmd_reveal_valset), ("status", cmd_status)):
        p = sub.add_parser(name)
        p.add_argument("--job", type=int)
        p.set_defaults(f=f)
    sub.add_parser("withdraw").set_defaults(f=cmd_withdraw)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
