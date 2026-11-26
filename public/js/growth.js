// 성장: 자체 활동지수(구성 7개의 z 평균) vs 공식 GDP, 구성요소 표, 바닥 반등 뒤 CSI300
(async () => {
  MU.shell('growth');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('growth.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const A = D.act;
  const word = v => v <= -1 ? '2010년대 평균보다 <b>뚜렷이 약함</b>' : v < -0.3 ? '평균보다 약함' : v < 0.3 ? '평균 근처' : v < 1 ? '평균보다 강함' : '<b>뚜렷이 강함</b>';
  const strong = D.comp.filter(c => c.z >= 0.5).map(c => esc(c.name)), weak = D.comp.filter(c => c.z <= -1).map(c => esc(c.name));
  $('act').innerHTML = `<h2>자체 활동지수 ${use('성장')} ${asof(A.date, 75)}</h2>
    <p class="sub">산업생산·소매·고정투자(당월)·전력·수출 전년비와 제조업·비제조업 PMI 를 2012~2019년 평균·표준편차로 표준화(z)해 평균. 0 = 2010년대 평균 속도.</p>
    <div class="stat"><div><span>이번 달</span><b class="${MU.sgn(A.last)}">${pm(A.last, 2, '')}</b></div><div><span>3개월 평균</span><b class="${MU.sgn(A.last3)}">${pm(A.last3, 2, '')}</b> <span>3개월 전 ${pm(A.prev3, 2, '')}</span></div><div><span>2013년 이후 중 위치</span><b>하위 ${A.pct}%</b></div></div>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 3개월 평균 ${pm(A.last3, 2, '')}: ${word(A.last3)}. 3개월 전(${pm(A.prev3, 2, '')})보다 ${A.last3 > A.prev3 ? '조금 나아졌다' : '나빠졌다'}.
      끌어올리는 것: ${strong.join(', ') || '없음'} / 끌어내리는 것: ${weak.join(', ') || '없음'} — <b>수출만 강하고 안(소비·투자)은 약한</b> 모양이다(Morgan Stanley 의 'K자형' 진단과 같은 그림).</div>
    <p class="note">공식 실질 GDP(누계 전년비, 오른쪽 축)는 매끄럽게 움직이지만 활동지수는 크게 흔들린다 — Rhodium 은 2025년 실제 성장을 2.5~3.0%(공식 5.2%)로 본다. 2020~2021년은 코로나 기저효과로 크게 튄다.</p>`;
  MChart.line($('act').querySelector('.ch'), { series: [ser(A.s3, '활동지수 (3개월 평균)'), ser(A.series, '월', { color: 'var(--c5)', width: 1 }), ser(D.gdp, '실질 GDP (누계, %)', { axis: 'r', color: 'var(--c2)', width: 1.4 })], hlines: [{ y: 0, label: '0 = 2010년대 평균' }], dec: 1, decR: 1, height: 300 });

  $('comp').innerHTML = `<h2>구성요소 — 무엇이 끌고 무엇이 누르나</h2>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>지표</th><th>최근</th><th>2012~19 평균</th><th>z (이번 달)</th><th>z (3개월)</th><th class="l">기준</th></tr></thead><tbody>
    ${D.comp.map(c => `<tr><td><b>${esc(c.name)}</b></td><td>${num(c.last, 1)}</td><td class="muted">${num(c.avg, 1)}</td><td>${MU.zbar(c.z)}<b class="${MU.sgn(c.z)}">${pm(c.z, 2, '')}</b></td><td class="${MU.sgn(c.z3)}">${pm(c.z3, 2, '')}</td><td class="l small muted">${esc(MU.md(c.date))}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">PMI 는 50을 뺀 값으로, 나머지는 전년비(%)로 표준화했다. z 는 ±3에서 자른다. 하우스 구성 중 철도화물(CCAT·리커창 지수)·주택판매·택배(CAP)는 무료 월간 자료가 없어 뺐다.</p>`;

  const E = D.ev_turn;
  $('ev').innerHTML = `<h2>과거 근거 — 활동지수가 0 아래에서 돌아설 때 CSI300</h2>
    ${E ? MU.evidence([['3개월 평균이 0 아래에서 반등 시작', { ...E, '1개월': { mean: null, base: null }, '3개월': { mean: null, base: null } }]], 'CSI300') : ''}
    <div class="read">지금 읽으면 — 반등 시작 뒤 6개월 CSI300 평균 ${pm(E?.['6개월'].mean)} vs 아무 달 ${pm(E?.['6개월'].base)}. <b>경기 지표가 돌아서는 것만으로는 주가를 앞서지 못했다</b> — 주가는 지표보다 먼저 움직인다. 신용 임펄스(신용·정책 탭)가 더 앞선 지표다.</div>`;
})();
