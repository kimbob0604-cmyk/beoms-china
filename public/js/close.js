// 중화권 마감: 텔레그램 본문 · 지수 · 히트맵(업종별 트리맵) · 52주 신고가 · 업종 · A/H · 원자재·운임 · 뉴스 원문 · 지난 날짜
(async () => {
  MU.shell('close');
  const { esc, num, pm, sgn } = MU;
  const $ = id => document.getElementById(id);
  let X;
  try { X = await MU.get('close/index.json'); } catch (e) { return MU.fail(e); }
  if (!X.latest) { document.querySelector('main').insertAdjacentHTML('afterbegin', '<div class="alert">아직 수집된 날이 없다 — 맥에서 <code>close_run.sh</code> 가 17:40 에 돈다.</div>'); return; }
  const want = new URLSearchParams(location.search).get('d');
  const sel = $('day');
  sel.innerHTML = X.days.map(d => `<option value="${d.date}">${MU.md(d.date)}${d.head ? '' : ''}</option>`).join('');
  sel.value = X.days.some(d => d.date === want) ? want : X.latest;
  sel.onchange = () => { history.replaceState(null, '', `?d=${sel.value}`); load(sel.value); };
  const ch = (v, d = 2) => v == null ? '<span class="muted">–</span>' : `<span class="${sgn(v)}">${v > 0 ? '+' : ''}${num(v, d)}%</span>`;

  // ── 트리맵 (squarified) ──
  function squarify(vals, x, y, w, h) {
    const out = [];
    let rest = vals.slice();
    while (rest.length) {
      const short = Math.min(w, h), worst = r => { const s = r.reduce((a, b) => a + b, 0), mx = Math.max(...r), mn = Math.min(...r); return Math.max(short * short * mx / (s * s), s * s / (short * short * mn)); };
      const row = [rest[0]];
      let i = 1;
      while (i < rest.length && worst([...row, rest[i]]) <= worst(row)) { row.push(rest[i]); i++; }
      const s = row.reduce((a, b) => a + b, 0);
      if (w >= h) { const cw = s / h; let cy = y; row.forEach(v => { out.push([x, cy, cw, v / cw]); cy += v / cw; }); x += cw; w -= cw; }
      else { const rh = s / w; let cx = x; row.forEach(v => { out.push([cx, y, v / rh, rh]); cx += v / rh; }); y += rh; h -= rh; }
      rest = rest.slice(i);
    }
    return out;
  }
  const mix = (a, b, t) => '#' + [0, 2, 4].map(i => Math.round(parseInt(a.slice(i + 1, i + 3), 16) * (1 - t) + parseInt(b.slice(i + 1, i + 3), 16) * t).toString(16).padStart(2, '0')).join('');
  const heatColor = c => { if (c == null) return '#3b4150'; const t = Math.min(1, Math.abs(c) / 4); return Math.abs(c) < 0.1 ? '#4a5060' : mix('#4a5060', c > 0 ? '#e5413a' : '#2f6fe0', 0.3 + 0.7 * t); };
  function heatmap(el, title, rows, F, H = 560) {
    const W = 1000, nm = c => (F.names[c] || {}).ko || (F.names[c] || {}).cn || c;
    const groups = {};
    rows.filter(r => r[2] > 0).forEach(r => { (groups[r[3] || '기타'] ||= []).push(r); });
    const G = Object.entries(groups).map(([k, L]) => ({ k, L: L.sort((a, b) => b[2] - a[2]), cap: L.reduce((a, r) => a + r[2], 0) })).sort((a, b) => b.cap - a.cap);
    const tot = G.reduce((a, g) => a + g.cap, 0);
    const gr = squarify(G.map(g => g.cap / tot * W * H), 0, 0, W, H);
    let svg = '';
    G.forEach((g, i) => {
      const [gx, gy, gw, gh] = gr[i], head = gw > 70 && gh > 40 ? 15 : 0;
      const gchg = g.L.reduce((a, r) => a + r[2] * (r[1] || 0), 0) / g.cap;
      const inner = squarify(g.L.map(r => r[2] / g.cap * gw * (gh - head)), gx, gy + head, gw, gh - head);
      if (head) svg += `<text class="hm-g" x="${gx + 4}" y="${gy + 11}">${esc(g.k)} ${gchg > 0 ? '+' : ''}${gchg.toFixed(2)}%</text>`;
      g.L.forEach((r, j) => {
        const [x, y, w, h] = inner[j], big = Math.min(w, h);
        svg += `<g><title>${esc(nm(r[0]))} (${r[0]}) ${r[1] > 0 ? '+' : ''}${r[1] ?? '–'}% · 시총 ${num(r[2], 0)}B · ${esc(r[4] || '')}</title><rect x="${x + .5}" y="${y + .5}" width="${Math.max(0, w - 1)}" height="${Math.max(0, h - 1)}" fill="${heatColor(r[1])}"/>`;
        if (big > 26 && w > 34) {
          const fs = Math.max(8, Math.min(22, Math.sqrt(w * h) / 6.5)), name = nm(r[0]), maxc = Math.max(2, Math.floor(w / (fs * 0.95)));
          const label = name.length > maxc ? name.slice(0, maxc - 1) + '…' : name;
          svg += `<text class="hm-t" x="${x + w / 2}" y="${y + h / 2 - (h > fs * 2.4 ? fs * 0.15 : -fs * 0.35)}" font-size="${fs}">${esc(label)}</text>`;
          if (h > fs * 2.4) svg += `<text class="hm-v" x="${x + w / 2}" y="${y + h / 2 + fs * 0.95}" font-size="${fs * 0.82}">${r[1] > 0 ? '+' : ''}${r[1] == null ? '–' : r[1].toFixed(2)}%</text>`;
        }
        svg += '</g>';
      });
      svg += `<rect class="hm-gb" x="${gx}" y="${gy}" width="${gw}" height="${gh}"/>`;
    });
    el.innerHTML = `<h2>${title}</h2><div class="ch hm"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}">${svg}</svg></div>
      <p class="note">크기 = 시총, 색 = 등락(빨강 상승 · 파랑 하락, ±4%에서 가장 진함). 업종은 TradingView 분류.</p>`;
  }

  async function load(day) {
    let F;
    try { F = await MU.get(`close/${day}.json`); } catch (e) { return MU.fail(e); }
    MU.built(F.made);
    const nm = c => (F.names[c] || {}).ko || (F.names[c] || {}).cn || c;
    const I = Object.fromEntries(F.idx.map(x => [x.k, x]));
    const B = F.brief || {};
    $('brief').innerHTML = `<h2>텔레그램 본문 <span class="asof">${esc(F.made)} 작성</span></h2>
      ${B.error ? `<div class="alert">글 단계 실패 — 숫자만 보냈다: ${esc(B.error.slice(0, 160))}</div>` : ''}
      ${(B.unverified || []).length ? `<p class="small warn-t">자료에서 못 찾은 % 숫자: ${B.unverified.map(esc).join(', ')} — 확인 필요</p>` : ''}
      <pre class="brief">${esc(B.text || '아직 글이 없다 (close_write.py)')}</pre><button class="btn" id="copy">복사</button>`;
    $('copy').onclick = () => navigator.clipboard?.writeText(B.text || '').then(() => { $('copy').textContent = '복사됨'; });

    const streak = s => !s ? '' : `${Math.abs(s)}일 연속 ${s > 0 ? '상승' : '하락'}`;
    $('idx').innerHTML = `<h2>지수</h2><div class="scroll-x"><table class="tbl"><thead><tr><th>지수</th><th>종가</th><th>등락</th><th>고가</th><th>저가</th><th>연초 대비</th><th class="l">연속</th></tr></thead><tbody>
      ${F.idx.map(x => `<tr><td><b>${esc(x.name)}</b></td><td>${num(x.close, 2)}</td><td>${ch(x.chg)}</td><td class="muted">${num(x.high, 2)}</td><td class="muted">${num(x.low, 2)}</td><td>${ch(x.ytd, 1)}</td><td class="l small ${x.streak > 0 ? 'up' : x.streak < 0 ? 'down' : ''}">${streak(x.streak)}</td></tr>`).join('')}</tbody></table></div>
      <p class="note">${F.traded.hk ? '' : '홍콩 휴장. '}${F.traded.a ? '' : 'A주 휴장. '}지수 종가·등락은 TradingView(과창50은 Sina), 연속·연초는 Sina 일봉.</p>`;
    const br = F.breadth, so = F.south, tw = F.tw;
    $('flow').innerHTML = `<h2>시장폭 · 수급</h2><table class="tbl"><tbody>
      <tr><td>A주 상승 / 하락 / 보합</td><td><span class="up">${num(br.up, 0)}</span> / <span class="down">${num(br.down, 0)}</span> / ${num(br.flat, 0)}</td></tr>
      <tr><td>+9.9% 이상 / −9.9% 이하</td><td>${num(br.lu, 0)} / ${num(br.ld, 0)}</td></tr>
      <tr><td>A주 거래대금 (상하이+선전)</td><td>${br.amt ? num(br.amt / 1e4, 2) + '조 위안' : '–'}</td></tr>
      <tr><td>홍콩 거래대금</td><td>${br.hk_amt ? num(br.hk_amt, 0) + '억 HKD' : '–'}</td></tr>
      <tr><td>남향자금 순매수</td><td>${so && so.net != null ? `<span class="${sgn(so.net)}">${num(so.net, 1)}억위안</span>` : '–'}</td></tr>
      <tr><td>대만 3대 기관 (외국인·투신·자영)</td><td>${tw ? `<span class="${sgn(tw.total)}">${num(tw.total, 1)}</span> (${num(tw.foreign, 1)} · ${num(tw.trust, 1)} · ${num(tw.dealer, 1)})억 대만달러` : '–'}</td></tr>
      ${F.ref.filter(x => x.close != null).map(x => `<tr><td>${esc(x.name)}</td><td>${num(x.close, x.close < 20 ? 4 : 2)} ${ch(x.chg)}</td></tr>`).join('')}
      </tbody></table>`;

    heatmap($('hm-hsi'), `HSI 히트맵 ${ch(I.hsi?.chg)}`, F.heat.hsi, F, 560);
    heatmap($('hm-hstech'), `HSTECH 히트맵 ${ch(I.hstech?.chg)}`, F.heat.hstech, F, 620);
    heatmap($('hm-csi300'), `CSI300 히트맵 ${ch(I.csi300?.chg)} <span class="small muted">상하이 ${pm(I.sh?.chg, 2)} · 창업판 ${pm(I.cyb?.chg, 2)}</span>`, F.heat.csi300, F, 600);

    // 연초 대비 (전년 마지막 종가 = 0)
    const yr = F.date.slice(0, 4), K = [['hstech', 'HSTECH'], ['star50', '과창50'], ['taiex', 'TAIEX'], ['csi300', 'CSI300'], ['hsi', 'HSI']];
    const ser = K.filter(([k]) => F.idx_hist[k]).map(([k, n], i) => {
      const h = F.idx_hist[k], b = h.v[h.d.findLastIndex(d => d < `${yr}-01-01`)];
      const d = [], v = [];
      h.d.forEach((x, j) => { if (x >= `${yr}-01-01` && b) { d.push(x); v.push(+((h.v[j] / b - 1) * 100).toFixed(2)); } });
      return { name: `${n} ${pm(v[v.length - 1], 1)}`, d, v, width: k === 'hstech' ? 2.2 : 1.4 };
    });
    $('ytd').innerHTML = `<h2>연초 대비 수익률</h2><div class="ch"></div>`;
    MChart.line($('ytd').querySelector('.ch'), { series: ser, dec: 0, height: 300, hlines: [{ y: 0, label: '0' }] });

    const hiTable = (side, title, cur) => {
      const h = F.highs[side], el = $(`hi-${side}`);
      if (!h) { el.innerHTML = `<h2>${title}</h2><p class="muted small">휴장</p>`; return; }
      el.innerHTML = `<h2>${title} ${h.list.length}종 <span class="asof">전일 ${h.prev_n}종 중 ${h.kept}종 유지${h.retention != null ? ` · 유지율 ${h.retention}%` : ''}</span></h2>
        <div class="scroll-x"><table class="tbl"><thead><tr><th>종목</th><th>등락</th><th class="l">구분</th><th>시총(B ${cur})</th><th class="l">업종</th><th>이전 최고 종가</th><th>5일</th><th>거래량 배수</th></tr></thead><tbody>
        ${h.list.map(x => `<tr><td><b>${esc(x.name)}</b> <span class="muted small">${x.code}</span></td><td>${ch(x.chg)}</td><td class="l small">${esc(x.kind)}${x.young ? ' · <span class="muted">상장 1년 미만</span>' : ''}</td><td>${num(x.cap, 1)}</td><td class="l small">${esc(x.tag || x.ind)}</td><td class="small">${num(x.prev_max, x.prev_max < 10 ? 3 : 2)} <span class="muted">(${esc(MU.md(x.prev_max_date))})</span></td><td>${ch(x.ret5, 1)}</td><td>${x.rvol == null ? '–' : num(x.rvol, 2) + '배'}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">없음</td></tr>'}
        </tbody></table></div>
        ${h.touch.length ? `<p class="note">장중 신고가 후 미달: ${h.touch.map(x => `${esc(x.name)} ${pm(x.chg, 2)}`).join(', ')}</p>` : ''}
        ${h.lost.length ? `<p class="note">전일 신고가에서 빠짐: ${h.lost.map(x => `${esc(x.name)} ${pm(x.chg, 2)}`).join(', ')}</p>` : ''}
        <p class="note">TradingView 후보 ${h.checked}종(종가가 52주 고가의 90% 이상)을 Sina 일봉으로 종가 검증${h.fails ? ` · 일봉 못 받음 ${h.fails}종` : ''}.</p>`;
    };
    hiTable('hk', '홍콩 52주 신고가', 'HKD');
    hiTable('a', 'A주 52주 신고가', 'CNY');

    const secTable = (side, title) => {
      const S = F.sectors[side], row = x => `<tr><td class="l">${esc(x.ind)}</td><td>${ch(x.chg)}</td><td class="muted">${x.up}/${x.n}</td><td class="l small">${x.lead.map(([c, v]) => `${esc(nm(c))} ${pm(v, 1)}`).join(', ')}</td></tr>`;
      $(`sec-${side}`).innerHTML = `<h2>${title}</h2><div class="scroll-x"><table class="tbl"><thead><tr><th class="l">업종</th><th>시총가중</th><th>상승/종목</th><th class="l">대표 종목</th></tr></thead><tbody>
        <tr class="grp"><td colspan="4">강한 업종</td></tr>${S.slice(0, 8).map(row).join('')}<tr class="grp"><td colspan="4">약한 업종</td></tr>${S.slice(-8).reverse().map(row).join('')}</tbody></table></div>`;
    };
    secTable('hk', '홍콩 업종 (시총 2B HKD 이상)');
    secTable('a', 'A주 업종 (시총 3B CNY 이상)');

    $('ah').innerHTML = `<h2>같은 종목 A/H 비교 <span class="asof">홍콩 소외 여부를 단정하기 전에</span></h2><div class="scroll-x"><table class="tbl"><thead><tr><th>종목</th><th>H</th><th>A</th><th>H − A</th><th>A 시총(B)</th></tr></thead><tbody>
      ${F.ah.map(x => `<tr><td><b>${esc(nm(x.h))}</b> <span class="muted small">${x.h} / ${x.a}</span></td><td>${ch(x.hchg)}</td><td>${ch(x.achg)}</td><td>${ch(x.gap)}</td><td>${num(x.cap, 0)}</td></tr>`).join('')}</tbody></table></div>`;

    // 원자재·운임
    const S = F.series || { cm: {}, fr: {} }, s2 = (o, x = {}) => ({ name: o.name, d: o.d, v: o.v, ...x });
    const cmRow = x => x ? `<tr><td>${esc(x.name)}</td><td>${num(x.last, x.last < 1000 ? 1 : 0)}</td><td>${ch(x.d1)}</td><td>${ch(x.w1, 1)}</td><td>${ch(x.m1, 1)}</td><td>${ch(x.ytd, 1)}</td><td class="muted small">${num(x.lo52, 0)} ~ ${num(x.hi52, 0)}</td><td class="muted small">${esc(MU.md(x.date))}</td></tr>` : '';
    const lc = F.cm.lc;
    $('lc').innerHTML = `<h2>탄산리튬 선물 (광저우, 연속) ${lc ? `<span class="asof">${num(lc.last, 0)}위안/톤 ${pm(lc.d1, 2)}</span>` : ''}</h2><div class="ch"></div>
      <p class="note">광저우선물거래소 LC 연속(주력 월물), Sina 일봉. 52주 ${lc ? `${num(lc.lo52, 0)} ~ ${num(lc.hi52, 0)}` : '–'}위안.</p>`;
    if (S.cm.lc) MChart.line($('lc').querySelector('.ch'), { series: [s2(S.cm.lc, { width: 1.8 })], dec: 0, height: 260 });
    $('cm').innerHTML = `<h2>중국 원자재 선물</h2><div class="ch"></div>
      <div class="scroll-x"><table class="tbl"><thead><tr><th>품목</th><th>종가</th><th>1일</th><th>1주</th><th>1개월</th><th>연초</th><th>52주 범위</th><th></th></tr></thead><tbody>${['lc', 'ps', 'si', 'cu', 'i'].map(k => cmRow(F.cm[k])).join('')}</tbody></table></div>`;
    if (S.cm.ps) MChart.line($('cm').querySelector('.ch'), { series: [s2(S.cm.ps), ...(S.cm.si ? [s2(S.cm.si, { axis: 'r', color: 'var(--c2)', width: 1.3 })] : [])], dec: 0, decR: 0, height: 200, from: `${+F.date.slice(0, 4) - 1}-01-01` });
    const fr = F.fr;
    $('frt').innerHTML = `<h2>컨테이너 운임 SCFI · CCFI <span class="asof">매주 금 발표</span></h2><div class="ch"></div>
      <table class="tbl"><tbody>${['scfi', 'scfi_eu', 'scfi_usw', 'scfi_use', 'ccfi'].filter(k => fr[k]).map(k => `<tr><td>${esc(fr[k].name)}</td><td>${num(fr[k].last, 0)}</td><td>${ch(fr[k].d1)} <span class="muted small">전주 대비</span></td><td class="muted small">${esc(MU.md(fr[k].date))}</td></tr>`).join('')}</tbody></table>
      <p class="note">상해항운교역소. 과거 조회는 로그인이 필요해 2026-11-27 주부터 매주 쌓는다.</p>`;
    if (S.fr.scfi) MChart.line($('frt').querySelector('.ch'), { series: [s2(S.fr.scfi), ...(S.fr.ccfi ? [s2(S.fr.ccfi, { axis: 'r', color: 'var(--c2)' })] : [])], dec: 0, decR: 0, height: 200 });
    $('frt2').innerHTML = `<h2>BDI (건화물 운임) ${fr.bdi ? `<span class="asof">${num(fr.bdi.last, 0)} · 1개월 ${pm(fr.bdi.m1, 1)}</span>` : ''}</h2><div class="ch"></div>`;
    if (S.fr.bdi) MChart.line($('frt2').querySelector('.ch'), { series: [s2(S.fr.bdi, { color: 'var(--c3)' })], dec: 0, height: 260 });

    try {                                   // 페어 (close_pairs.py, 주간)
      const P = await MU.get('close/pairs.json');
      const lagT = k => k ? `${k}주 선행` : '같은 주';
      const row = r => `<tr><td class="l"><b>${esc(r.x)}</b> → ${esc(r.y)}</td><td>${lagT(r.lag)}</td><td class="${sgn(r.r)}">${r.r > 0 ? '+' : ''}${num(r.r, 2)}</td><td class="muted">${num(r.r1, 2)} / ${num(r.r2, 2)}</td><td class="muted">${r.n}</td><td class="muted">${r.q < 0.001 ? '<0.001' : num(r.q, 3)}</td><td class="small">${r.lag ? `${num(r.x_last, 1)} (z ${r.x_z > 0 ? '+' : ''}${num(r.x_z, 1)})` : ''}</td></tr>`;
      const head = '<thead><tr><th class="l">지표 → 대상</th><th>시차</th><th>상관 r</th><th>앞 / 뒤 구간</th><th>주</th><th>q</th><th>지표 최근 주</th></tr></thead>';
      const ok = P.rows.filter(r => r.pass), lead = ok.filter(r => r.lag > 0), co = ok.filter(r => !r.lag), rec = P.rows.filter(r => r.recent), cand = P.rows.filter(r => !r.pass && !r.recent).slice(0, 15);
      $('pairs').innerHTML = `<h2>페어 — 중국 수급·차트 ↔ 국내 지수·섹터 <span class="asof">${esc(P.built)} 계산 · ${esc(MU.md(P.start))}~ 주간</span></h2>
        <p class="sub">주간(금→금) 변화끼리 상관. ${P.n_tests}개 검정 중 다중검정(BH q&lt;0.05)과 앞·뒤 두 구간 같은 부호(|r|≥0.15)를 통과한 것만 위에 둔다 — 통과 ${P.n_pass}개, 그중 선행 ${P.n_lead_pass}개.</p>
        <h3 class="sec-title">선행 (지표가 1~2주 앞섬)</h3>${lead.length ? `<div class="scroll-x"><table class="tbl">${head}<tbody>${lead.map(row).join('')}</tbody></table></div>` : '<p class="small muted">통과한 선행 관계 없음 — 주간 단위에서는 대부분 같은 주에 같이 움직인다.</p>'}
        <h3 class="sec-title">동행 (같은 주에 같이 움직임 — 원인 아님)</h3><div class="scroll-x"><table class="tbl">${head}<tbody>${co.map(row).join('')}</tbody></table></div>
        <h3 class="sec-title">최근 구간에서만 (앞 구간엔 없음 — 새로 생긴 관계이거나 우연)</h3>${rec.length ? `<div class="scroll-x"><table class="tbl">${head}<tbody>${rec.map(row).join('')}</tbody></table></div>` : '<p class="small muted">없음</p>'}
        <h3 class="sec-title">지표별 가장 강한 짝</h3><div class="scroll-x"><table class="tbl">${head}<tbody>${(P.best || []).map(r => row(r).replace('<tr>', `<tr class="${r.pass ? '' : 'muted'}">`)).join('')}</tbody></table></div>
        <details><summary class="small">통과 못 한 상위 후보 ${cand.length}개</summary><div class="scroll-x"><table class="tbl">${head}<tbody>${cand.map(row).join('')}</tbody></table></div></details>
        <p class="note">지표: ${P.xs.map(esc).join(' · ')}. 대상: ${P.ys.map(esc).join(' · ')}. 지표 최근 주의 z = 최근 52주 평균 대비 표준편차 배수.</p>`;
    } catch (e) { $('pairs').innerHTML = '<h2>페어</h2><p class="small muted">아직 계산 전 (close_pairs.py)</p>'; }

    const N = F.news || { items: [] };
    $('news').innerHTML = `<details><summary><b>뉴스 원문</b> <span class="muted small">Sina 7x24, 전일 16:30 이후 ${N.n_all ?? 0}건 중 핵심어 많은 ${N.items.length}건 (중국어)</span></summary>
      <ul class="news">${N.items.map(x => `<li><span class="muted">${esc(x.t)}</span> ${esc(x.x)}</li>`).join('')}</ul></details>`;

    $('arch').innerHTML = `<h2>지난 날짜</h2><div class="scroll-x"><table class="tbl"><thead><tr><th>날짜</th><th>HSI</th><th>HSTECH</th><th>상하이</th><th>창업판</th><th>과창50</th><th>신고가 홍콩</th><th>A주</th><th>유지율</th><th class="l">결론 첫 줄</th></tr></thead><tbody>
      ${X.days.map(d => `<tr class="click${d.date === day ? ' sel' : ''}" data-d="${d.date}"><td>${esc(MU.md(d.date))}</td><td>${ch(d.hsi)}</td><td>${ch(d.hstech)}</td><td>${ch(d.sh)}</td><td>${ch(d.cyb)}</td><td>${ch(d.star50)}</td><td>${d.hk_n ?? '–'}</td><td>${d.a_n ?? '–'}</td><td>${d.a_ret == null ? '–' : d.a_ret + '%'}</td><td class="l small">${esc(d.head || '')}</td></tr>`).join('')}</tbody></table></div>`;
    $('arch').querySelectorAll('tr.click').forEach(tr => tr.onclick = () => { sel.value = tr.dataset.d; sel.onchange(); scrollTo({ top: 0, behavior: 'smooth' }); });
  }
  load(sel.value);
})();
