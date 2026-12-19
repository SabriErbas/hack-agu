.PHONY: check test build abi deploy dev wallet web-build
check:    ; scripts/check-env.sh
wallet:   ; scripts/new-wallet.sh
test:     ; cd contracts && forge test
build:    ; cd contracts && forge build
abi:      ; node scripts/sync-abi.mjs
deploy:   ; scripts/deploy.sh
dev:      ; cd web && pnpm dev
web-build:; cd web && pnpm build
