(function () {
  const sel = new Set(D.countries.map(c => c.iso));
  const y0 = $('#y0'), y1 = $('#y1'); fillYears(y0, D.years[0]); fillYears(y1, LATEST);
  function draw() {
    $('#chips').innerHTML = D.countries.map(c => `<button class="chip ${sel.has(c.iso) ? 'on' : ''}" data-i="${c.iso}"><i></i>${c.zh}</button>`).join('');
    $('#chips').querySelectorAll('.chip').forEach(b => b.onclick = () => { sel.has(b.dataset.i) ? sel.delete(b.dataset.i) : sel.add(b.dataset.i); draw(); });
    $('#btnExport').href = `/export.xlsx?c=${[...sel].join(',')}&y0=${y0.value}&y1=${y1.value}`;
  }
  y0.onchange = y1.onchange = draw;
  $('#btnAll').onclick = () => { D.countries.forEach(c => sel.add(c.iso)); draw(); };
  $('#btnNone').onclick = () => { sel.clear(); draw(); };
  $('#btnExport').addEventListener('click', e => { if (!sel.size) { e.preventDefault(); alert('請至少選一個國家'); } });
  $('#srcList').innerHTML = Object.values(D.sources).map(s => `<li>${s}</li>`).join('');
  draw();
})();
