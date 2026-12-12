(function () {
  const iso = $('#iso').dataset.iso, qs = new URLSearchParams(location.search);
  let year = +qs.get('y') || LATEST; if (!D.years.includes(year)) year = LATEST;
  const ys = $('#yearSel'), cs = $('#cSel'); fillYears(ys, year);
  cs.innerHTML = D.countries.map(c => `<option value="${c.iso}">${c.zh}（${c.en}）</option>`).join(''); cs.value = iso;
  cs.onchange = () => location.href = `/country/${cs.value}?y=${ys.value}`;

  function render() {
    year = +ys.value; const r = BY[iso + '_' + year];
    history.replaceState(null, '', '?y=' + year);
    document.querySelectorAll('[id^=y]').forEach(e => { if (/^y\d$/.test(e.id)) e.textContent = year + ' 年'; });
    $('#btnExport').href = `/export.xlsx?c=${iso}&y0=${D.years[0]}&y1=${LATEST}`;
    if (!r) { $('#kpis').innerHTML = ''; return; }
    $('#kpis').innerHTML = [
      ['SDG 7.b.1 再生能源', fmt(r.wpc, 1) + ' W/人', `再生裝置容量 ${fmt(r.cap_re_mw, 0)} MW`],
      ['再生占總裝置容量', fmt(r.cap_re_share, 1) + ' %', `非再生 ${r.cap_re_share == null ? '—' : fmt(100 - r.cap_re_share, 1)} %`],
      ['再生占總發電量', fmt(r.gen_re_share, 1) + ' %', `非再生 ${r.gen_re_share == null ? '—' : fmt(100 - r.gen_re_share, 1)} %`],
      ['人口', fmt(r.pop), r.pop_src]
    ].map(k => `<div class="kpi"><div class="l">${k[0]}</div><div class="v">${k[1]}</div><div class="s">${k[2]}</div></div>`).join('');

    const slc = (kinds, src) => kinds.map(t => ({label: t.zh + (t.group === 're' ? '（再生）' : '（非再生）'), value: src[t.key], color: t.color}));
    pieChart($('#pieReCap'), RE.map(t => ({label: t.zh, value: r.cap_mw[t.key], color: t.color})), {unit: 'MW', d: 0});
    pieChart($('#pieAllCap'), slc(TECH.filter(t => t.cap), r.cap_mw), {unit: 'MW', d: 0});
    pieChart($('#pieGen'), slc(TECH.filter(t => t.gen), r.gen_twh), {unit: 'TWh', d: 1});

    const series = RE.map(t => ({label: t.zh, color: t.color, vals: D.years.map(y => wpcTech(BY[iso + '_' + y], t.key))})).filter(s => s.vals.some(v => v != null));
    lineChart($('#trend'), D.years, series, {unit: 'W/人', d: 1});
    $('#trendLegend').innerHTML = legendHTML(series);

    const T = r.cap_total_mw, G = r.gen_total_twh;
    const row = t => { const c = r.cap_mw[t.key], g = r.gen_twh[t.key];
      return `<tr><td><i style="display:inline-block;width:12px;height:12px;border-radius:3px;background:${t.color};margin-right:8px"></i>${t.zh}</td><td>${t.group === 're' ? '再生' : '非再生'}</td>
      <td>${fmt(c, 1)}</td><td>${c == null || !T ? '—' : fmt(c / T * 100, 1)}</td><td>${t.group === 're' ? fmt(wpcTech(r, t.key), 1) : '—'}</td>
      <td>${t.gen ? fmt(g, 2) : '—'}</td><td>${t.gen && g != null && G ? fmt(g / G * 100, 1) : '—'}</td></tr>`; };
    $('#detail').innerHTML = `<tr><th>能源</th><th>類別</th><th>裝置容量 MW</th><th>占總容量 %</th><th>W/人</th><th>發電量 TWh</th><th>占總發電 %</th></tr>` +
      TECH.map(row).join('') +
      `<tr><td><b>再生合計</b></td><td></td><td><b>${fmt(r.cap_re_mw, 1)}</b></td><td><b>${fmt(r.cap_re_share, 1)}</b></td><td><b>${fmt(r.wpc, 1)}</b></td><td><b>${fmt(r.gen_re_twh, 2)}</b></td><td><b>${fmt(r.gen_re_share, 1)}</b></td></tr>
       <tr><td><b>非再生合計</b></td><td></td><td>${fmt(r.cap_nre_mw, 1)}</td><td>${r.cap_re_share == null ? '—' : fmt(100 - r.cap_re_share, 1)}</td><td>—</td><td>${fmt(r.gen_nre_twh, 2)}</td><td>${r.gen_re_share == null ? '—' : fmt(100 - r.gen_re_share, 1)}</td></tr>
       <tr><td><b>總計</b></td><td></td><td>${fmt(T, 1)}</td><td>100</td><td></td><td>${fmt(G, 2)}</td><td>100</td></tr>`;
    $('#srcNote').innerHTML = `裝置容量來源：${r.cap_src}；人口來源：${r.pop_src}；發電量：Ember。` +
      (r.irena_cap_share != null ? ` IRENA RESHARE 再生占比：容量 ${fmt(r.irena_cap_share, 1)}%、發電 ${fmt(r.irena_gen_share, 1)}%。` : ' IRENA RESHARE 檔內無此國家別資料。') +
      ' 「—」＝來源檔未列出，不代表 0。' + (iso === 'TWN' ? ' 抽蓄水力依能源署分類不屬再生能源，列於非再生。' : '');
  }
  ys.onchange = render; onResize(render); render();
})();
