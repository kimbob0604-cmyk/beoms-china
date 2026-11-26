// 시장: 지수·위안화·국채 표, CSI300·항셍테크, 위안화
(async () => {
  MU.shell('market');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('market.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  $('tbl').innerHTML = `<h2>한눈에 ${use('시장')}</h2>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>종목</th><th>최근</th><th>1개월</th><th>3개월</th><th>1년</th><th>3년 고점 대비</th><th></th></tr></thead><tbody>
    ${D.rows.map(x => { const u = x.diff ? '%p' : '%'; return `<tr><td><b>${esc(x.name)}</b></td><td>${num(x.last, x.k === 'px:cny' ? 3 : 2)}</td><td class="${MU.sgn(x.c1m)}">${pm(x.c1m, x.diff ? 2 : 1, u)}</td><td class="${MU.sgn(x.c3m)}">${pm(x.c3m, x.diff ? 2 : 1, u)}</td><td class="${MU.sgn(x.c1y)}">${pm(x.c1y, x.diff ? 2 : 1, u)}</td><td>${x.hi == null ? '' : pm(x.hi, 0)}</td><td class="muted small">${esc(MU.md(x.date))}</td></tr>`; }).join('')}</tbody></table></div>
    <p class="note">위안/달러는 오르면 위안 약세. 국채는 금리(%) 차이.</p>`;
  $('csi').innerHTML = `<h2>CSI300 · 항셍테크</h2><div class="ch"></div>`;
  MChart.line($('csi').querySelector('.ch'), { series: [ser(D.csi, 'CSI300'), ...(D.hstech ? [ser(D.hstech, '항셍테크', { axis: 'r', color: 'var(--c2)', width: 1.3 })] : [])], dec: 0, decR: 0, height: 240 });
  $('cny').innerHTML = `<h2>위안/달러</h2><div class="ch"></div>`;
  if (D.cny) MChart.line($('cny').querySelector('.ch'), { series: [ser(D.cny, '위안/달러')], dec: 3, height: 240 });
})();
