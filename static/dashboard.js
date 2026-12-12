(function () {
  const qs = new URLSearchParams(location.search);
  const validIso = D.countries.map(c => c.iso);
  const st = {
    sel: (qs.get('c') ? qs.get('c').split(',').filter(i => validIso.includes(i)) : validIso.slice()),
    year: +qs.get('y') || LATEST,
    tech: qs.get('t') && TK[qs.get('t')] ? qs.get('t') : 'solar',
    mode: 'multi'
  };
  if (!D.years.includes(st.year)) st.year = LATEST;
  const yearSel = $('#yearSel'); fillYears(yearSel, st.year);
  const ordered = () => validIso.filter(i => st.sel.includes(i));
  const countryHref = iso => `/country/${iso}?y=${st.year}`;

  function sync() {
    const p = new URLSearchParams({c: ordered().join(','), y: st.year, t: st.tech});
    history.replaceState(null, '', '?' + p.toString());
    $('#btnExport').href = `/export.xlsx?c=${ordered().join(',')}&y0=${D.years[0]}&y1=${D.years[D.years.length - 1]}`;
  }

  function drawChips() {
    $('#chips').innerHTML = D.countries.map(c =>
      `<button class="chip ${st.sel.includes(c.iso) ? 'on' : ''}" data-i="${c.iso}"><i></i>${c.zh}</button>`).join('');
    $('#chips').querySelectorAll('.chip').forEach(b => b.onclick = () => {
      const i = b.dataset.i;
      if (st.mode === 'single') st.sel = [i];
      else st.sel = st.sel.includes(i) ? st.sel.filter(x => x !== i) : st.sel.concat(i);
      render();
    });
  }

  function kpis(sel) {
    const rows = sel.map(i => BY[i + '_' + st.year]).filter(r => r && r.wpc != null).sort((a, b) => b.wpc - a.wpc);
    const k = [];
    k.push(`<div class="kpi"><div class="l">已選國家</div><div class="v">${sel.length} / ${validIso.length}</div><div class="s">${st.year} 年</div></div>`);
    if (rows.length) {
      const hi = rows[0], lo = rows[rows.length - 1];
      k.push(`<div class="kpi"><div class="l">W/人 最高</div><div class="v">${fmt(hi.wpc, 1)}</div><div class="s">${CN[hi.iso].zh}</div></div>`);
      k.push(`<div class="kpi"><div class="l">W/人 最低</div><div class="v">${fmt(lo.wpc, 1)}</div><div class="s">${CN[lo.iso].zh}</div></div>`);
      const tw = rows.findIndex(r => r.iso === 'TWN');
      if (tw >= 0) k.push(`<div class="kpi" style="border-left-color:#5f86a0"><div class="l">台灣 W/人</div><div class="v">${fmt(rows[tw].wpc, 1)}</div><div class="s">在已選 ${rows.length} 國中第 ${tw + 1} 名</div></div>`);
    }
    $('#kpis').innerHTML = k.join('');
  }

  function rank(sel) {
    const items = sel.map(i => { const r = BY[i + '_' + st.year]; return {label: CN[i].zh, value: r ? r.wpc : null, color: i === 'TWN' ? '#b5603c' : '#d1a07f', href: countryHref(i)}; })
      .sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
    barChart($('#rank'), items, {unit: 'W/人', d: 1});
  }

  function tech(sel) {
    $('#techTabs').innerHTML = RE.map(t => `<button class="tab ${t.key === st.tech ? 'on' : ''}" data-k="${t.key}" style="${t.key === st.tech ? `background:${t.color};border-color:${t.color}` : ''}">${t.zh}</button>`).join('');
    $('#techTabs').querySelectorAll('.tab').forEach(b => b.onclick = () => { st.tech = b.dataset.k; render(); });
    const t = TK[st.tech];
    $('#techBarTitle').textContent = `${st.year} 年各國「${t.zh}」裝置容量（W/人）`;
    $('#techLineTitle').textContent = `「${t.zh}」W/人 歷年變化`;
    const items = sel.map(i => ({label: CN[i].zh, value: wpcTech(BY[i + '_' + st.year], st.tech), color: t.color, href: countryHref(i)}))
      .sort((a, b) => (b.value ?? -1) - (a.value ?? -1));
    barChart($('#techBar'), items, {unit: 'W/人', d: 1});
    const series = sel.map(i => ({label: CN[i].zh, color: COLOR_OF[i], vals: D.years.map(y => wpcTech(BY[i + '_' + y], st.tech))})).filter(s => s.vals.some(v => v != null));
    lineChart($('#techLine'), D.years, series, {unit: 'W/人', d: 1});
    $('#techLineLegend').innerHTML = legendHTML(series.map(s => ({label: s.label, color: s.color})));
    const have = sel.filter(i => wpcTech(BY[i + '_' + st.year], st.tech) != null).map(i => CN[i].zh);
    $('#techNote').textContent = have.length < sel.length
      ? `來源檔中「${t.zh}」有單獨數值的國家：${have.length ? have.join('、') : '無（所選國家皆未單獨列出）'}。其餘國家顯示「—」，不代表 0。` : '';
  }

  function matrix(sel) {
    const cols = RE.map(t => ({t, vals: sel.map(i => wpcTech(BY[i + '_' + st.year], t.key))}));
    const mx = cols.map(c => Math.max(...c.vals.filter(v => v != null), 0));
    const head = `<tr><th>國家</th>${RE.map(t => `<th>${t.zh}</th>`).join('')}<th>再生合計<br>(SDG 7.b.1)</th></tr>`;
    const body = sel.map((i, ri) => {
      const r = BY[i + '_' + st.year];
      return `<tr><td><a href="${countryHref(i)}">${CN[i].zh}</a></td>` + cols.map((c, ci) => {
        const v = c.vals[ri];
        if (v == null) return '<td class="na">—</td>';
        const a = mx[ci] ? .08 + .5 * v / mx[ci] : 0;
        return `<td style="background:rgba(181,96,60,${a.toFixed(2)})">${fmt(v, 1)}</td>`;
      }).join('') + `<td><b>${fmt(r && r.wpc, 1)}</b></td></tr>`;
    }).join('');
    $('#matrix').innerHTML = head + body;
  }

  function stacks(sel) {
    const segs = (r, src, kinds) => kinds.map(t => ({label: t.zh, color: t.color, value: r ? src(r)[t.key] : null}));
    const rowsG = sel.map(i => { const r = BY[i + '_' + st.year]; return {label: CN[i].zh, href: countryHref(i), segs: segs(r, x => x.gen_twh, TECH.filter(t => t.gen))}; });
    const rowsC = sel.map(i => { const r = BY[i + '_' + st.year]; return {label: CN[i].zh, href: countryHref(i), segs: segs(r, x => x.cap_mw, TECH.filter(t => t.cap))}; });
    stackChart($('#stackGen'), rowsG); stackChart($('#stackCap'), rowsC);
    $('#stackLegend').innerHTML = legendHTML(TECH.map(t => ({label: t.zh + (t.group === 're' ? '（再生）' : '（非再生）'), color: t.color})));
  }

  function full(sel) {
    const nre = NRE;
    const capHead = `<tr><th>國家</th><th>人口</th>${RE.map(t => `<th>${t.zh}<br>MW</th>`).join('')}<th>再生合計<br>MW</th><th>W/人</th>${nre.map(t => `<th>${t.zh}<br>MW</th>`).join('')}<th>非再生合計<br>MW</th><th>再生占<br>容量 %</th><th>非再生占<br>容量 %</th></tr>`;
    const cell = v => v == null ? '<td class="na">—</td>' : `<td>${fmt(v, v < 100 ? 1 : 0)}</td>`;
    const capBody = sel.map(i => { const r = BY[i + '_' + st.year]; if (!r) return '';
      return `<tr><td>${CN[i].zh}</td><td>${fmt(r.pop)}</td>${RE.map(t => cell(r.cap_mw[t.key])).join('')}<td><b>${fmt(r.cap_re_mw, 0)}</b></td><td><b>${fmt(r.wpc, 1)}</b></td>${nre.map(t => cell(r.cap_mw[t.key])).join('')}<td>${fmt(r.cap_nre_mw, 0)}</td><td>${fmt(r.cap_re_share, 1)}</td><td>${r.cap_re_share == null ? '—' : fmt(100 - r.cap_re_share, 1)}</td></tr>`; }).join('');
    const gRE = RE.filter(t => t.gen), gN = NRE.filter(t => t.gen);
    const genHead = `<tr><th>國家</th>${gRE.map(t => `<th>${t.zh}<br>TWh</th>`).join('')}<th>再生合計<br>TWh</th>${gN.map(t => `<th>${t.zh}<br>TWh</th>`).join('')}<th>非再生合計<br>TWh</th><th>再生占<br>發電 %</th><th>非再生占<br>發電 %</th><th>IRENA 再生占比<br>容量 %</th><th>IRENA 再生占比<br>發電 %</th></tr>`;
    const genBody = sel.map(i => { const r = BY[i + '_' + st.year]; if (!r) return '';
      return `<tr><td>${CN[i].zh}</td>${gRE.map(t => cell(r.gen_twh[t.key])).join('')}<td><b>${fmt(r.gen_re_twh, 1)}</b></td>${gN.map(t => cell(r.gen_twh[t.key])).join('')}<td>${fmt(r.gen_nre_twh, 1)}</td><td>${fmt(r.gen_re_share, 1)}</td><td>${r.gen_re_share == null ? '—' : fmt(100 - r.gen_re_share, 1)}</td><td class="${r.irena_cap_share == null ? 'na' : ''}">${fmt(r.irena_cap_share, 1)}</td><td class="${r.irena_gen_share == null ? 'na' : ''}">${fmt(r.irena_gen_share, 1)}</td></tr>`; }).join('');
    $('#full').innerHTML = `<h3>裝置容量（MW）</h3><div class="scroll"><table class="tbl">${capHead}${capBody}</table></div>
      <h3>發電量（TWh）</h3><div class="scroll"><table class="tbl">${genHead}${genBody}</table></div>
      <p class="note">IRENA RESHARE 檔內沒有美國、英國、台灣的國家別資料，故顯示「—」。台灣發電量取自 Ember。</p>`;
  }

  function render() {
    const sel = ordered();
    st.year = +yearSel.value || st.year;
    document.querySelectorAll('[id^=yTag]').forEach(e => e.textContent = st.year + ' 年');
    drawChips(); sync();
    $('#empty').hidden = sel.length > 0; $('#content').hidden = sel.length === 0;
    if (!sel.length) return;
    kpis(sel); rank(sel); tech(sel); matrix(sel); stacks(sel); full(sel);
  }

  yearSel.onchange = render;
  $('#btnAll').onclick = () => { st.sel = validIso.slice(); st.mode = 'multi'; setMode(); render(); };
  $('#btnNone').onclick = () => { st.sel = []; render(); };
  function setMode() { document.querySelectorAll('#modeSeg button').forEach(b => b.classList.toggle('on', b.dataset.m === st.mode)); }
  document.querySelectorAll('#modeSeg button').forEach(b => b.onclick = () => {
    st.mode = b.dataset.m; if (st.mode === 'single' && st.sel.length > 1) st.sel = [st.sel[0]]; setMode(); render(); });
  onResize(render);
  render();
})();
