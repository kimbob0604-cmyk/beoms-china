// 페어·상관: 유의한 선행 관계(지금 값으로 본 함의) · 유의한 방향 신호 · 전체 표 · 방법
(async () => {
  MU.shell('pairs');
  const { num, esc, pm } = MU;
  let D;
  try { D = await MU.get('pairs.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const by = Object.fromEntries(D.rows.map(r => [r.ind + '|' + r.asset, r]));
  const P = D.picks.map(k => by[k]), SP = D.splits.map(k => by[k]);
  const lagBars = r => `<div class="lkrow">${r.lags.map(l => `<span class="lk${l.k === r.best_k ? ' on' : ''}" title="${l.k}개월">${l.k}<i style="height:${Math.max(2, Math.abs(l.r || 0) * 60)}px;${(l.r || 0) < 0 ? 'background:var(--down)' : ''}"></i></span>`).join('')}</div>`;
  const imp = r => { const m = r.implied; if (!m) return ''; return m.value != null
      ? `→ <b>${esc(m.when.replace('-', '년 '))}월쯤 ${esc(m.what)} 약 ${pm(m.value, 1, r.unit === '%p' && m.what.includes('국채') ? '%p' : '%')}</b> (지금 ${pm(m.now, 1)}, ${esc(m.dir)})`
      : `→ <b>${esc(m.what)} ${esc(m.dir)} 쪽</b> <span class="muted small">(${esc(m.note)})</span>`; };
  $('picks').innerHTML = `<h2>강한 선행 관계 — ${P.length}개 (텔레그램에 매번 실림)</h2>
    <p class="sub">기준: 실효 표본(1년 변화율끼리 겹치는 12개월을 보정)으로 p&lt;${D.rule.p}, |상관| ≥ ${D.rule.r}, 2012~18·2019~ 두 구간 모두 같은 방향(|상관| ≥ ${D.rule.half}), ${D.rule.n}개월 이상, ${D.rule.k}개월 이상 앞섬.</p>
    ${P.map((r, i) => `<div class="pk"><div class="pk-h"><b>${esc(r.text)}</b> <span class="muted small">p=${num(r.p, 3)} · 두 구간 ${pm(r.early, 2, '')} / ${pm(r.late, 2, '')} · ${r.n}개월</span></div>
      <div class="pk-b"><div>${lagBars(r)}<p class="small muted">시차별 상관 (오른쪽 = 지표가 앞섬, 왼쪽 = 지수가 앞섬)</p></div><div class="ch" id="pk${i}"></div></div>
      <div class="read">지금 읽으면 — ${imp(r)}</div></div>`).join('') || '<p class="muted">없음</p>'}`;
  P.forEach((r, i) => { const s = D.series[r.ind + '|' + r.asset]; if (!s) return;
    const k = r.best_k, lead = k > 0 ? 'x' : 'y', name = k > 0 ? r.ind : r.asset;
    const shift = o => ({ d: o.d.map(d => { const t = new Date(d); t.setMonth(t.getMonth() + Math.abs(k)); return t.toISOString().slice(0, 10); }), v: o.v });
    MChart.line($(`pk${i}`), { series: [{ name: `${k > 0 ? r.asset + ' 1년 변화' : r.ind}`, ...(k > 0 ? s.y : s.x) }, { name: `${name} (${Math.abs(k)}개월 앞으로 밂)`, ...shift(lead === 'x' ? s.x : s.y), axis: 'r', color: 'var(--c2)' }], dec: 1, decR: 1, height: 200 }); });
  $('splits').innerHTML = `<h2>참고 — 방향 신호 (지표가 3개월 오를 때 vs 내릴 때, 다음 6개월)</h2>
    <p class="sub">겹치지 않게 6개월마다 한 번씩만 뽑아 웰치 t 검정 p&lt;0.05. 104쌍을 한꺼번에 시험하면 우연히 5개쯤은 통과하는 수준이라 <b>텔레그램에는 싣지 않는다</b>.</p>
    <div class="scroll-x"><table class="tbl"><thead><tr><th>지표 → 지수</th><th>오를 때</th><th>내릴 때</th><th>p</th><th>지금 지표 3개월</th><th class="l">지금 읽으면</th></tr></thead><tbody>
    ${SP.map(r => { const up = r.now_d3 > 0, v = up ? r.up6 : r.dn6; return `<tr><td><b>${esc(r.ind)}</b> → ${esc(r.asset)}</td><td class="${MU.sgn(r.up6)}">${pm(r.up6, 1)}</td><td class="${MU.sgn(r.dn6)}">${pm(r.dn6, 1)}</td><td>${num(r.p_split, 3)}</td><td>${up ? '오름' : '내림'} (${pm(r.now_d3, 2, '')})</td><td class="l small">과거 이럴 때 ${esc(r.asset)} 6개월 평균 <b>${pm(v, 1)}</b></td></tr>`; }).join('')}</tbody></table></div>`;
  const rows = D.rows.slice().sort((a, b) => Math.abs(b.best_r) - Math.abs(a.best_r));
  $('all').innerHTML = `<h2>전체 ${rows.length}쌍</h2><div class="scroll-x" style="max-height:520px;overflow:auto"><table class="tbl"><thead><tr><th>지표</th><th>지수</th><th>동시 상관</th><th>가장 큰 상관 (시차)</th><th>p</th><th>앞 / 뒤 구간</th><th>지금 → 6개월 상관</th><th>골라짐</th></tr></thead><tbody>
    ${rows.map(r => `<tr><td>${esc(r.ind)}</td><td class="small">${esc(r.asset)}</td><td>${pm(r.r0, 2, '')}</td><td><b>${pm(r.best_r, 2, '')}</b> <span class="muted small">(${r.best_k > 0 ? '지표 ' + r.best_k + '개월 앞' : r.best_k < 0 ? '지수 ' + (-r.best_k) + '개월 앞' : '동시'})</span></td><td>${num(r.p, 3)}</td><td class="small">${pm(r.early, 2, '')} / ${pm(r.late, 2, '')}</td><td>${pm(r.lvl6, 2, '')}</td><td>${r.pick ? '✓' : r.pick_split ? '방향' : ''}</td></tr>`).join('')}</tbody></table></div>`;
  $('how').innerHTML = `<h2>읽는 법</h2><ul class="small">
    <li><b>동시 상관</b>: 지표와 지수 1년 변화율이 같은 달에 같이 움직이는 정도.</li>
    <li><b>시차</b>: 지표를 k 개월 밀었을 때 상관이 가장 큰 곳. '지수가 앞섬'이면 지수(KOSPI·구리 등)를 보면 몇 달 뒤 중국 지표가 보인다는 뜻.</li>
    <li><b>p</b>: 1년 변화율은 이웃한 달끼리 11개월이 겹쳐 표본이 부풀려진다 — 실효 표본을 n/12 로 줄여 계산했다. 그래서 상관 0.5 대도 겨우 통과한다.</li>
    <li><b>다중 검정</b>: 104쌍을 한꺼번에 시험해 우연히 통과하는 것을 걸러 내는 보정(Benjamini–Hochberg)을 하면 하나도 남지 않는다. 그래서 '증명된 관계'가 아니라 <b>두 시기(2012~18, 2019~)에서 똑같이 반복되고 경제적으로 말이 되는</b> 강한 관계만 골랐다.</li>
    <li><b>짐작</b>: 앞서는 쪽의 지금 값을 과거 직선에 넣은 값. 지금 값이 과거 범위(5~95%) 밖이면 숫자 대신 방향만 쓴다.</li>
    <li>CSI300·항셍은 어떤 거시 지표와도 상관이 약했다 — 본토 주식은 경기 숫자보다 정책·유동성으로 움직인다.</li></ul>`;
})();
