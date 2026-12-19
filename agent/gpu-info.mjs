#!/usr/bin/env node
// Bu makinedeki GPU'ları nvidia-smi ile okuyup JSON basar. Sağlayıcı (GPU sahibi) tarafı için temel parça.
// Çıktı örneği: [{"index":0,"name":"RTX 3050","memoryMiB":4096,"utilPct":0,"memUsedMiB":300,"tempC":45,"driver":"620.85"}]
// Kullanım: node agent/gpu-info.mjs [--pretty]
import { execFileSync } from 'node:child_process'

const q = 'index,name,memory.total,memory.used,utilization.gpu,temperature.gpu,driver_version'
let raw
try {
  raw = execFileSync('nvidia-smi', [`--query-gpu=${q}`, '--format=csv,noheader,nounits'], { encoding: 'utf8' })
} catch {
  console.error('nvidia-smi bulunamadı ya da GPU yok')
  process.exit(1)
}
const gpus = raw.trim().split('\n').map((line) => {
  const [index, name, total, used, util, temp, driver] = line.split(',').map((s) => s.trim())
  return { index: +index, name, memoryMiB: +total, memUsedMiB: +used, utilPct: +util, tempC: +temp, driver }
})
console.log(JSON.stringify(gpus, null, process.argv.includes('--pretty') ? 2 : 0))
