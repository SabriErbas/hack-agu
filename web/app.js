// İmece dashboard: tüm veriyi kontratın view fonksiyonlarından okur (log taraması yok;
// Monad public RPC'lerinde eth_getLogs aralığı dar). Ayarlar blobstore.py'nin /config ucundan gelir.
// Başka bir iş/kontrat için: ?job=2&contract=0x...
import { createPublicClient, defineChain, formatEther, http } from 'https://esm.sh/viem@2';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const short = (a) => `${a.slice(0, 6)}…${a.slice(-4)}`;
const hshort = (h) => h.slice(0, 12);
const mon = (wei) => Number(formatEther(wei)).toLocaleString('tr-TR', { maximumFractionDigits: 4 });
const loss = (m) => (Number(m) / 1000).toFixed(3);
const JOB = ['Open', 'Running', 'Finished', 'Abandoned'];
const JOB_TR = { Open: 'Katılım açık', Running: 'Eğitim sürüyor', Finished: 'Tamamlandı', Abandoned: 'İş veren kaçtı' };
const WST = ['None', 'Active', 'Slashed'];
const SUB = ['None', 'Submitted', 'Accepted', 'Rejected'];
const SUB_TR = { None: 'bekleniyor', Submitted: 'gönderdi', Accepted: 'KABUL', Rejected: 'RET' };

const POLL_MS = 2000;
const q = new URLSearchParams(location.search);
const getJson = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} okunamadı (${r.status})`);
  return r.json();
};

// Worker adları: web/names.json ({"0xadres": "Ad"}) ve/veya ?names=0xabc:Ad,0xdef:Ad2
// Adres başı (ör. 0xabc) yeterli; küçük/büyük harf fark etmez.
let names = [];
async function loadNames() {
  const pairs = [];
  try { Object.entries(await getJson('names.json')).forEach(([a, n]) => pairs.push([a, n])); } catch { /* dosya yoksa sorun değil */ }
  for (const part of (q.get('names') || '').split(',')) {
    const i = part.indexOf(':');
    if (i > 0) pairs.push([part.slice(0, i).trim(), part.slice(i + 1).trim()]);
  }
  names = pairs.filter(([a, n]) => a && n).map(([a, n]) => [a.toLowerCase(), n]);
}
const nameOf = (addr) => names.find(([a]) => addr.toLowerCase().startsWith(a))?.[1];

let cfg, jobId, autoLatest, contract, explorer, client, read;
async function init() {
  cfg = await getJson('/config');
  const abi = await getJson('/abi');
  const explicit = q.get('job') || (cfg.jobId ? String(cfg.jobId) : '');
  autoLatest = !explicit;
  jobId = explicit ? BigInt(explicit) : 1n;
  contract = q.get('contract') || cfg.contract;
  explorer = String(cfg.explorer || '').replace(/\/$/, '');
  if (!contract) throw new Error('Kontrat adresi yok: .env CONTRACT ya da shared/deployment.json');
  const chain = defineChain({
    id: cfg.chainId, name: 'Monad', nativeCurrency: { name: 'MON', symbol: 'MON', decimals: 18 },
    rpcUrls: { default: { http: [cfg.rpc] } },
  });
  client = createPublicClient({ chain, transport: http(cfg.rpc) });
  read = (functionName, args = []) => client.readContract({ address: contract, abi, functionName, args });
  await loadNames();
}

async function load() {
  const [job, [addrs, infos], rounds, burned, block] = await Promise.all([
    read('getJob', [jobId]), read('getWorkers', [jobId]), read('getRounds', [jobId]), read('totalBurned'), client.getBlock(),
  ]);
  const cur = Number(job.currentRound);
  const workers = addrs.map((a, i) => ({ address: a, label: nameOf(a) || `W${i + 1}`, ...infos[i] }));
  let subs = [];
  if (cur > 0) {
    const [sa, ss] = await read('getSubmissions', [jobId, cur]);
    subs = sa.map((a, i) => ({ address: a, ...ss[i] }));
  }
  return { job, workers, rounds, subs, burned, block, cur, status: JOB[job.status] };
}

// ------------------------------------------------------------------ olay akışı (iki okuma arasındaki fark)
const feed = [];
function event(text, cls = '') {
  feed.unshift({ t: new Date().toLocaleTimeString('tr-TR'), text, cls });
  feed.length = Math.min(feed.length, 100);
}

function diff(p, s) {
  if (!p) {
    event(`Bağlandı: iş #${jobId} «${s.job.name}», ${JOB_TR[s.status]}, ${s.workers.length} worker`);
    return;
  }
  const label = Object.fromEntries(s.workers.map((w) => [w.address, w.label]));
  for (const w of s.workers) {
    const o = p.workers.find((x) => x.address === w.address);
    if (!o) event(`${w.label} ${short(w.address)} ${mon(s.job.workerStake)} MON teminat yatırıp katıldı`);
    else if (WST[o.status] === 'Active' && WST[w.status] === 'Slashed') {
      const claim = p.subs.find((x) => x.address === w.address && SUB[x.status] === 'Submitted');
      event(`${w.label} SLASH: güncellemesi doğrulamadan geçmedi${claim ? ` (iddia ettiği loss ${loss(claim.trainLoss)})` : ''}; `
        + `${mon(s.job.workerStake)} MON teminatı yakıldı`, 'bad');
    }
  }
  if (s.cur === p.cur) {
    for (const x of s.subs) {
      const o = p.subs.find((y) => y.address === x.address);
      if (o && SUB[o.status] === 'None' && SUB[x.status] === 'Submitted') {
        event(`${label[x.address]} tur ${s.cur} güncellemesini zincire yazdı: hash ${hshort(x.updateHash)}, loss ${loss(x.trainLoss)}`);
      }
    }
  }
  const acc = (ws) => ws.reduce((t, w) => t + Number(w.accepted), 0);
  s.rounds.forEach((r, i) => {
    if (r.finalized && !p.rounds[i]?.finalized) {
      event(`Tur ${i + 1} kapandı: doğrulama loss'u ${loss(r.valLoss)}, ${acc(s.workers) - acc(p.workers)} güncelleme kabul edildi`, 'good');
      unrewarded(i + 1, label);
    }
  });
  if (p.status !== s.status) {
    const extra = s.status === 'Finished' ? `; final model ${hshort(s.job.finalModelHash)}` : '';
    event(`İş durumu: ${JOB_TR[s.status]}${extra}`, s.status === 'Abandoned' ? 'bad' : 'good');
  }
}

// Tur kapandığında hâlâ "Submitted" kalan gönderimler değerlendirilmeden kaldı: ödül almadılar.
// Her tur için bir kez okunur.
const checkedRounds = new Set();
async function unrewarded(round, label) {
  if (checkedRounds.has(round)) return;
  checkedRounds.add(round);
  try {
    const [sa, ss] = await read('getSubmissions', [jobId, BigInt(round)]);
    sa.forEach((a, i) => {
      if (SUB[ss[i].status] !== 'Submitted') return;
      event(`${label[a] || short(a)} tur ${round} gönderimi (loss ${loss(ss[i].trainLoss)}) değerlendirilmeden kaldı: ödülsüz`, 'muted');
    });
    if (prev) render(prev);
  } catch (e) {
    checkedRounds.delete(round);
    console.error(e);
  }
}

// ------------------------------------------------------------------ çizim
function chart(s) {
  const svg = $('chart');
  const W = svg.clientWidth || 400, H = 220, P = 34;
  const pts = s.rounds.map((r, i) => [i + 1, r]).filter(([, r]) => r.finalized).map(([i, r]) => [i, Number(r.valLoss) / 1000]);
  if (!pts.length) {
    svg.innerHTML = `<text x="${W / 2}" y="${H / 2}" fill="#a9a3c2" text-anchor="middle" font-size="13">İlk tur kapanınca çizilecek</text>`;
    return;
  }
  const n = Math.max(2, s.job.numRounds);
  const top = Math.max(...pts.map((p) => p[1])) * 1.2;
  const x = (i) => P + ((i - 1) * (W - 2 * P)) / (n - 1);
  const y = (v) => H - P - (v / top) * (H - 2 * P);
  const ticks = Array.from({ length: n }, (_, k) => `<text x="${x(k + 1)}" y="${H - 10}" fill="#a9a3c2" font-size="12" text-anchor="middle">${k + 1}</text>`).join('');
  const dots = pts.map(([i, v]) => `<circle cx="${x(i)}" cy="${y(v)}" r="4" fill="#836EF9"/>`
    + `<text x="${x(i)}" y="${y(v) - 10}" fill="#f3f1fa" font-size="12" text-anchor="middle">${v.toFixed(2)}</text>`).join('');
  svg.innerHTML = `<line x1="${P}" x2="${W - P}" y1="${H - P}" y2="${H - P}" stroke="#2a2545"/>${ticks}`
    + `<polyline fill="none" stroke="#836EF9" stroke-width="2.5" points="${pts.map(([i, v]) => `${x(i)},${y(v)}`).join(' ')}"/>${dots}`;
}

function render(s) {
  const { job, workers, rounds, subs, burned, block, cur, status } = s;
  const live = status === 'Open' || status === 'Running';
  const fin = rounds.filter((r) => r.finalized).length;
  const active = workers.filter((w) => WST[w.status] === 'Active');
  const left = Number(job.roundDeadline) - Number(block.timestamp);

  $('jobname').textContent = `#${jobId} · ${job.name}`;
  $('status').textContent = JOB_TR[status];
  $('status').className = `chip ${status}`;
  $('meta').innerHTML = `kontrat <a href="${esc(explorer)}/address/${esc(contract)}" target="_blank" rel="noopener">${esc(short(contract))}</a>`
    + ` · blok #${block.number} · ${new Date().toLocaleTimeString('tr-TR')}`;
  $('round').textContent = status === 'Open' ? 'Katılım açık' : status === 'Running' ? `Tur ${cur} / ${job.numRounds}` : `${fin} / ${job.numRounds} tur`;
  $('prog').style.width = `${(fin / job.numRounds) * 100}%`;
  const sent = subs.filter((x) => SUB[x.status] !== 'None').length;
  $('roundsub').textContent = {
    Open: `${workers.length} worker katıldı; iş verenin başlatması bekleniyor`,
    Running: `${sent}/${active.length} güncelleme geldi · ${left > 0 ? `tur süresinden ${left} sn kaldı` : 'tur süresi doldu'}`,
    Finished: `Final model ${hshort(job.finalModelHash)} · ödüller ve teminatlar çekilebilir`,
    Abandoned: 'İş veren turu kapatmadı: kalan ödül ve teminatı worker\'lara bölündü',
  }[status];
  $('roundsub').classList.remove('err');

  $('k-escrow').textContent = live ? mon(job.roundBudget * BigInt(job.numRounds - fin)) : '0';
  $('k-stakes').textContent = live ? mon(job.workerStake * BigInt(active.length)) : '0';
  $('k-bond').textContent = live ? mon(job.requesterBond) : '0';
  $('k-burn').textContent = mon(burned);
  const last = [...rounds].reverse().find((r) => r.finalized);
  $('k-val').textContent = last ? loss(last.valLoss) : '–';
  const judged = workers.reduce((t, w) => t + Number(w.accepted) + Number(w.rejected), 0);
  const pending = subs.filter((x) => SUB[x.status] === 'Submitted').length;
  $('k-tx').textContent = 1 + workers.length + (cur > 0 ? 1 : 0) + judged + pending + fin;

  const subOf = Object.fromEntries(subs.map((x) => [x.address, x]));
  $('workers').innerHTML = workers.map((w) => {
    const st = WST[w.status];
    const sb = subOf[w.address];
    const ss = sb ? SUB[sb.status] : 'None';
    return `<tr class="${st === 'Slashed' ? 'slashed' : ''}">`
      + `<td><b>${w.label}</b> <a class="mono" href="${esc(explorer)}/address/${w.address}" target="_blank" rel="noopener">${short(w.address)}</a></td>`
      + `<td>${st === 'Slashed' ? 'SLASH' : st === 'Active' ? 'aktif' : '–'}</td>`
      + `<td class="st ${ss}">${status === 'Running' && st === 'Active' ? SUB_TR[ss] : '–'}</td>`
      + `<td class="mono">${sb && ss !== 'None' ? loss(sb.trainLoss) : '–'}</td>`
      + `<td>${w.accepted} / ${w.rejected}</td><td>${mon(w.earned)}</td>`
      + `<td class="mono">${w.lastStep ? `${loss(w.lastLoss)} @${w.lastStep}` : '–'}</td></tr>`;
  }).join('') || '<tr><td colspan="7" class="empty">Henüz worker katılmadı</td></tr>';

  const items = rounds.map((r, i) => `<div class="r"><div class="n">${i + 1}</div><div>`
    + `<div class="h mono">başlangıç modeli ${hshort(r.globalHash)} · ${r.finalized ? `val loss ${loss(r.valLoss)}` : 'sürüyor…'}</div>`
    + `${r.finalized && r.sample ? `<div class="s">“${esc(r.sample)}”</div>` : ''}</div></div>`).reverse();
  if (status === 'Finished') items.unshift(`<div class="r"><div class="n">✓</div><div><div class="h mono">final model ${hshort(job.finalModelHash)}</div></div></div>`);
  $('rounds').innerHTML = items.join('') || '<div class="empty">İş başlayınca turlar burada görünecek</div>';
  $('feed').innerHTML = feed.map((f) => `<div class="${f.cls}"><time>${f.t}</time>${esc(f.text)}</div>`).join('')
    || '<div class="empty">Henüz olay yok</div>';
  chart(s);
}

let prev = null;
const ro = new ResizeObserver(() => prev && chart(prev));
ro.observe($('chart'));

// Sekme gizliyken okuma durur (RPC'yi boşuna yormamak için), görünür olunca hemen devam eder.
let timer = null, ready = false, busy = false;
function schedule(ms = POLL_MS) {
  clearTimeout(timer);
  timer = document.hidden ? null : setTimeout(tick, ms);
}

async function tick() {
  if (busy) return;
  busy = true;
  try {
    if (!ready) { await init(); ready = true; }
    if (autoLatest && (!prev || prev.status === 'Finished' || prev.status === 'Abandoned')) {
      const n = BigInt(await read('jobCount'));
      if (n > 0n && n !== jobId) {
        jobId = n;
        prev = null;
        feed.length = 0;
        checkedRounds.clear();
      }
    }
    const s = await load();
    diff(prev, s);
    render(s);
    prev = s;
    $('banner').classList.remove('on');
    document.body.classList.remove('loading');
  } catch (e) {
    const noJob = /no such job/i.test(String(e.shortMessage || e.message));
    $('banner').textContent = noJob
      ? `Bu kontratta #${jobId} numaralı iş henüz açılmadı. İş açılınca burada görünecek; bekleniyor…`
      : `Zincire ulaşılamadı: ${e.shortMessage || e.message}. Yeniden deniyor…`;
    $('banner').classList.add('on');
    $('banner').classList.toggle('info', noJob);
    if (noJob && !prev) {
      $('status').textContent = 'iş bekleniyor';
      $('roundsub').textContent = 'İş verenin işi açması bekleniyor';
      $('feed').innerHTML = '<div class="empty">Henüz olay yok</div>';
      $('workers').innerHTML = '<tr><td colspan="7" class="empty">Henüz worker katılmadı</td></tr>';
      $('rounds').innerHTML = '<div class="empty">İş başlayınca turlar burada görünecek</div>';
      document.body.classList.remove('loading');
    } else if (!prev) {
      $('status').textContent = 'bağlantı yok';
      $('roundsub').textContent = 'Yeniden deniyor…';
    }
    console.error(e);
  } finally {
    busy = false;
    schedule();
  }
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) { clearTimeout(timer); timer = null; } else schedule(0);
});
tick();
