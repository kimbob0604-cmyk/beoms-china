// 대외·원자재: 수출·수입(내수 대리), BDI·컨테이너 운임, 철근 가격·재고
(async () => {
  MU.shell('external');
  const { num, use, asof, esc, pm } = MU;
  let D;
  try { D = await MU.get('external.json'); } catch (e) { return MU.fail(e); }
  MU.built(D.built);
  const $ = id => document.getElementById(id);
  const ser = (o, name, x = {}) => ({ name, d: o.d, v: o.v, ...x });
  const X = D.exports, M = D.imports;
  $('trade').innerHTML = `<h2>수출·수입 (달러, 전년비) ${use('대외')} ${asof(X.date, 75)}</h2>
    <div class="stat"><div><span>수출</span><b class="${MU.sgn(X.last)}">${pm(X.last, 1)}</b> <span>3개월 평균 ${pm(X.avg3, 1)}</span></div><div><span>수입</span><b class="${MU.sgn(M.last)}">${pm(M.last, 1)}</b> <span>3개월 평균 ${pm(M.avg3, 1)}</span></div></div>
    <div class="ch"></div>
    <div class="read">지금 읽으면 — 수출 ${pm(X.last, 1)}·수입 ${pm(M.last, 1)}. 수출이 성장의 거의 유일한 엔진이다(성장 탭: 수출만 z 플러스). 수입 급증은 에너지·원자재 가격 상승(PPI +)과 AI 장비 수입이 섞여 있을 수 있어, <b>물량이 아니라 금액</b>이라는 점을 감안한다.</div>
    <p class="note">원자재 수입 물량(원유·철광석·구리)은 해관 표를 직접 읽어야 해서 다음 단계에서 넣는다.</p>`;
  MChart.line($('trade').querySelector('.ch'), { series: [ser(X.series, '수출 (%)'), ser(M.series, '수입 (%)', { color: 'var(--c2)' })], hlines: [{ y: 0, label: '0' }], dec: 0, height: 240 });
  const row = (o, nm, u = '') => o ? `<tr><td><b>${nm}</b></td><td>${num(o.last, 0)}${u}</td><td class="${MU.sgn(o.c1m)}">${pm(o.c1m)}</td><td class="${MU.sgn(o.c3m)}">${pm(o.c3m)}</td><td class="${MU.sgn(o.c1y)}">${pm(o.c1y)}</td><td class="muted small">${esc(MU.md(o.date))}</td></tr>` : '';
  const head = '<div class="scroll-x"><table class="tbl"><thead><tr><th>지표</th><th>최근</th><th>1개월</th><th>3개월</th><th>1년</th><th></th></tr></thead><tbody>';
  $('freight').innerHTML = `<h2>운임</h2>${head}${row(D.bdi, '발틱 건화물 (BDI)')}${row(D.ec, '컨테이너 운임 선물 (유럽선)')}</tbody></table></div><div class="ch"></div>
    <p class="note">BDI = 철광석·석탄 같은 벌크 원자재 해상 운임(중국 원자재 수입 수요와 함께 움직임). EC = 상해 컨테이너 운임 지수(유럽선) 선물.</p>`;
  MChart.line($('freight').querySelector('.ch'), { series: [ser(D.bdi.series, 'BDI'), ...(D.ec ? [ser(D.ec.series, '컨테이너 EC', { axis: 'r', color: 'var(--c2)' })] : [])], dec: 0, height: 200 });
  $('steel').innerHTML = `<h2>철근 — 건설 체감</h2>${head}${row(D.rb, '철근 선물', ' 위안')}${row(D.rb_inv, '거래소 재고', ' t')}</tbody></table></div><div class="ch"></div>
    <p class="note">철근은 부동산·인프라 건설 수요의 체감 지표. 거래소 재고는 사회 재고(Mysteel, 유료)의 일부라 방향만 본다.</p>`;
  MChart.line($('steel').querySelector('.ch'), { series: [ser(D.rb.series, '철근 선물 (위안/t)')], dec: 0, height: 200 });
})();
