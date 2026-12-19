#!/usr/bin/env bash
# Bu iş için YENİ bir testnet cüzdanı üretir, anahtarı .env'e yazar, yalnızca ADRESİ ekrana basar.
# Mevcut bir PRIVATE_KEY'i ezmez. Sonra faucet'ten MON al: https://faucet.monad.xyz
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env
if grep -qE '^PRIVATE_KEY=0x[0-9a-fA-F]{64}' .env; then
  echo "PRIVATE_KEY zaten dolu, dokunmadım. Adres: $(cast wallet address --private-key "$(grep '^PRIVATE_KEY=' .env | cut -d= -f2)")"; exit 0
fi
out=$(cast wallet new --json)
pk=$(echo "$out" | jq -r '(.data // .) | (.[0] // .) | .private_key'); addr=$(echo "$out" | jq -r '(.data // .) | (.[0] // .) | .address')
sed -i "s|^PRIVATE_KEY=.*|PRIVATE_KEY=$pk|" .env
echo "Yeni cüzdan adresi (faucet'e bunu gir): $addr"
echo "Özel anahtar .env içinde (git'e girmez). Kimseyle paylaşma."
