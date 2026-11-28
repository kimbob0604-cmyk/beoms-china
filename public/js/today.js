// 오늘: 국면 다섯 줄 · 인과 사슬 · 자료 신선도
(async () => {
  MU.shell('today');
  const { esc, num, pm } = MU;
  let T, S, H, P;
  try { [T, S, H, P] = await Promise.all(['today.json', 'status.json', 'hog.json', 'price.json'].map(MU.get)); } catch (e) { return MU.fail(e); }
  MU.built(T.built);
  const $ = id => document.getElementById(id);
  $('lines').innerHTML = `<h2>국면 한눈에</h2>
    <table class="tbl"><tbody>${T.lines.map(l => `<tr><td style="width:96px"><b>${esc(l.k)}</b></td><td class="l ${l.tone === 'muted' ? 'muted' : l.tone || ''}">${esc(l.text)}</td><td>${l.tab ? `<a class="lnk small" href="${l.tab}">보기 →</a>` : ''}</td></tr>`).join('')}</tbody></table>`;
  $('lines').insertAdjacentHTML('afterbegin', `<div class="regime">${(T.regime || []).map(a => `<span class="${a.up ? 'up' : 'down'}"><b>${esc(a.k)}</b> ${a.up ? '▲' : '▼'} <small>${esc(a.text)}</small></span>`).join('')}</div>`);
  const sig = document.createElement('section');
  sig.className = 'card';
  sig.innerHTML = `<h2>신호판 — 바뀌면 알림</h2>
    <table class="tbl"><thead><tr><th>신호</th><th>지금</th><th class="l">숫자</th></tr></thead><tbody>${(T.states || []).map(x => `<tr><td><b>${esc(x.k)}</b></td><td>${esc(x.v)}</td><td class="l small muted">${esc(x.detail)}</td></tr>`).join('')}</tbody></table>
    <h3 class="sec-title" style="margin-top:12px">최근 바뀐 것</h3>
    ${(T.log || []).length ? `<ul class="small">${T.log.map(x => `<li>${esc(x.at.slice(5))} · <b>${esc(x.k)}</b>: ${esc(x.from)} → <b>${esc(x.to)}</b> <span class="muted">(${esc(x.detail)})</span></li>`).join('')}</ul>` : '<p class="small muted">아직 없음 — 오늘부터 기록한다.</p>'}`;
  $('lines').after(sig);
  const st = H.ratio.stage || {};
  const step = (t, v, s) => `<div class="cbox"><span>${t}</span><b>${v}</b><small>${s}</small></div>`;
  $('chain').innerHTML = `<h2>인과 사슬 — 지금 숫자로</h2>
    <p class="sub">디시 글의 논리: 모돈이 10~14개월 뒤 출하를, 출하가 돼지값을, 돼지값이 CPI 를 움직인다.</p>
    <div class="chain">
      ${step('능번모돈', `${num(H.sows.last, 0)}만`, `정상의 ${num(H.sows.pct, 1)}% · 전년 ${pm(H.sows.yoy, 1)}`)}<i>→ 10~14개월</i>
      ${step('생돈 현물', `${num(H.spot.last, 2)}위안`, `1년 ${pm(H.spot.c1y, 0)}`)}<i>→</i>
      ${step('저량비', num(H.ratio.last, 2), esc(st.label || ''))}<i>→</i>
      ${step('돼지고기 CPI', pm(P.pork.last, 1), `CPI 기여 약 ${pm(P.pork.est_last, 2, '%p')}`)}<i>→</i>
      ${step('CPI', pm(P.cpi.last, 1), `돼지 빼면 약 ${pm(P.pork.ex_last, 1)}`)}
    </div>
    <div class="read">지금 읽으면 — 사슬의 앞쪽(모돈)은 이미 줄기 시작했고, 뒤쪽(돼지값·돼지고기 CPI)은 아직 바닥권이다. 글의 시차대로면 <b>모돈 감소(2026년)가 2027년 출하 감소로</b> 이어질 차례 — 선물 곡선도 2027년 하반기 반등을 가격에 넣고 있다.</div>`;
  const jobs = Object.entries(S.jobs).filter(([k]) => k !== 'build');
  $('status').innerHTML = `<h2>자료 상태</h2>
    <table class="tbl"><thead><tr><th>수집</th><th>시각</th><th class="l">결과</th></tr></thead><tbody>${jobs.map(([k, j]) => `<tr><td>${esc(k)}</td><td>${esc(j.at.slice(5, 16))}</td><td class="l small ${j.ok ? '' : 'down'}">${esc(j.msg)}</td></tr>`).join('')}</tbody></table>
    ${S.stale.length ? `<p class="small" style="margin-top:8px"><b>늦은 자료</b>: ${S.stale.map(x => `${esc(x.name)} (${esc(MU.md(x.asof))})`).join(' · ')} — 무료 출처가 멈춘 것들로, 다른 출처를 찾는 중.</p>` : ''}`;
})();
