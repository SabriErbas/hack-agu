#!/usr/bin/env bash
# Ortam sağlık kontrolü: araçlar, RPC, cüzdan bakiyesi.
cd "$(dirname "$0")/.."
ok(){ echo "✓ $1"; }; bad(){ echo "✗ $1"; FAIL=1; }
for t in forge cast pnpm node jq; do command -v $t >/dev/null && ok "$t $($t --version 2>/dev/null | head -1)" || bad "$t yok"; done
[ -f .env ] && set -a && . ./.env && set +a || bad ".env yok (cp .env.example .env)"
RPC=${RPC_URL:-https://testnet-rpc.monad.xyz}
id=$(cast chain-id --rpc-url "$RPC" 2>/dev/null); [ "$id" = "10143" ] && ok "RPC Monad testnet (10143), blok $(cast block-number --rpc-url "$RPC")" || bad "RPC cevap vermiyor ya da zincir 10143 değil"
if [[ "${PRIVATE_KEY:-}" =~ ^0x[0-9a-fA-F]{64}$ ]]; then
  a=$(cast wallet address --private-key "$PRIVATE_KEY"); b=$(cast balance "$a" --rpc-url "$RPC" --ether 2>/dev/null)
  ok "cüzdan $a, bakiye ${b:-?} MON"; [[ "${b:-0}" =~ ^0(\.0+)?$ ]] && bad "bakiye 0: https://faucet.monad.xyz adresinden MON al"
else bad "PRIVATE_KEY yok/hatalı (scripts/new-wallet.sh)"; fi
exit ${FAIL:-0}
