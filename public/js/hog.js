// 돼지 사이클: 저량비·손익·모돈·바닥 4조건·선물 곡선·자돈·과거 사이클·양돈주
(async () => {
  MU.shell('hog');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('hog.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const R = D.ratio, SP = D.spot, SW = D.sows, F = D.fut;
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const st = R.stage || {};
  const far = F.far;
  const farGap = far ? (far.c / 1000 / SP.last - 1) * 100 : null;

  // 요약
  $('sum').innerHTML = `<h2>지금 어디쯤인가 ${use('돼지')} ${asof(R.date)}</h2>
    <div class="stat">
      <div><span>저량비 (돼지 ÷ 옥수수)</span><b class="${st.n >= 2 ? 'down' : ''}">${num(R.last, 2)}</b> <span>${esc(st.label || '')}</span></div>
      <div><span>생돈 현물 (외삼원)</span><b>${num(SP.last, 2)}</b> <span>위안/kg · 1년 ${pm(SP.c1y, 0)}</span></div>
      <div><span>능번모돈</span><b>${num(SW.last, 0)}만</b> <span>정상의 ${num(SW.pct, 1)}% · 전년 ${pm(SW.yoy, 1)}</span></div>
      <div><span>선물 원월물 (${far ? esc(far.m.slice(2).replace('-', '/')) : '–'})</span><b>${far ? num(far.c / 1000, 1) : '–'}</b> <span>현물 대비 ${pm(farGap, 0)}</span></div>
    </div>
    <div class="read">지금 읽으면 — 저량비 <b>${num(R.last, 2)}</b>로 <b>${esc(st.label || '')}</b>: ${esc(st.text || '')}.
      모돈은 정상 보유량의 ${num(SW.pct, 1)}%(${esc(SW.zone)})이고 전년보다 ${pm(SW.yoy, 1)} 줄었다 — 글의 논리대로면 10~14개월 뒤 출하가 줄어든다.
      ${far ? `선물 시장은 ${esc(far.m.replace('-', '년 '))}월물을 ${num(far.c / 1000, 1)}위안으로 매겨 <b>현물보다 ${pm(farGap, 0)}</b> 높다 — 시장은 내년 하반기 반등을 이미 가격에 넣고 있다.` : ''}</div>`;

  // 저량비
  $('ratio').innerHTML = `<h2>저량비와 정부 경보 단계 ${use('돼지')} ${asof(R.date)}</h2>
    <p class="sub">생돈 현물가 ÷ 옥수수 가격. 6 = 업계 평균 손익분기, 5.5 = 대기업 손익분기, 5 미만 = 정부 경보·비축 수매(글·조사 기준).</p>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — ${num(R.last, 2)}로 ${esc(st.label || '')} 구간. ${esc(R.since.slice(0, 4))}년 이후 최저 ${num(R.min, 2)}(${esc(MU.md(R.min_d))}), 최고 ${num(R.max, 2)}(${esc(MU.md(R.max_d))}).
      공식 주간값은 ${esc(MU.md(R.off_date || ''))}(${num(R.off_last, 2)})에서 멈춰, 그 뒤는 <b>현물 ÷ 옥수수로 직접 계산</b>한다 — 겹치는 ${R.n_both}주 동안 계산값과 공식값 차이는 평균 ${pm(R.bias, 2, '')}.</div>
    <h3 class="sec-title" style="margin-top:12px">저량비 5 미만에 들어간 날 뒤 무위안 주가</h3>
    <table class="tbl"><thead><tr><th>날짜</th><th>저량비</th><th>6개월 뒤</th><th>12개월 뒤</th></tr></thead><tbody>
    ${R.ev.map(e => `<tr><td>${esc(MU.md(e.d))}</td><td>${num(e.ratio, 2)}</td><td class="${MU.sgn(e.mu6)}">${pm(e.mu6, 0)}</td><td class="${MU.sgn(e.mu12)}">${pm(e.mu12, 0)}</td></tr>`).join('')}</tbody></table>
    <p class="note">90일 안의 반복은 한 번으로 셌다. 표본이 적고(2020년 이후) 결과가 엇갈린다 — 저량비만으로는 매수 신호가 아니었다. 글쓴이도 '바닥권 분할 매수'를 권했다.</p>`;
  MChart.line($('ratio').querySelector('.ch'), { series: [ser(R.series, '저량비')], hlines: R.lines.map(([y, l]) => ({ y, label: `${y} ${l}` })), dec: 2, height: 240 });

  // 양돈 손익 (가정 조절)
  const M = D.margin;
  const costs = Object.entries(M.rows);
  $('margin').innerHTML = `<h2>양돈 손익 — 두당 얼마 남나 <span class="sd-badge">계산 · 가정 조절</span></h2>
    <p class="sub">두당 손익 = (현물가 − 완전원가) × 출하 체중. 값을 바꾸면 다시 계산된다.</p>
    <div class="mg-in">
      <label>현물가 <input type="number" step="0.1" data-k="p" value="${M.price}"> 위안/kg</label>
      <label>출하 체중 <input type="number" step="1" data-k="w" value="${M.weight}"> kg</label>
      ${costs.map(([k, v], i) => `<label>${esc(k)} <input type="number" step="0.1" data-k="c${i}" value="${v.cost}"> 위안/kg</label>`).join('')}
    </div>
    <table class="tbl" id="mg-out"><thead><tr><th>누구</th><th>원가</th><th>kg당</th><th>두당</th></tr></thead><tbody></tbody></table>
    <p class="note">무위안 원가 11.5위안(2026년 9월 '11.5 미만')·원스 12.1위안(2026 상반기)은 회사 공시를 증권사가 인용한 값. 업계 평균 13.5위안은 '자번자양 두당 −359위안(돈가 9.10위안)'에서 거꾸로 계산한 <b>추정</b>이다.</p>`;
  const mg = () => {
    const v = k => parseFloat($('margin').querySelector(`[data-k="${k}"]`).value);
    const p = v('p'), w = v('w');
    $('mg-out').querySelector('tbody').innerHTML = costs.map(([k], i) => { const c = v(`c${i}`), kg = p - c; return `<tr><td>${esc(k)}</td><td>${num(c, 1)}</td><td class="${MU.sgn(kg)}">${pm(kg, 2, '')}</td><td class="${MU.sgn(kg)}"><b>${pm(kg * w, 0, '위안')}</b></td></tr>`; }).join('');
  };
  $('margin').addEventListener('input', mg); mg();

  // 모돈
  $('sows').innerHTML = `<h2>능번모돈 — 10~14개월 뒤 공급 ${use('돼지')} ${asof(SW.date, 75)}</h2>
    <div class="stat"><div><span>존란</span><b>${num(SW.last, 0)}만 두</b> <span>전년 ${pm(SW.yoy, 1)}</span></div><div><span>정상 보유량 대비</span><b>${num(SW.pct, 1)}%</b> <span>${esc(SW.zone)}</span></div></div>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 정상 보유량 ${num(SW.normal, 0)}만 두의 ${num(SW.pct, 1)}%. 녹색(92~103%) 안이지만 전년보다 ${pm(SW.yoy, 1)} 줄어 <b>감산이 진행 중</b>이다. 2026년 5월에 정상 보유량이 3,750만으로 낮아졌다(3,650만 설도 있음 — 원문 확인 필요).</div>
    <p class="note">무료 출처(玄田)가 2025년 10월에서 멈춰, 최근 값은 <code>inputs/sows.csv</code> 에 발표 값을 넣는다(지금 ${SW.stale_days}일 전 값). 2025년 이전은 연말 값만 있어 선이 성글다.</p>`;
  MChart.line($('sows').querySelector('.ch'), { series: [ser(SW.series, '능번모돈 (만 두)')], hlines: [{ y: SW.normal, label: '정상 보유량' }, { y: SW.normal * 0.92, label: '92%' }], dec: 0, height: 200 });

  // 바닥 4조건
  $('bottom4').innerHTML = `<h2>바닥 확인 4조건 (중국 증권사 틀)</h2>
    <p class="sub">대유선물·太平洋 등이 '감산이 실제로 공급을 줄이는지' 확인할 때 같이 보는 네 가지.</p>
    ${D.bottom4.map(x => `<div class="cond${x.on ? ' on' : ''}"><i class="dot"></i><span class="nm">${esc(x.name)}</span><span class="val">${x.on == null ? '<span class="muted">' + esc(x.val) + '</span>' : esc(x.val)}</span></div>`).join('')}
    <div class="read">지금 읽으면 — 확인되는 건 ${D.bottom4.filter(x => x.on).length}/4(모돈 감소). 나머지 셋은 무료 자료가 없어 비워 뒀다 — 3단계에서 증권사 주간 기사 숫자를 손으로 넣는 칸을 만든다.</div>`;

  // 선물 곡선
  const curve = F.curve || [];
  $('fut').innerHTML = `<h2>생돈 선물 — 시장이 보는 앞날 ${use('돼지')} ${asof(F.lh_date)}</h2>
    <div class="stat"><div><span>주력 (LH)</span><b>${num(F.lh / 1000, 2)}</b> <span>위안/kg</span></div><div><span>베이시스 (선물 − 현물)</span><b class="${MU.sgn(F.basis)}">${pm(F.basis, 2, '')}</b></div></div>
    <table class="tbl"><thead><tr><th>월물</th><th>가격</th><th>현물 대비</th><th>거래량</th></tr></thead><tbody>
    ${curve.map(x => `<tr><td>${esc(x.m.replace('-', '년 '))}월</td><td>${num(x.c / 1000, 2)}</td><td class="${MU.sgn(x.c / 1000 - SP.last)}">${pm((x.c / 1000 / SP.last - 1) * 100, 0)}</td><td class="muted">${x.v.toLocaleString()}</td></tr>`).join('')}</tbody></table>
    <div class="read">지금 읽으면 — 가까운 월물은 현물 근처, 먼 월물로 갈수록 높다(우상향 곡선). <b>시장은 감산 효과가 2027년 하반기에 나온다고 본다.</b> 곡선이 평평해지면 반등 기대가 꺼지는 신호다.</div>`;

  // 자돈·비축 (농업농촌부 주간 집무시장 — 전국 500개 현)
  const PG = D.piglet, MO = D.moa;
  $('piglet').innerHTML = `<h2>자돈 가격·재입식 열기 ${PG ? asof(PG.date, 14) : ''}</h2>
    <p class="sub">자돈(새끼 돼지) 값이 생돈보다 빨리 오르면 농가가 다시 사육을 늘린다는 뜻 — 감산이 끝나 가는 신호. ${esc(PG?.src || '')} 자료.</p>
    ${MO ? `<div class="stat"><div><span>자돈</span><b>${num(MO.piglet, 2)}</b> <span>위안/kg · 1년 ${pm(PG?.c1y, 0)}</span></div><div><span>자돈 ÷ 생돈</span><b>${num(MO.pr, 2)}배</b></div><div><span>생돈 ÷ 옥수수 (농업농촌부)</span><b>${num(MO.gr, 2)}</b></div></div>` : ''}
    <div class="ch"></div>
    <table class="tbl"><thead><tr><th>비축 공고일</th><th>물량 (만 t)</th></tr></thead><tbody>${D.reserve.slice(-4).reverse().map(x => `<tr><td>${esc(MU.md(x.d))}</td><td>${num(x.v, 2)}</td></tr>`).join('')}</tbody></table>
    <p class="note">농업농촌부 사이트는 미국 서버에서 막혀 맥이 하루 두 번 받아 올린다. 비축 수매 공고는 무료 출처가 8월에서 멈춰 다른 출처를 찾는 중.</p>`;
  if (MO) MChart.line($('piglet').querySelector('.ch'), { series: [ser(MO.pr_s, '자돈 ÷ 생돈 (배)'), ser(PG.series, '자돈 (위안/kg)', { axis: 'r', color: 'var(--c5)', width: 1.2 })], dec: 2, decR: 1, height: 180 });

  // 과거 사이클
  $('cycle').innerHTML = `<h2>과거 사이클 — 바닥에서 1년 뒤</h2>
    <p class="sub">주간 돈가(2015~)에서 앞뒤 반년 안의 최저점을 사이클 바닥으로 잡고, 그 뒤 돈가와 무위안 주가를 봤다.</p>
    <div class="ch"></div>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>바닥</th><th>돈가</th><th>26주 뒤 돈가</th><th>52주 뒤 돈가</th><th>무위안 6개월</th><th>무위안 12개월</th></tr></thead><tbody>
    ${D.bottoms.map(b => `<tr><td>${esc(MU.md(b.d))}</td><td>${num(b.p, 2)}</td><td class="${MU.sgn(b.p26)}">${pm(b.p26, 0)}</td><td class="${MU.sgn(b.p52)}">${pm(b.p52, 0)}</td><td class="${MU.sgn(b.mu26)}">${pm(b.mu26, 0)}</td><td class="${MU.sgn(b.mu52)}">${pm(b.mu52, 0)}</td></tr>`).join('')}</tbody></table></div>
    <div class="read">지금 읽으면 — 바닥 뒤 1년 무위안은 ${D.bottoms.filter(b => b.mu52 != null).length}번 중 ${D.bottoms.filter(b => b.mu52 > 0).length}번 올랐다. 다만 바닥은 <b>지나고 나서야</b> 알 수 있다(표의 바닥은 뒤 반년까지 보고 정한 것). 이번 사이클 최저는 ${esc(MU.md(D.bottoms.at(-1)?.d || ''))} ${num(D.bottoms.at(-1)?.p, 2)}위안.</div>`;
  MChart.line($('cycle').querySelector('.ch'), { series: [ser(D.wk, '주간 돈가 (위안/kg)'), ser(D.mu, '무위안 주가', { axis: 'r', color: 'var(--c5)', width: 1.2 })], dec: 1, decR: 0, height: 280 });

  // 양돈주
  const S = D.stocks;
  $('stocks').innerHTML = `<h2>양돈주 ${use('시장')}</h2>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>종목</th><th>종가</th><th>1개월</th><th>3개월</th><th>1년</th><th>3년 고점 대비</th></tr></thead><tbody>
    ${Object.values(S).map(x => `<tr><td><b>${esc(x.name)}</b></td><td>${num(x.last, 2)}</td><td class="${MU.sgn(x.c1m)}">${pm(x.c1m)}</td><td class="${MU.sgn(x.c3m)}">${pm(x.c3m)}</td><td class="${MU.sgn(x.c1y)}">${pm(x.c1y)}</td><td class="${MU.sgn(x.hi)}">${pm(x.hi, 0)}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">증권사 밸류 기준: 업종 PBR 밴드(신만 양돈 3.2배, 11/7)·두당 시가총액 2,000위안 미만 = 저위(CITIC). 두 값은 2단계에서 계산해 넣는다.</p>`;

  $('rules').innerHTML = `<h2>읽는 법·기준값</h2>
    <table class="tbl"><thead><tr><th>지표</th><th class="l">무엇을 말하나</th><th class="l">기준</th></tr></thead><tbody>
    <tr><td><b>능번모돈</b></td><td class="l small">새끼를 낳는 어미 돼지 수. 10~14개월 뒤 출하량을 정한다</td><td class="l small">정상 보유량 3,750만(2026-05), 녹색 92~103%, 황색 88~92%·103~106%</td></tr>
    <tr><td><b>저량비</b></td><td class="l small">돼지값 ÷ 옥수수값. 사료비 대비 돼지값 = 양돈 수익성</td><td class="l small">6 업계 손익분기 · 5.5 대기업 · 5 미만 정부 경보·수매</td></tr>
    <tr><td><b>완전원가</b></td><td class="l small">상장사가 돼지 1kg 을 키우는 데 드는 돈</td><td class="l small">무위안 11.5 · 원스 12.1위안/kg</td></tr>
    <tr><td><b>선물 곡선</b></td><td class="l small">월물별 가격 = 시장이 보는 미래 돼지값</td><td class="l small">우상향 = 반등 기대</td></tr>
    <tr><td><b>4년 사이클</b></td><td class="l small">값 오름 → 모돈 증가 → 1년 뒤 공급 급증 → 폭락 → 적자 → 감산 → 1년 뒤 공급 감소 → 반등</td><td class="l small">이번 적자 기간 약 14개월(과거 9~12개월)</td></tr>
    </tbody></table>`;
})();
