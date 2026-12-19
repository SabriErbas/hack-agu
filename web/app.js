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

const cfg = await fetch('/config').then((r) => r.json());
const q = new URLSearchParams(location.search);
const jobId = BigInt(q.get('job') || cfg.jobId || 1);
const contract = q.get('contract') || cfg.contract;
const explorer = String(cfg.explorer || '').replace(/\/$/, '');
const abi = await fetch('/abi').then((r) => r.json());
const chain = defineChain({
  id: cfg.chainId, name: 'Monad', nativeCurrency: { name: 'MON', symbol: 'MON', decimals: 18 },
  rpcUrls: { default: { http: [cfg.rpc] } },
});
const client = createPublicClient({ chain, transport: http(cfg.rpc) });
const read = (functionName, args = []) => client.readContract({ address: contract, abi, functionName, args });

async function load() {
  const [job, [addrs, infos], rounds, burned, block] = await Promise.all([
    read('getJob', [jobId]), read('getWorkers', [jobId]), read('getRounds', [jobId]), read('totalBurned'), client.getBlock(),
  ]);
  const cur = Number(job.currentRound);
  const workers = addrs.map((a, i) => ({ address: a, label: `W${i + 1}`, ...infos[i] }));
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
    }
  });
  if (p.status !== s.status) {
    const extra = s.status === 'Finished' ? `; final model ${hshort(s.job.finalModelHash)}` : '';
    event(`İş durumu: ${JOB_TR[s.status]}${extra}`, s.status === 'Abandoned' ? 'bad' : 'good');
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
  }).join('') || '<tr><td colspan="7">Henüz worker yok</td></tr>';

  const items = rounds.map((r, i) => `<div class="r"><div class="n">${i + 1}</div><div>`
    + `<div class="h mono">başlangıç modeli ${hshort(r.globalHash)} · ${r.finalized ? `val loss ${loss(r.valLoss)}` : 'sürüyor…'}</div>`
    + `${r.finalized && r.sample ? `<div class="s">“${esc(r.sample)}”</div>` : ''}</div></div>`).reverse();
  if (status === 'Finished') items.unshift(`<div class="r"><div class="n">✓</div><div><div class="h mono">final model ${hshort(job.finalModelHash)}</div></div></div>`);
  $('rounds').innerHTML = items.join('') || '<div class="h">İş başlayınca turlar burada görünecek</div>';
  $('feed').innerHTML = feed.map((f) => `<div class="${f.cls}"><time>${f.t}</time>${esc(f.text)}</div>`).join('');
  chart(s);
}

let prev = null;
const ro = new ResizeObserver(() => prev && chart(prev));
ro.observe($('chart'));

async function tick() {
  try {
    if (!contract) throw new Error('Kontrat adresi yok: .env CONTRACT ya da shared/deployment.json');
    const s = await load();
    diff(prev, s);
    render(s);
    prev = s;
  } catch (e) {
    $('roundsub').textContent = `Okuma hatası: ${e.shortMessage || e.message}. Tekrar deneniyor…`;
    $('roundsub').classList.add('err');
    console.error(e);
  } finally {
    setTimeout(tick, 1500);
  }
}
tick();
