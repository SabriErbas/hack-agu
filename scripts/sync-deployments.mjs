#!/usr/bin/env node
// Foundry'nin broadcast çıktısından kontrat adreslerini web/src/deployments.json'a işler.
// Kullanım: node scripts/sync-deployments.mjs [chainId=10143] [betikAdı=Deploy.s.sol]
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const chainId = process.argv[2] ?? '10143'
const script = process.argv[3] ?? 'Deploy.s.sol'
const run = join(root, 'contracts', 'broadcast', script, chainId, 'run-latest.json')
if (!existsSync(run)) { console.error(`bulunamadı: ${run} (önce deploy et)`); process.exit(1) }

const file = join(root, 'web', 'src', 'deployments.json')
const all = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {}
const found = {}
for (const tx of JSON.parse(readFileSync(run, 'utf8')).transactions) {
  if (tx.transactionType === 'CREATE' && tx.contractName) found[tx.contractName] = tx.contractAddress
}
all[chainId] = { ...(all[chainId] ?? {}), ...found }
writeFileSync(file, JSON.stringify(all, null, 2) + '\n')
console.log(`deployments[${chainId}]`, found)
