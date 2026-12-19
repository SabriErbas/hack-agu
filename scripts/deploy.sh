#!/usr/bin/env bash
# Tek komutla: derle → testnet'e deploy et → adresleri ve ABI'leri web'e işle.
# Kullanım: scripts/deploy.sh            (Monad testnet)
#           RPC_URL=http://127.0.0.1:8545 CHAIN_ID=31337 scripts/deploy.sh   (yerel anvil)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
CHAIN_ID=${CHAIN_ID:-10143}
( cd contracts && forge build && forge script script/Deploy.s.sol --rpc-url "$RPC_URL" --broadcast )
node scripts/sync-deployments.mjs "$CHAIN_ID"
node scripts/sync-abi.mjs
echo "Bitti. Adresleri README'deki 'Deploy edilenler' tablosuna yaz ve commit'le (web/src/deployments.json)."
