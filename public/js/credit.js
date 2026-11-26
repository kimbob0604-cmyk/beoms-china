// 신용·정책: 신용 임펄스(대출·사회융자), M1−M2, 신규 대출, 우리 자료로 잰 시차, 금리
(async () => {
  MU.shell('credit');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('credit.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const I = D.imp, G = D.gap, L = D.lead, LG = D.lead_gap, R = D.rates;
  const ev = (e, nm) => MU.evidence([[nm, { ...e, '1개월': { mean: null, base: null }, '3개월': { mean: null, base: null } }]], 'CSI300');

  $('imp').innerHTML = `<h2>신용 임펄스 ${use('신용')} ${asof(I.date, 75)}</h2>
    <p class="sub">(최근 12개월 신규 대출 합 − 그 1년 전 12개월 합) ÷ 최근 4분기 명목 GDP. 플러스 = 신용이 늘어나는 속도가 빨라짐 → 몇 달 뒤 경기를 민다.</p>
    <div class="stat"><div><span>대출 기준</span><b class="${MU.sgn(I.last)}">${pm(I.last, 2, '%')}</b> <span>6개월 전 ${pm(I.prev6, 2, '%')}</span></div>
      <div><span>계산</span><b style="font-size:14px">(${num(I.loans12, 1)} − ${num(I.loans12_prev, 1)}) ÷ ${num(I.gdp4, 1)}</b> <span>조 위안</span></div>
      <div><span>사회융자 기준 (${esc(MU.md(I.tsf_date || ''))})</span><b class="${MU.sgn(I.tsf_last)}">${pm(I.tsf_last, 2, '%')}</b> <span>정부채 포함, 늦음</span></div></div>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 대출 기준 임펄스 <b>${pm(I.last, 2, '%')}</b>: 최근 1년 새 대출이 그 전 1년보다 ${num(I.loans12_prev - I.loans12, 1)}조 위안 적다. 신용이 <b>줄어드는 속도</b>가 ${I.last < I.prev6 ? '더 빨라지고 있다' : '느려지고 있다'}.
      사회융자 기준(정부채 포함)은 ${pm(I.tsf_last, 2, '%')}로 덜 나쁘다 — 2025년 이후 신용 증가분의 대부분이 은행 대출이 아니라 <b>정부채</b>다(EBC 등).</div>
    <p class="note">NY Fed 정의는 사회융자(TSF) 흐름 변화 ÷ GDP. 무료 TSF 가 약 7개월 늦어 대출 기준을 주로 쓰고 TSF 기준은 함께 그린다.</p>`;
  MChart.line($('imp').querySelector('.ch'), { series: [ser(I.series, '대출 기준 (% of GDP)'), ...(I.tsf ? [ser(I.tsf, '사회융자 기준', { color: 'var(--c2)', width: 1.3 })] : [])], hlines: [{ y: 0, label: '0' }], dec: 1, height: 260 });

  $('gap').innerHTML = `<h2>M1 − M2 ${asof(G.date, 75)}</h2>
    <p class="sub">M1(바로 쓸 돈) 증가율 − M2(저축 포함). 플러스로 가면 돈이 예금에서 나와 소비·투자로 움직인다(TS Lombard 가 핵심 선행지표로 씀).</p>
    <div class="stat"><div><span>M1 − M2</span><b class="${MU.sgn(G.last)}">${pm(G.last, 1, '%p')}</b></div><div><span>M1</span><b>${pm(G.m1, 1)}</b></div><div><span>M2</span><b>${pm(G.m2, 1)}</b></div></div>
    <div class="ch"></div>`;
  MChart.line($('gap').querySelector('.ch'), { series: [ser(G.series, 'M1−M2 (%p)')], hlines: [{ y: 0, label: '0' }], dec: 1, height: 200 });

  $('loans').innerHTML = `<h2>신규 위안화 대출 (월) ${asof(D.loans_date, 75)}</h2>
    <div class="stat"><div><span>이번 달</span><b class="${MU.sgn(D.loans_last)}">${num(D.loans_last / 1e4, 2)}조</b> <span>위안</span></div></div>
    <div class="ch"></div>
    <p class="note">마이너스 = 갚은 대출이 새 대출보다 많다(디레버리징). 1·3·6·9월 같은 분기 첫 달·말 달은 계절적으로 크다.</p>`;
  MChart.line($('loans').querySelector('.ch'), { series: [ser(D.loans, '신규 대출 (억 위안)', { bars: true })], hlines: [{ y: 0, label: '0' }], dec: 0, height: 200 });

  const bar = rows => rows.map(x => `<span class="lk${L.best && x.k === L.best.k ? ' on' : ''}" title="${x.k}개월 앞">${x.k}<i style="height:${Math.max(2, (x.r || 0) * 60)}px"></i><small>${num(x.r, 2)}</small></span>`).join('');
  $('lead').innerHTML = `<h2>우리 자료로 잰 시차 — 몇 개월 앞서나</h2>
    <p class="sub">신용 지표를 k 개월 앞으로 밀었을 때 자체 활동지수와의 상관. 2020~2021년(코로나 기저효과)은 뺐다. 하우스들은 '6~9개월'이라고 말한다(공개 근거는 못 찾음).</p>
    <div class="grid2" style="margin:0"><div><b>신용 임펄스 → 활동지수</b> <span class="muted small">가장 높은 시차 ${L.best?.k}개월 (상관 ${num(L.best?.r, 2)})</span><div class="lkrow">${bar(L.rows)}</div></div>
    <div><b>M1−M2 → 활동지수</b> <span class="muted small">가장 높은 시차 ${LG.best?.k}개월 (상관 ${num(LG.best?.r, 2)})</span><div class="lkrow">${bar(LG.rows)}</div></div></div>
    <div class="read">지금 읽으면 — 신용 임펄스는 약 <b>${L.best?.k}개월</b>, M1−M2 는 약 <b>${LG.best?.k}개월</b> 앞선다 — 하우스들이 말하는 6~9개월과 맞는다. 상관 0.4 수준이라 방향을 보는 데 쓰고, 숫자 하나로 맞히려 하지 않는다.
      지금 임펄스가 ${pm(I.last, 2, '%')}라 <b>${L.best?.k}개월 뒤까지 경기는 약한 쪽</b>을 가리킨다.</div>
    <h3 class="sec-title" style="margin-top:14px">과거 근거 — 바닥에서 돌아설 때 CSI300</h3>
    ${ev(D.ev_imp, '신용 임펄스: 0 아래에서 두 달 연속 상승')}${ev(D.ev_gap, 'M1−M2: 0 아래에서 두 달 연속 상승')}
    <p class="note">돌아서는 첫 신호만으로는 CSI300 이 아무 달보다 좋지 않았다 — 반등이 이어지는지(플러스 전환) 함께 본다.</p>`;

  $('rates').innerHTML = `<h2>금리 ${asof(R.date)}</h2>
    <div class="stat"><div><span>국채 10년</span><b>${num(R.cgb10, 2)}%</b> <span>1년 ${pm(R.cgb10_1y, 2, '%p')}</span></div><div><span>국채 2년</span><b>${num(R.cgb2, 2)}%</b></div><div><span>LPR 1년 / 5년</span><b>${num(R.lpr1, 2)} / ${num(R.lpr5, 2)}%</b> <span>${esc(MU.md(R.lpr_date))}</span></div></div>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 국채 10년 ${num(R.cgb10, 2)}%는 명목 성장 기대가 낮다는 뜻이다. LPR 은 정책 금리 신호 — 내리면 완화.</div>`;
  MChart.line($('rates').querySelector('.ch'), { series: [ser(R.series, '국채 10년 (%)'), ser(R.lpr_s, 'LPR 1년 (%)', { color: 'var(--c2)', width: 1.3 })], dec: 2, height: 220 });
})();
