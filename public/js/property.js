// 부동산: 70개 도시 가격(평균·오른 도시 수), 판매·착공·투자·자금(누계 전년비)
(async () => {
  MU.shell('property');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('property.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const g = k => D[k] || {};
  $('sum').innerHTML = `<h2>부동산 한눈에 ${use('부동산')} ${asof(g('new_yoy').date, 75)}</h2>
    <div class="stat">
      <div><span>70개 도시 신규 주택 (전년비)</span><b class="${MU.sgn(g('new_yoy').last)}">${pm(g('new_yoy').last, 1)}</b> <span>전월비 ${pm(g('new_mom').last, 2)}</span></div>
      <div><span>전월보다 오른 도시</span><b>${num(g('new_up').last, 0)} / 70</b> <span>전달 ${num(g('new_up').prev, 0)}</span></div>
      <div><span>판매 면적 (누계)</span><b class="${MU.sgn(g('sales_area').last)}">${pm(g('sales_area').last, 1)}</b></div>
      <div><span>신규 착공 (누계)</span><b class="${MU.sgn(g('start').last)}">${pm(g('start').last, 1)}</b></div>
    </div>
    <div class="read">지금 읽으면 — 신규 주택가격은 전년보다 ${pm(g('new_yoy').last, 1)}, 70곳 중 ${num(g('new_up').last, 0)}곳만 전월보다 올랐다. 판매 ${pm(g('sales_area').last, 1)}, 착공 ${pm(g('start').last, 1)}, 투자 ${pm(g('inv').last, 1)} — <b>가격보다 물량(착공·투자)이 훨씬 크게 줄고 있다</b>. Citi 는 재고가 30개월 넘게 쌓여 2026년에도 주택투자가 −13% 쯤 될 것으로 봤다.
      바닥 신호는 '오른 도시 수'가 35곳(절반)을 넘는 것.</div>`;
  $('price').innerHTML = `<h2>70개 도시 주택가격</h2><div class="ch"></div><p class="note">도시별 지수(전년 같은 달 = 100)의 단순 평균에서 100을 뺐다. 신규 = 신축 분양, 기존 = 재고 주택.</p>`;
  MChart.line($('price').querySelector('.ch'), { series: [ser(g('new_yoy').series, '신규 전년비 (%)'), ser(g('old_yoy').series, '기존 전년비 (%)', { color: 'var(--c2)' })], hlines: [{ y: 0, label: '0' }], dec: 1, height: 220 });
  $('up').innerHTML = `<h2>전월보다 가격이 오른 도시 수</h2><div class="ch"></div><p class="note">70곳 중. 35곳(절반)을 넘으면 가격 바닥을 지나는 신호로 본다.</p>`;
  MChart.line($('up').querySelector('.ch'), { series: [ser(g('new_up').series, '신규'), ser(g('old_up').series, '기존', { color: 'var(--c2)' })], hlines: [{ y: 35, label: '35곳 = 절반' }], dec: 0, height: 220 });
  const ks = [['inv', '개발투자'], ['start', '신규 착공'], ['sales_area', '판매 면적'], ['sales_val', '판매액'], ['funds', '개발사 조달 자금']];
  $('vol').innerHTML = `<h2>물량 — 투자·착공·판매·자금 (누계 전년비) ${asof(g('inv').date, 75)}</h2>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>지표</th><th>최근 (누계)</th><th>전달</th></tr></thead><tbody>
    ${ks.filter(([k]) => D[k]).map(([k, n]) => `<tr><td><b>${n}</b></td><td class="${MU.sgn(g(k).last)}">${pm(g(k).last, 1)}</td><td class="muted">${pm(g(k).prev, 1)}</td></tr>`).join('')}</tbody></table></div>
    <div class="ch"></div>
    <p class="note">누계(1월부터 그달까지) 전년비라 연초에는 흔들린다. 발표문을 2025년 2월분부터 모았다.</p>`;
  MChart.line($('vol').querySelector('.ch'), { series: ks.filter(([k]) => D[k]).map(([k, n], i) => ser(g(k).series, n, { color: `var(--c${i + 1})` })), hlines: [{ y: 0, label: '0' }], dec: 1, height: 240 });
})();
