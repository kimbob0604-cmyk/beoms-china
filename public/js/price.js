// 물가·디플레: CPI·돼지고기 CPI·축산육 기여·돼지 뺀 CPI(추정)·PPI·디플레이터
(async () => {
  MU.shell('price');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('price.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const C = D.cpi, P = D.ppi, G = D.defl, K = D.pork;

  $('sum').innerHTML = `<h2>물가 한눈에 ${use('물가')} ${asof(C.date, 60)}</h2>
    <div class="stat">
      <div><span>CPI (전년비)</span><b>${pm(C.last, 1)}</b> <span>전월 ${pm(C.prev, 1)}</span></div>
      <div><span>돼지고기 CPI</span><b class="${MU.sgn(K.last)}">${pm(K.last, 1)}</b></div>
      <div><span>PPI (전년비)</span><b>${pm(P.last, 1)}</b> <span>전월 ${pm(P.prev, 1)}</span></div>
      <div><span>GDP 디플레이터</span><b>${pm(G.last, 2, '%p')}</b> <span>${esc(G.date.slice(0, 4))}년 ${Math.ceil(+G.date.slice(5, 7) / 3)}분기 누계</span></div>
    </div>
    <div class="read">지금 읽으면 — CPI ${pm(C.last, 1)}로 낮지만, 돼지고기가 ${pm(K.last, 1)} 빠지며 끌어내리고 있다. 돼지를 빼면(가중치 ${K.w}% 가정) CPI 는 약 <b>${pm(K.ex_last, 1)}</b>.
      PPI ${pm(P.last, 1)}·디플레이터 ${pm(G.last, 2, '%p')}로 생산자 물가와 명목 성장은 이미 플러스다 — 남은 디플레 압력은 <b>돼지(공급 과잉)</b> 쪽에 몰려 있다.</div>`;

  $('cpi').innerHTML = `<h2>CPI ${asof(C.date, 60)}</h2><div class="ch"></div>
    <div class="read">지금 읽으면 — 최근 12개월 평균 ${pm(C.avg12, 2)}, 마이너스였던 달 ${C.neg12}번.</div>`;
  MChart.line($('cpi').querySelector('.ch'), { series: [ser(C.series, 'CPI 전년비 (%)')], hlines: [{ y: 0, label: '0' }], dec: 1, height: 220 });

  $('pork').innerHTML = `<h2>돼지고기가 CPI 를 얼마나 끌어내리나 ${asof(K.date, 60)}</h2>
    <p class="sub">통계국 발표문의 축산육 기여(%p)와, 돼지고기 CPI × 가중치 ${K.w}%(추정)로 계산한 돼지 기여.</p>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 돼지고기 ${pm(K.last, 1)} → CPI 기여 약 ${pm(K.est_last, 2, '%p')}(추정). 통계국 발표로는 축산육 전체가 ${pm(K.meat_c_last, 2, '%p')}. 돼지를 뺀 CPI 약 ${pm(K.ex_last, 1)}.</div>
    <p class="note">돼지고기 가중치는 통계국이 공개하지 않는다. 2022년 1월 '돼지고기 −41.6%가 CPI 를 −0.96%p 끌어내림'에서 거꾸로 계산한 약 2.3%를 쓴다(추정). 발표문은 2024년 9월부터 모았다.</p>`;
  MChart.line($('pork').querySelector('.ch'), { series: [ser(K.series, '돼지고기 CPI (%)'), ser(K.est, '돼지 기여 (%p, 추정)', { axis: 'r', color: 'var(--c2)', bars: true }), ser(K.ex, '돼지 뺀 CPI (추정)', { axis: 'r', color: 'var(--c3)' })], hlines: [{ y: 0, label: '0' }], dec: 1, decR: 2, height: 240 });

  $('ppi').innerHTML = `<h2>PPI ${asof(P.date, 60)}</h2><div class="ch"></div>
    <div class="read">지금 읽으면 — ${pm(P.last, 1)}. ${P.neg_run ? `${P.neg_run}개월째 마이너스.` : '플러스로 돌아선 상태 — 에너지 가격 충격의 영향이 크다(ING 등).'}</div>`;
  MChart.line($('ppi').querySelector('.ch'), { series: [ser(P.series, 'PPI 전년비 (%)'), ser(C.series, 'CPI', { color: 'var(--c5)', width: 1.2 })], hlines: [{ y: 0, label: '0' }], dec: 1, height: 220 });

  $('defl').innerHTML = `<h2>GDP 디플레이터 (명목 − 실질) ${asof(G.date, 140)}</h2><div class="ch"></div>
    <div class="read">지금 읽으면 — ${pm(G.last, 2, '%p')}. ${G.last < 0 ? `명목 성장이 실질보다 낮다 — 기업 매출·이익엔 불리한 디플레 국면(${G.neg_q}분기째).` : '명목 성장이 실질보다 높다 — 디플레 국면에서 벗어났다. Macquarie 는 기업이익이 명목 GDP 를 따라간다고 본다.'}</div>
    <p class="note">통계국은 디플레이터를 따로 내지 않는다. 누계 명목 GDP 의 전년비 − 누계 실질 성장률로 계산했다.</p>`;
  MChart.line($('defl').querySelector('.ch'), { series: [ser(G.series, '디플레이터 (%p)')], hlines: [{ y: 0, label: '0' }], dec: 1, height: 220 });
})();
