"""중화권 수급·차트 ↔ 국내 지수·섹터 페어.  python3 close_pairs.py [--chart]   → close/pairs.json (+ close/_charts/pairs.png)

주간(금→금) 변화끼리 잰다 — 일간은 시차(홍콩·중국 장이 한국보다 늦게 끝남)와 잡음이 커서.
  지표 x: 남향자금 주간 순매수 · 중국 ETF 순설정(광역·반도체·홍콩) · A주 신용잔고 주간 변화 · 대만 3대 기관 · 미중 금리차 변화 · 위안 ·
          탄산리튬·폴리실리콘·구리·철광석·BDI 주간 변화율 · HSTECH·CSI300·과창50·HSI·TAIEX 주간 수익률
  대상 y: KOSPI·KOSDAQ + 섹터 ETF(반도체·2차전지·화장품·철강·에너지화학·운송·기계장비·자동차·중공업·K콘텐츠) + 호텔신라·고려아연 (Yahoo)
  시차 k = 0(같은 주, 동행) · 1 · 2(x 가 k주 앞섬).
유의 = 상관 p 를 BH(거짓 발견률 5%)로 보정한 q < 0.05 · 앞뒤 두 구간 모두 같은 부호 · 두 구간 |r| ≥ 0.15. 과장 금지 — 동행은 '같이 움직였다'일 뿐 원인이 아니다.
"""
import json
import sys
import warnings
from datetime import date, timedelta

import numpy as np
import pandas as pd

import close_flows as FL
import config

warnings.filterwarnings('ignore')
DIR = config.ROOT / 'close'
START = '2023-07-01'
KR = [('^KS11', 'KOSPI'), ('^KQ11', 'KOSDAQ'), ('091160.KS', '반도체(KODEX)'), ('305720.KS', '2차전지(KODEX)'), ('228790.KS', '화장품(TIGER)'), ('117680.KS', '철강(KODEX)'),
      ('117460.KS', '에너지화학(KODEX)'), ('140710.KS', '운송(KODEX)'), ('102960.KS', '기계장비(KODEX)'), ('091180.KS', '자동차(KODEX)'), ('139230.KS', '중공업(TIGER 200)'),
      ('266360.KS', 'K콘텐츠(KODEX)'), ('008770.KS', '호텔신라'), ('010130.KS', '고려아연')]


def wk(s, how):
    s = s.dropna().sort_index()
    if how == 'sum':
        return s.resample('W-FRI').sum(min_count=1)
    w = s.resample('W-FRI').last()
    return w.diff() if how == 'diff' else w.pct_change() * 100


def fs(name):
    d, v = FL.series(name)
    return pd.Series(v, index=pd.to_datetime(d), dtype=float)


def latest_day():
    L = sorted((DIR / 'days').glob('*.json'))
    return json.loads(L[-1].read_text(encoding='utf-8')) if L else {}


def indicators():
    F = latest_day()
    X = {}
    for k, nm, how in (('south', '남향자금 주간 순매수', 'sum'), ('etf_broad', '중국 광역지수 ETF 순설정', 'sum'), ('etf_chip', '중국 반도체 ETF 순설정', 'sum'),
                       ('etf_hk', '본토 상장 홍콩 ETF 순설정', 'sum'), ('margin', 'A주 신용잔고 주간 변화', 'diff'), ('tw_total', '대만 3대 기관 주간 순매수', 'sum'),
                       ('spread', '미중 10년 금리차 변화', 'diff'), ('cny', '위안/달러 변화율(+ = 위안 약세)', 'pct')):
        s = fs(k)
        if len(s) > 60:
            X[nm] = wk(s, how)
    for k, nm in (('lc', '탄산리튬'), ('ps', '폴리실리콘'), ('cu', '구리(상하이)'), ('i', '철광석')):
        c = (F.get('series') or {}).get('cm', {}).get(k)
        if c:
            X[nm] = wk(pd.Series(c['v'], index=pd.to_datetime(c['d'])), 'pct')
    b = (F.get('series') or {}).get('fr', {}).get('bdi')
    if b:
        X['BDI'] = wk(pd.Series(b['v'], index=pd.to_datetime(b['d'])), 'pct')
    try:
        import close_collect
        H = close_collect.idx_hist()
        for k, nm in (('hstech', 'HSTECH'), ('csi300', 'CSI300'), ('star50', '과창50'), ('hsi', 'HSI'), ('taiex', 'TAIEX')):
            if H.get(k):
                X[nm] = wk(pd.Series([v for _, v in H[k]], index=pd.to_datetime([d for d, _ in H[k]])), 'pct')
    except Exception as e:
        print('pairs: 지수 이력 실패', type(e).__name__)
    return {k: v[v.index >= START].dropna() for k, v in X.items()}


def targets():
    import yfinance as yf
    cache = DIR / 'kr.csv'
    try:
        d = yf.download([t for t, _ in KR], start='2023-01-01', progress=False, auto_adjust=True)['Close']
        d.to_csv(cache)
    except Exception as e:
        print('pairs: 국내 시세 실패, 지난 파일 —', type(e).__name__)
        d = pd.read_csv(cache, index_col=0, parse_dates=True)
    return {nm: wk(d[t], 'pct').loc[START:].dropna() for t, nm in KR if t in d}


def pval(r, n):
    from scipy import stats
    if n < 10 or abs(r) >= 1:
        return 1.0
    t = r * np.sqrt((n - 2) / (1 - r * r))
    return float(2 * stats.t.sf(abs(t), n - 2))


def bh(ps):
    ps = np.asarray(ps)
    m = len(ps)
    o = np.argsort(ps)
    q = np.empty(m)
    prev = 1.0
    for rank, i in reversed(list(enumerate(o, 1))):
        prev = min(prev, ps[i] * m / rank)
        q[i] = prev
    return q


def run():
    X, Y = indicators(), targets()
    rows = []
    for xn, x in X.items():
        for yn, y in Y.items():
            for k in (0, 1, 2):
                xs = x.shift(k)                       # x 의 k주 전 값 ↔ y 의 이번 주
                j = pd.concat([xs, y], axis=1, join='inner').dropna()
                if len(j) < 70:
                    continue
                r = float(j.iloc[:, 0].corr(j.iloc[:, 1]))
                h = len(j) // 2
                r1 = float(j.iloc[:h, 0].corr(j.iloc[:h, 1]))
                r2 = float(j.iloc[h:, 0].corr(j.iloc[h:, 1]))
                rows.append({'x': xn, 'y': yn, 'lag': k, 'r': round(r, 3), 'n': len(j), 'p': pval(r, len(j)), 'r1': round(r1, 3), 'r2': round(r2, 3),
                             'from': str(j.index[0].date()), 'split': str(j.index[h].date())})
    if not rows:
        return {'rows': []}
    q = bh([r['p'] for r in rows])
    for r, qq in zip(rows, q):
        r['q'] = round(float(qq), 4)
        r['p'] = round(r['p'], 5)
        r['pass'] = bool(qq < 0.05 and np.sign(r['r1']) == np.sign(r['r2']) == np.sign(r['r']) and min(abs(r['r1']), abs(r['r2'])) >= 0.15)
        # 최근에만: 전체로는 유의하지만 앞 구간엔 거의 없고 뒤 구간(최근)에서 강함 — 관계가 새로 생겼거나 우연일 수 있어 따로 둔다
        r['recent'] = bool(not r['pass'] and qq < 0.05 and abs(r['r2']) >= 0.3 and abs(r['r1']) < 0.15 and np.sign(r['r2']) == np.sign(r['r']))
    # 지금 값: 앞서는 쌍(k ≥ 1)은 x 의 마지막 주 값과 1년 표준화 값
    for r in rows:
        x = X[r['x']]
        r['x_last'] = round(float(x.iloc[-1]), 2)
        r['x_date'] = str(x.index[-1].date())
        r['x_z'] = round(float((x.iloc[-1] - x.iloc[-52:].mean()) / (x.iloc[-52:].std() or 1)), 2)
    rows.sort(key=lambda r: (not r['pass'], -abs(r['r'])))
    best = {}                                   # 지표마다 가장 강한 짝(통과 우선) — TAIEX 처럼 한 지표가 상위를 다 채우지 않게
    for r in rows:
        best.setdefault(r['x'], r)
    keep = [r for r in rows if r['pass'] or r['recent']] + [r for r in rows if not (r['pass'] or r['recent'])][:40]
    out = {'built': date.today().isoformat(), 'start': START, 'n_tests': len(rows), 'n_pass': sum(r['pass'] for r in rows),
           'n_lead_pass': sum(r['pass'] and r['lag'] > 0 for r in rows), 'rows': keep, 'best': list(best.values()), 'n_recent': sum(r['recent'] for r in rows),
           'xs': list(X), 'ys': list(Y)}
    (DIR / 'pairs.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return out


def chart(P, light=False):
    import matplotlib
    matplotlib.use('Agg')
    import close_charts as CC
    T = CC.LIGHT if light else CC.DARK
    CC.font()
    R = [r for r in P['rows'] if r['pass']]
    lead = [r for r in R if r['lag'] > 0]
    seen, co = set(), []
    for r in R:                                   # 동행은 지표마다 하나씩
        if r['lag'] == 0 and r['x'] not in seen:
            seen.add(r['x'])
            co.append(r)
    rec = [r for r in P['rows'] if r.get('recent')][:3]
    show = (lead[:4] + co + rec)[:14]
    if not show:
        return None
    fig = CC.canvas(T, '페어 — 중국 수급·차트 ↔ 국내 지수·섹터', f"주간(금→금) 상관 · {P['start'][:7]}~ · {P['n_tests']}개 검정 중 다중검정·두 구간 통과 {P['n_pass']}개(선행 {P['n_lead_pass']}개)")
    ax = fig.add_axes([0.40, 0.085, 0.53, 0.78])
    CC.style(ax, T, right=False)
    ax.grid(True, axis='x')
    ax.grid(False, axis='y')
    show = show[::-1]
    y = np.arange(len(show))
    ax.barh(y, [r['r'] for r in show], color=[T['up'] if r['r'] > 0 else T['down'] for r in show], alpha=0.75, height=0.62)
    ax.axvline(0, color=T['muted'], lw=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r['x']} → {r['y']}" + (f"  ({r['lag']}주 선행)" if r['lag'] else '  (같은 주)') + ('  [최근만]' if r.get('recent') else '') for r in show], fontsize=10, color=T['fg'])
    for yy, r in zip(y, show):
        ax.text(r['r'] + (0.02 if r['r'] >= 0 else -0.02), yy, f"r {r['r']:+.2f}  (앞 {r['r1']:+.2f} · 뒤 {r['r2']:+.2f} · {r['n']}주)", va='center', ha='left' if r['r'] >= 0 else 'right', fontsize=9, color=T['fg'])
    lim = max(0.75, max(abs(r['r']) for r in show) + 0.45)
    ax.set_xlim(-lim, lim)
    CC.foot(fig, T, 'TWSE·동방재부·상해거래소·Sina·Yahoo', '막대 = 전체 상관 · 앞·뒤 = 기간을 반으로 나눠 다시 잰 상관 · 같은 주 = 동행(원인 아님)')
    p = DIR / '_charts' / '99-pairs.png'
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, facecolor=fig.get_facecolor())
    import matplotlib.pyplot as plt
    plt.close(fig)
    top = lead[:3]
    cap = f"페어(주간): 통과 {P['n_pass']}개 중 선행 {P['n_lead_pass']}개" + (' · ' + ' / '.join(f"{r['x']}→{r['y']} {r['lag']}주 r {r['r']:+.2f}" for r in top) if top else ' · 선행 관계는 통과한 것이 없음')
    return p, cap


if __name__ == '__main__':
    P = run()
    print(f"검정 {P['n_tests']} · 통과 {P['n_pass']} · 선행 통과 {P['n_lead_pass']}")
    for r in P['rows'][:25]:
        print(('✔' if r['pass'] else ' '), f"{r['x']} → {r['y']} k={r['lag']} r={r['r']:+.2f} ({r['r1']:+.2f}/{r['r2']:+.2f}) n={r['n']} q={r['q']}")
    if '--chart' in sys.argv:
        print(chart(P))
