/* 共用：資料索引、格式化、SVG 圖表（不依賴外部套件，載入快） */
const D = JSON.parse(document.getElementById('dataset').textContent);
const BY = {}; D.records.forEach(r => BY[r.iso + '_' + r.year] = r);
const CN = {}; D.countries.forEach(c => CN[c.iso] = c);
const TECH = D.tech, TK = {}; TECH.forEach(t => TK[t.key] = t);
const RE = TECH.filter(t => t.group === 're'), NRE = TECH.filter(t => t.group === 'nre');
const LATEST = D.years[D.years.length - 1];
const PALETTE = ['#b5603c','#5f86a0','#d6a23c','#6f9a8a','#8d6b4b','#c78f7d','#a98aa0','#7a8a5b','#4b413b','#d08a4e'];
const COLOR_OF = {}; D.countries.forEach((c, i) => COLOR_OF[c.iso] = PALETTE[i % PALETTE.length]);

const fmt = (v, d = 0) => (v == null || isNaN(v)) ? '—' : Number(v).toLocaleString('zh-TW', {minimumFractionDigits: d, maximumFractionDigits: d});
const wpcTech = (r, k) => (!r || r.cap_mw[k] == null || !r.pop) ? null : r.cap_mw[k] * 1e6 / r.pop;
const $ = (s, el = document) => el.querySelector(s);
const NS = 'http://www.w3.org/2000/svg';
function S(tag, attrs, parent, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
function svgRoot(el, w, h) { el.innerHTML = ''; return S('svg', {width: w, height: h, viewBox: `0 0 ${w} ${h}`, role: 'img'}, el); }
function msg(el, t) { el.innerHTML = '<p class="note">' + t + '</p>'; }
const W_ = el => Math.max(300, Math.floor(el.clientWidth || 600));
function legendHTML(items) { return items.map(i => `<span><i style="background:${i.color}"></i>${i.label}</span>`).join(''); }
function niceMax(v) { if (v <= 0) return 1; const p = Math.pow(10, Math.floor(Math.log10(v))); const n = v / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p; }

/* 橫向長條圖 items:[{label,value,color,href,sub}] */
function barChart(el, items, o = {}) {
  const unit = o.unit || '', d = o.d == null ? 1 : o.d;
  if (!items.length) return msg(el, '沒有資料');
  const w = W_(el), rowH = 42, lw = o.lw || 96, rw = 118, h = items.length * rowH + 8;
  const max = Math.max(...items.map(i => i.value || 0), 1e-9);
  const svg = svgRoot(el, w, h);
  items.forEach((it, i) => {
    const y = i * rowH + 4, bw = Math.max(0, (w - lw - rw) * (it.value || 0) / max);
    const t = S('text', {x: lw - 10, y: y + 26, 'text-anchor': 'end', 'font-size': 17, fill: '#3b2f28', class: it.href ? 'bar-label' : ''}, svg, it.label);
    if (it.href) t.addEventListener('click', () => location.href = it.href);
    if (it.value == null) { S('text', {x: lw, y: y + 26, 'font-size': 16, fill: '#a39382'}, svg, '— 來源檔無此項'); return; }
    const r = S('rect', {x: lw, y: y + 6, width: bw, height: 28, rx: 5, fill: it.color || '#b5603c'}, svg);
    S('title', {}, r, `${it.label}：${fmt(it.value, d)} ${unit}`);
    S('text', {x: lw + bw + 8, y: y + 26, 'font-size': 16, 'font-weight': 700, fill: '#5a3a28'}, svg, fmt(it.value, d) + (unit ? ' ' + unit : ''));
  });
}

/* 折線圖 series:[{label,color,vals:[每個 years 一個值或 null]}] */
function lineChart(el, years, series, o = {}) {
  const unit = o.unit || '', d = o.d == null ? 0 : o.d;
  const all = series.flatMap(s => s.vals).filter(v => v != null);
  if (!all.length) return msg(el, '沒有資料');
  const w = W_(el), h = 340, ml = 66, mr = 18, mt = 16, mb = 38;
  const ymax = niceMax(Math.max(...all) * 1.05);
  const X = i => ml + (years.length === 1 ? (w - ml - mr) / 2 : i * (w - ml - mr) / (years.length - 1));
  const Y = v => mt + (h - mt - mb) * (1 - v / ymax);
  const svg = svgRoot(el, w, h);
  for (let k = 0; k <= 4; k++) {
    const v = ymax * k / 4, y = Y(v);
    S('line', {x1: ml, x2: w - mr, y1: y, y2: y, stroke: '#e6d9c8'}, svg);
    S('text', {x: ml - 8, y: y + 5, 'text-anchor': 'end', 'font-size': 14, fill: '#7b6a5d'}, svg, fmt(v, ymax < 10 ? 1 : 0));
  }
  years.forEach((yr, i) => S('text', {x: X(i), y: h - 12, 'text-anchor': 'middle', 'font-size': 14, fill: '#7b6a5d'}, svg, yr));
  series.forEach(s => {
    let path = '', pen = false;
    s.vals.forEach((v, i) => { if (v == null) { pen = false; return; } path += (pen ? 'L' : 'M') + X(i) + ' ' + Y(v); pen = true; });
    S('path', {d: path, fill: 'none', stroke: s.color, 'stroke-width': 3, 'stroke-linejoin': 'round'}, svg);
    s.vals.forEach((v, i) => { if (v == null) return;
      const c = S('circle', {cx: X(i), cy: Y(v), r: 4.5, fill: s.color}, svg);
      S('title', {}, c, `${s.label} ${years[i]}：${fmt(v, d)} ${unit}`); });
  });
  if (unit) S('text', {x: ml, y: 11, 'font-size': 13, fill: '#7b6a5d'}, svg, unit);
}

/* 圓餅圖 slices:[{label,value,color}] + 右側明細表 */
function pieChart(el, slices, o = {}) {
  const unit = o.unit || '', d = o.d == null ? 1 : o.d;
  const sl = slices.filter(s => s.value != null && s.value > 0);
  const tot = sl.reduce((a, s) => a + s.value, 0);
  if (!tot) return msg(el, '來源檔無此項資料');
  const size = Math.min(340, Math.max(240, W_(el) - 20)), R = size / 2 - 6, cx = size / 2, cy = size / 2;
  el.innerHTML = '';
  const svg = S('svg', {width: size, height: size, viewBox: `0 0 ${size} ${size}`, role: 'img'}, el);
  let a0 = -Math.PI / 2;
  sl.forEach(s => {
    const frac = s.value / tot, a1 = a0 + frac * 2 * Math.PI;
    let node;
    if (frac > 0.9999) node = S('circle', {cx, cy, r: R, fill: s.color, stroke: '#fffaf2', 'stroke-width': 2}, svg);
    else {
      const p = a => [cx + R * Math.cos(a), cy + R * Math.sin(a)], [x0, y0] = p(a0), [x1, y1] = p(a1);
      node = S('path', {d: `M${cx} ${cy}L${x0} ${y0}A${R} ${R} 0 ${frac > .5 ? 1 : 0} 1 ${x1} ${y1}Z`, fill: s.color, stroke: '#fffaf2', 'stroke-width': 2}, svg);
    }
    S('title', {}, node, `${s.label}：${fmt(s.value, d)} ${unit}（${fmt(frac * 100, 1)}%）`);
    if (frac >= 0.06) { const am = (a0 + a1) / 2, lx = cx + R * .62 * Math.cos(am), ly = cy + R * .62 * Math.sin(am);
      S('text', {x: lx, y: ly + 5, 'text-anchor': 'middle', 'font-size': 15, 'font-weight': 700, fill: '#fff', stroke: 'rgba(0,0,0,.25)', 'stroke-width': .6, 'paint-order': 'stroke'}, svg, fmt(frac * 100, 1) + '%'); }
    a0 = a1;
  });
  const tb = document.createElement('table');
  tb.innerHTML = sl.slice().sort((a, b) => b.value - a.value).map(s =>
    `<tr><td><i style="background:${s.color}"></i>${s.label}</td><td class="r">${fmt(s.value, d)} ${unit}</td><td class="r"><b>${fmt(s.value / tot * 100, 1)}%</b></td></tr>`).join('') +
    `<tr><td><b>合計</b></td><td class="r"><b>${fmt(tot, d)} ${unit}</b></td><td class="r">100%</td></tr>`;
  el.appendChild(tb);
}

/* 100% 堆疊橫條（每種能源各自顏色） rows:[{label,href,segs:[{label,value,color}]}] */
function stackChart(el, rows) {
  if (!rows.length) return msg(el, '沒有資料');
  const w = W_(el), lw = 96, rowH = 46, h = rows.length * rowH + 6;
  const svg = svgRoot(el, w, h);
  rows.forEach((r, i) => {
    const y = i * rowH + 4, tot = r.segs.reduce((a, s) => a + (s.value || 0), 0);
    const t = S('text', {x: lw - 10, y: y + 28, 'text-anchor': 'end', 'font-size': 17, class: r.href ? 'bar-label' : ''}, svg, r.label);
    if (r.href) t.addEventListener('click', () => location.href = r.href);
    if (!tot) { S('text', {x: lw, y: y + 28, 'font-size': 15, fill: '#a39382'}, svg, '— 無資料'); return; }
    let x = lw; const full = w - lw - 6;
    r.segs.forEach(s => { if (!s.value) return; const sw = full * s.value / tot;
      const rc = S('rect', {x, y: y + 6, width: sw, height: 30, fill: s.color, stroke: '#fffaf2', 'stroke-width': 1}, svg);
      S('title', {}, rc, `${r.label}・${s.label}：${fmt(s.value / tot * 100, 1)}%`);
      if (sw > 46) S('text', {x: x + sw / 2, y: y + 27, 'text-anchor': 'middle', 'font-size': 13.5, 'font-weight': 700, fill: '#fff', stroke: 'rgba(0,0,0,.3)', 'stroke-width': .5, 'paint-order': 'stroke'}, svg, fmt(s.value / tot * 100, 0) + '%');
      x += sw; });
  });
}

/* 通用：下拉選單 */
function fillYears(sel, def) { sel.innerHTML = D.years.map(y => `<option value="${y}">${y}</option>`).join(''); sel.value = def || LATEST; }
let _rz; function onResize(fn) { window.addEventListener('resize', () => { clearTimeout(_rz); _rz = setTimeout(fn, 150); }); }
