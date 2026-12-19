#!/usr/bin/env node
// contracts/src altındaki kontratların ABI'sini web/src/abi/<Ad>.ts olarak yazar.
// Kullanım: node scripts/sync-abi.mjs            (hepsi)
//           node scripts/sync-abi.mjs Pulse Foo  (seçili)
import { execFileSync } from 'node:child_process'
import { readdirSync, mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const src = join(root, 'contracts', 'src')
const out = join(root, 'web', 'src', 'abi')
mkdirSync(out, { recursive: true })

const all = readdirSync(src, { recursive: true })
  .filter((f) => f.endsWith('.sol'))
  .map((f) => f.split('/').pop().replace('.sol', ''))
const names = process.argv.length > 2 ? process.argv.slice(2) : all

for (const name of names) {
  const abi = execFileSync('forge', ['inspect', name, 'abi', '--json'], { cwd: join(root, 'contracts'), encoding: 'utf8' })
  const body = `// OTOMATİK ÜRETİLDİ: elle düzenleme. Yenilemek için: make abi\nexport const ${name[0].toLowerCase() + name.slice(1)}Abi = ${JSON.stringify(JSON.parse(abi), null, 2)} as const\n`
  writeFileSync(join(out, `${name}.ts`), body)
  console.log(`abi: ${name}`)
}
