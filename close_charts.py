"""중화권 마감 — 차트북 (범스 매크로 chartbook.py 의 그림 방식: 제목·부제, 범례에 '날짜 = 값', 양쪽 눈금, 이중 축, 아래 막대 칸, 아래쪽 자료·한 줄 수치).

  python3 close_charts.py [YYYY-MM-DD] [--light]     # close/_charts/NN-이름.png + 한 줄 설명 목록

그리는 것: 연초 대비 수익률 · 남향자금 · A주 신용잔고 · A주 거래대금 · 미중 금리차와 위안 · 대만 3대 기관 · 탄산리튬 · 운임(SCFI·BDI).
자료: close/days/<날짜>.json(지수·선물·운임) + close/flow/*.csv(close_flows.py).
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import close_flows as FL
import config

OUT = config.ROOT / 'close' / '_charts'
DARK = dict(bg='#0d1117', fg='#e6edf3', muted='#8b949e', grid='#30363d', box='#161b22', c=['#58a6ff', '#ff7b72', '#3fb950', '#e3b341', '#d2a8ff'],
            up='#ff6b6b', down='#4c8dff', ma50='#3fb950', ma200='#ff7b72')
LIGHT = dict(bg='#ffffff', fg='#111111', muted='#555555', grid='#bdbdbd', box='#ffffff', c=['#1f3fd6', '#d1242f', '#138a36', '#b7791f', '#7b3fe4'],
             up='#d1242f', down='#1f5fd6', ma50='#138a36', ma200='#d1242f')
MINUS = '−'


def fv(v, d=None):
    if v is None or v != v:
        return '–'
    d = d if d is not None else (0 if abs(v) >= 1000 else 1 if abs(v) >= 100 else 2)
    return f'{v:,.{d}f}'


def sp(v, u='%', d=1):
    return '–' if v is None or v != v else f"{'+' if v > 0 else ''}{v:,.{d}f}{u}"


def md(ts):
    ts = pd.Timestamp(ts)
    return f'{ts.month}/{ts.day}'


def S(d, v):
    return pd.Series(v, index=pd.to_datetime(d), dtype=float).sort_index()


def flow(name, years=1.2):
    d, v = FL.series(name, (date.today() - timedelta(days=int(years * 366))).isoformat())
    return S(d, v)


# ---------- 그림 틀 (chartbook.py 와 같은 꼴) ----------
def font():
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    want = ('Pretendard', 'NanumGothic', 'Noto Sans CJK KR', 'Apple SD Gothic Neo', 'AppleGothic')
    for f in font_manager.findSystemFonts():
        if Path(f).name.startswith(('Pretendard-Regular', 'Pretendard-Bold', 'NanumGothic', 'NotoSansCJK', 'AppleSDGothicNeo')):
            try:
                font_manager.fontManager.addfont(f)
            except Exception:
                pass
    names = {x.name for x in font_manager.fontManager.ttflist}
    fam = next((w for w in want if w in names), None)
    if fam:
        plt.rcParams['font.family'] = fam
    plt.rcParams['axes.unicode_minus'] = False


def canvas(T, title, sub):
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(12.8, 7.2), dpi=125)
    fig.patch.set_facecolor(T['bg'])
    fig.text(0.055, 0.952, title, fontsize=17, fontweight='bold', color=T['fg'], va='center')
    fig.text(0.055, 0.908, sub, fontsize=11, color=T['muted'], va='center')
    return fig


def style(ax, T, right=True):
    ax.set_facecolor(T['bg'])
    for s_ in ax.spines.values():
        s_.set_color(T['muted'])
    ax.grid(True, ls=':', color=T['grid'], lw=0.8)
    ax.tick_params(colors=T['fg'], labelsize=10, right=right, labelright=right)
    from matplotlib.ticker import FuncFormatter
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:,.0f}' if abs(v) >= 1000 else f'{v:g}'))


def foot(fig, T, src, note=''):
    fig.text(0.055, 0.025, f"자료: {src} · Beom's China 차트북", fontsize=9, color=T['muted'])
    if note:
        fig.text(0.945, 0.025, note.replace(MINUS, '-'), fontsize=9.5, color=T['fg'], ha='right')


def xdates(ax, a, b):
    import matplotlib.dates as mdates
    yrs = (b - a).days / 365.25
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10) if yrs > 1.5 else range(1, 13, 2) if yrs > 0.7 else range(1, 13)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%y.%m'))
    ax.set_xlim(a, b + (b - a) * 0.015)


def leg(ax, T, handles, loc='upper left', **kw):
    L = ax.legend(handles=handles, loc=loc, fontsize=10.5, frameon=True, labelcolor=T['fg'], **kw)
    L.get_frame().set_facecolor(T['box'])
    L.get_frame().set_edgecolor(T['muted'])
    L.get_frame().set_alpha(0.95)
    return L


def lab(name, s, u='', d=None):
    return f'{name} ({md(s.index[-1])} = {fv(float(s.iloc[-1]), d)}{u})'.replace(MINUS, '-')


def two_panels(fig, T, top=0.78):
    """위 큰 칸 + 아래 막대 칸"""
    ax = fig.add_axes([0.065, 0.335, 0.87, 0.53])
    bx = fig.add_axes([0.065, 0.085, 0.87, 0.17])
    style(ax, T)
    style(bx, T)
    return ax, bx


def bars(bx, T, s, title, u='', n=None):
    s = s.dropna()
    if n:
        s = s.iloc[-n:]
    x = np.arange(len(s))
    b = bx.bar(x, s.values, color=[T['up'] if v >= 0 else T['down'] for v in s.values], width=0.75, alpha=0.6)
    if len(b):
        b[-1].set_alpha(1)
        b[-1].set_edgecolor(T['fg'])
    bx.axhline(0, color=T['muted'], lw=0.8)
    step = max(1, len(s) // 9)
    idx = list(range(len(s) - 1, -1, -step))[::-1]
    bx.set_xticks(idx)
    bx.set_xticklabels([md(d) for d in s.index[idx]], fontsize=9, color=T['fg'])
    bx.set_xlim(-0.6, len(s) - 0.4)
    bx.grid(False, axis='x')
    bx.text(0.003, 1.04, title.replace(MINUS, '-'), transform=bx.transAxes, fontsize=10, color=T['fg'], va='bottom')


def save(fig, name):
    import matplotlib.pyplot as plt
    p = OUT / name
    fig.savefig(p, facecolor=fig.get_facecolor())
    plt.close(fig)
    return p


# ---------- 차트 ----------
def ch_ytd(F, T):
    yr = F['date'][:4]
    fig = canvas(T, '연초 대비 수익률 — 중화권·대만', f'{yr}년 첫 거래일 전 종가 = 0% · 매일')
    ax = fig.add_axes([0.065, 0.085, 0.87, 0.78])
    style(ax, T)
    hs, last = [], {}
    for i, (k, n) in enumerate((('hstech', 'HSTECH'), ('star50', '과창50'), ('taiex', 'TAIEX'), ('csi300', 'CSI300'), ('hsi', 'HSI'))):
        h = F['idx_hist'].get(k)
        if not h:
            continue
        s = S(h['d'], h['v'])
        b = s[s.index < f'{yr}-01-01']
        if not len(b):
            continue
        r = (s[s.index >= f'{yr}-01-01'] / b.iloc[-1] - 1) * 100
        last[n] = r.iloc[-1]
        hs.append(ax.plot(r.index, r.values, lw=2.2 if k == 'hstech' else 1.4, color=T['c'][i % 5], label=f'{n} ({md(r.index[-1])} = {sp(r.iloc[-1])})'.replace(MINUS, '-'))[0])
    ax.axhline(0, color=T['muted'], lw=0.9)
    xdates(ax, pd.Timestamp(f'{yr}-01-01'), pd.Timestamp(F['date']))
    leg(ax, T, hs)
    foot(fig, T, 'TradingView · Sina · Yahoo', ' · '.join(f'{k} {sp(v)}' for k, v in sorted(last.items(), key=lambda x: -x[1])))
    return fig, f"연초 대비: " + ', '.join(f'{k} {sp(v)}' for k, v in sorted(last.items(), key=lambda x: -x[1]))


def ch_south(F, T):
    s = flow('south', 1.3)
    if len(s) < 20:
        return None
    cum = s.cumsum()
    fig = canvas(T, '남향자금 — 본토 → 홍콩', '누적 순매수(최근 1년 합, 왼쪽) · 항셍지수(오른쪽) · 아래 = 일별 순매수(최근 60거래일)')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    h1 = ax.plot(cum.index, cum.values, color=T['c'][0], lw=1.8, label=lab('누적 순매수 (억)', cum))[0]
    hs = [h1]
    hist = _idx3y('hsi')
    if hist is not None:
        hsi = hist[hist.index >= cum.index[0]]
        hs.append(rx.plot(hsi.index, hsi.values, color=T['c'][1], lw=1.3, label=lab('HSI (오른쪽)', hsi))[0])
    xdates(ax, cum.index[0], cum.index[-1])
    leg(ax, T, hs)
    bars(bx, T, s, f"일별 순매수(억) · 오늘 {sp(s.iloc[-1], '억', 1)} · 5일 합 {sp(s.iloc[-5:].sum(), '억', 0)} · 20일 합 {sp(s.iloc[-20:].sum(), '억', 0)}", n=60)
    note = f"5일 {sp(s.iloc[-5:].sum(), '억', 0)} · 20일 {sp(s.iloc[-20:].sum(), '억', 0)} · 연초 이후 {sp(s[s.index >= F['date'][:4]].sum(), '억', 0)}"
    foot(fig, T, '동방재부 후선강퉁 통계', note)
    return fig, f"남향자금 오늘 {sp(s.iloc[-1], '억', 1)}, {note}"


_IDX = {}


def _idx3y(k):
    if not _IDX:
        try:
            import close_collect
            for kk, v in close_collect.idx_hist().items():
                _IDX[kk] = S([a for a, _ in v], [b for _, b in v])
        except Exception as e:
            print('charts: 지수 이력 실패', type(e).__name__)
    return _IDX.get(k)


def ch_margin(F, T):
    m = flow('margin', 1.3)
    if len(m) < 20:
        return None
    fig = canvas(T, 'A주 신용잔고 (융자융권)', '상하이·선전 융자융권 잔액(억위안, 왼쪽) · 상하이종합(오른쪽) · 아래 = 주간 변화(금→금)')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    hs = [ax.plot(m.index, m.values, color=T['c'][0], lw=1.8, label=lab('신용잔고 (억위안)', m))[0]]
    sh = _idx3y('sh')
    if sh is not None:
        sh = sh[sh.index >= m.index[0]]
        hs.append(rx.plot(sh.index, sh.values, color=T['c'][1], lw=1.3, label=lab('상하이종합 (오른쪽)', sh))[0])
    xdates(ax, m.index[0], m.index[-1])
    leg(ax, T, hs)
    w = m.resample('W-FRI').last().diff().dropna()
    bars(bx, T, w, f"주간 변화(억위안, 최근 26주) · 이번 주 {sp(w.iloc[-1], '억', 0)}", n=26)
    d1 = m.iloc[-1] - m.iloc[-2]
    d20 = m.iloc[-1] - m.iloc[-21] if len(m) > 21 else None
    note = f"하루 {sp(d1, '억', 0)} · 20일 {sp(d20, '억', 0)} · 1년 범위 {fv(m.min())} ~ {fv(m.max())}"
    foot(fig, T, '동방재부 datacenter', note)
    return fig, f"A주 신용잔고 {fv(m.iloc[-1])}억위안({md(m.index[-1])}), {note}"


def ch_amount(F, T):
    a = flow('amt', 1.3)
    if len(a) < 5:
        return None
    fig = canvas(T, 'A주 거래대금', '상하이+선전 종합 일별 거래대금(억위안) · 20일 평균 · 상하이종합(오른쪽)')
    ax = fig.add_axes([0.065, 0.085, 0.87, 0.78])
    style(ax, T, right=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    ax.bar(a.index, a.values, color=T['c'][0], alpha=0.45, width=1.0 if len(a) > 120 else 0.8)
    hs = [ax.plot(a.index, a.rolling(20, min_periods=3).mean().values, color=T['c'][0], lw=1.8, label=lab('20일 평균 (억위안)', a.rolling(20, min_periods=3).mean()))[0]]
    sh = _idx3y('sh')
    if sh is not None:
        sh = sh[sh.index >= a.index[0]]
        hs.append(rx.plot(sh.index, sh.values, color=T['c'][1], lw=1.3, label=lab('상하이종합 (오른쪽)', sh))[0])
    xdates(ax, a.index[0], a.index[-1])
    leg(ax, T, hs)
    note = f"오늘 {fv(a.iloc[-1])}억 · 20일 평균 {fv(a.iloc[-20:].mean())}억" + (f" · 1년 최고 {fv(a.max())}억" if len(a) > 200 else f' · 기록 {len(a)}거래일')
    foot(fig, T, 'Sina(매일 쌓음) · 동방재부', note)
    return fig, f"A주 거래대금 {note}"


def ch_rates(F, T):
    sp_ = flow('spread', 2.2)
    cny = flow('cny', 2.2)
    cn, us = flow('cn10', 2.2), flow('us10', 2.2)
    if len(sp_) < 20:
        return None
    fig = canvas(T, '미중 10년 금리차와 위안화', '중국 10년 − 미국 10년(%p) · 위안/달러(뒤집은 축: 위로 = 위안 강세) · 아래 = 10년 금리')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    hs = [ax.plot(sp_.index, sp_.values, color=T['c'][0], lw=1.8, label=lab('금리차 (%p)', sp_, d=2))[0]]
    if len(cny):
        c = cny[cny.index >= sp_.index[0]]
        hs.append(rx.plot(c.index, c.values, color=T['c'][1], lw=1.3, label=lab('위안/달러 (오른쪽, 뒤집음)', c, d=3))[0])
        rx.invert_yaxis()
    xdates(ax, sp_.index[0], sp_.index[-1])
    leg(rx, T, hs, loc='lower right', bbox_to_anchor=(1.0, 1.005))     # 선을 가리지 않게 그림 위 오른쪽에 (chartbook draw_dual 과 같음)
    bx.plot(cn.index, cn.values, color=T['c'][2], lw=1.4, label=lab('중국 10년', cn, '%', 2))
    bx.plot(us.index, us.values, color=T['c'][3], lw=1.4, label=lab('미국 10년', us, '%', 2))
    xdates(bx, sp_.index[0], sp_.index[-1])
    L = bx.legend(loc='upper left', fontsize=9.5, frameon=False, labelcolor=T['fg'], ncol=2)
    note = f"금리차 {fv(sp_.iloc[-1], 2)}%p (20일 {sp(sp_.iloc[-1] - sp_.iloc[-21], '%p', 2) if len(sp_) > 21 else '–'}) · 위안 {fv(cny.iloc[-1], 3) if len(cny) else '–'}"
    foot(fig, T, '동방재부 중미 국채 금리 · Yahoo', note)
    return fig, f"미중 10년 금리차 {fv(sp_.iloc[-1], 2)}%p(중국 {fv(cn.iloc[-1], 2)}% · 미국 {fv(us.iloc[-1], 2)}%), 위안/달러 {fv(cny.iloc[-1], 3) if len(cny) else '–'}"


def ch_taiwan(F, T):
    t = flow('tw_total', 1)
    fx = flow('tw_foreign', 1)
    if len(t) < 10:
        return None
    fig = canvas(T, '대만 3대 기관 순매수', '외국인·투신·자영 합계 누적(억 대만달러, 왼쪽) · TAIEX(오른쪽) · 아래 = 일별 합계')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    hs = [ax.plot(t.index, t.cumsum().values, color=T['c'][0], lw=1.8, label=lab('3대 기관 누적', t.cumsum()))[0],
          ax.plot(fx.index, fx.cumsum().values, color=T['c'][2], lw=1.3, ls='--', label=lab('외국인 누적', fx.cumsum()))[0]]
    tw = _idx3y('taiex')
    if tw is not None:
        tw = tw[tw.index >= t.index[0]]
        hs.append(rx.plot(tw.index, tw.values, color=T['c'][1], lw=1.3, label=lab('TAIEX (오른쪽)', tw))[0])
    xdates(ax, t.index[0], t.index[-1])
    leg(ax, T, hs)
    bars(bx, T, t, f"일별 합계(억 대만달러) · 오늘 {sp(t.iloc[-1], '억', 1)} · 5일 합 {sp(t.iloc[-5:].sum(), '억', 0)}", n=60)
    note = f"5일 {sp(t.iloc[-5:].sum(), '억', 0)} · 20일 {sp(t.iloc[-20:].sum(), '억', 0)} · 기록 {len(t)}거래일"
    foot(fig, T, 'TWSE BFI82U', note)
    return fig, f"대만 3대 기관 오늘 {sp(t.iloc[-1], '억', 1)}(외국인 {sp(fx.iloc[-1], '억', 1)}), {note}"


def ch_lithium(F, T):
    c = F.get('series', {}).get('cm', {}).get('lc')
    if not c:
        return None
    s = S(c['d'], c['v'])
    s2 = s[s.index >= s.index[-1] - pd.Timedelta(days=int(2.2 * 366))]
    fig = canvas(T, '탄산리튬 선물 (광저우 LC 연속)', '위안/톤 · 매일 · 50·200일선 · 아래 = 주간 변화(금→금)')
    ax, bx = two_panels(fig, T)
    hs = [ax.plot(s2.index, s2.values, color=T['c'][0], lw=1.6, label=lab('탄산리튬', s2))[0]]
    for n, col in ((50, 'ma50'), (200, 'ma200')):
        m = s.rolling(n).mean()[s2.index[0]:]
        hs.append(ax.plot(m.index, m.values, color=T[col], lw=1.4, ls=':', label=lab(f'{n}일선', m.dropna()))[0])
    xdates(ax, s2.index[0], s2.index[-1])
    leg(ax, T, hs)
    w = s.resample('W-FRI').last().pct_change().dropna() * 100
    bars(bx, T, w, f"주간 변화(%, 최근 26주) · 이번 주 {sp(w.iloc[-1])}", n=26)
    yr = s[s.index >= s.index[-1] - pd.Timedelta(days=364)]
    note = f"50일선 대비 {sp((s.iloc[-1] / s.rolling(50).mean().iloc[-1] - 1) * 100)} · 1년 범위 중 {((s.iloc[-1] - yr.min()) / (yr.max() - yr.min()) * 100):.0f}%"
    foot(fig, T, '광저우선물거래소 · Sina', note)
    return fig, f"탄산리튬 {fv(s.iloc[-1])}위안/톤({md(s.index[-1])}), {note}"


def ch_freight(F, T):
    fr = F.get('series', {}).get('fr', {})
    if not fr.get('bdi'):
        return None
    b = S(fr['bdi']['d'], fr['bdi']['v'])
    b = b[b.index >= b.index[-1] - pd.Timedelta(days=int(1.5 * 366))]
    fig = canvas(T, '운임 — 건화물 BDI · 컨테이너 SCFI', 'BDI(매일, 왼쪽) · SCFI 종합(매주 금, 오른쪽 점) · 아래 = BDI 주간 변화')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    hs = [ax.plot(b.index, b.values, color=T['c'][0], lw=1.6, label=lab('BDI', b))[0]]
    if fr.get('scfi'):
        sc = S(fr['scfi']['d'], fr['scfi']['v'])
        hs.append(rx.plot(sc.index, sc.values, color=T['c'][3], lw=1.4, marker='o', ms=5, label=lab('SCFI 종합 (오른쪽)', sc))[0])
    xdates(ax, b.index[0], b.index[-1])
    leg(ax, T, hs)
    w = b.resample('W-FRI').last().pct_change().dropna() * 100
    bars(bx, T, w, f"BDI 주간 변화(%, 최근 26주) · 이번 주 {sp(w.iloc[-1])}", n=26)
    note = f"BDI 1개월 {sp((b.iloc[-1] / b.iloc[-22] - 1) * 100) if len(b) > 22 else '–'}" + (f" · SCFI 전주 대비 {sp(F['fr']['scfi']['d1'])}" if F.get('fr', {}).get('scfi') else '') + ' · SCFI 이력은 11/27 주부터 쌓는 중'
    foot(fig, T, '동방재부(BDI) · 상해항운교역소(SCFI)', note)
    return fig, f"BDI {fv(b.iloc[-1])}, {note}"


def ch_kretf(F, T):
    """한국 연계 ETF: 상품별 1개월·3개월·연초 자금(억원, TradingView) + 아래 = 오늘 삼성·하이닉스 노출 변화 추정"""
    import close_kretf as K
    A = F.get('kretf') or K.analyze(F['date'])
    if not A:
        return None
    rows = [r for r in A['rows'] if r['code'] in ('7709', '7747', '513310', '159687', '3121', '3431') and r['aum_krw']]
    fig = canvas(T, '한국 연계 ETF — 중국·홍콩 상장, 한국 주식으로 가는 돈', '상품별 자금 유출입(억원, 1개월·3개월·연초) · 아래 = 오늘 삼성·하이닉스 노출 변화 추정')
    ax = fig.add_axes([0.065, 0.42, 0.87, 0.445])
    bx = fig.add_axes([0.12, 0.085, 0.80, 0.19])
    style(ax, T)
    style(bx, T, right=False)
    f513 = flow('etf_kr', 1.2)                 # 513310 은 TV 자금 칸이 비어 상해거래소 좌수로 계산한 설정액(억위안 → 억원)
    import close_kretf as K2
    fxc = (K2.load().get(A['date']) or {}).get('fx', {}).get('CNY') or 199
    if len(f513):
        last = f513.index[-1]
        for r in rows:
            if r['code'] == '513310':
                r['f1m_krw'] = f513[f513.index > last - pd.Timedelta(days=30)].sum() * 1e8 * fxc
                r['f3m_krw'] = f513[f513.index > last - pd.Timedelta(days=91)].sum() * 1e8 * fxc
                r['fytd_krw'] = f513[f513.index >= f'{last.year}-01-01'].sum() * 1e8 * fxc
    x = np.arange(len(rows))
    wdt = 0.26
    for i, (k, nm) in enumerate((('f1m_krw', '1개월'), ('f3m_krw', '3개월'), ('fytd_krw', '연초 이후'))):
        v = [(r.get(k) or 0) / 1e8 for r in rows]
        bb = ax.bar(x + (i - 1) * wdt, v, width=wdt, color=T['c'][i], alpha=0.85, label=nm)
        for xx, vv in zip(x + (i - 1) * wdt, v):
            if abs(vv) >= 300:
                ax.text(xx, vv, f'{vv:+,.0f}', ha='center', va='bottom' if vv >= 0 else 'top', fontsize=8.5, color=T['fg'])
    ax.axhline(0, color=T['muted'], lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{r['name']}\n({r['code']}) 규모 {r['aum_krw'] / 1e12:.2f}조" for r in rows], fontsize=9.5, color=T['fg'])
    leg(ax, T, None, loc='upper right')
    u = A['under']
    names = [f"{v['name']}\n조정매매" for v in u.values()] + [f"{v['name']}\n자금×배수" for v in u.values()]
    vals = [v['rebal'] / 1e8 for v in u.values()] + [v['flow_exp'] / 1e8 for v in u.values()]
    bx.barh(np.arange(len(vals)), vals, color=[T['up'] if v >= 0 else T['down'] for v in vals], alpha=0.8)
    bx.set_yticks(np.arange(len(vals)))
    bx.set_yticklabels(names, fontsize=8.5, color=T['fg'])
    bx.axvline(0, color=T['muted'], lw=0.8)
    for i, v in enumerate(vals):
        bx.text(v, i, f' {v:+,.0f}억 ', va='center', ha='left' if v >= 0 else 'right', fontsize=9, color=T['fg'])
    bx.text(0.003, 1.04, f"{md(A['date'])} 노출 변화 추정(억원) — 2배 상품의 그날 조정 매매 = 2 × 규모 × 기초자산 등락률" + ('' if A.get('prev') else ' · 자금은 내일부터(전일 규모 필요)'),
            transform=bx.transAxes, fontsize=10, color=T['fg'], va='bottom')
    note = ' · '.join(f"{v['name']} {v['total'] / 1e8:+,.0f}억" + (f"(거래대금의 {v['pct_amt']:+.1f}%)" if v.get('pct_amt') is not None else '') for v in u.values())
    foot(fig, T, 'TradingView · 상해거래소 · 계산은 추정', note)
    return fig, f"한국 연계 ETF 노출 변화 추정: {note}"


def ch_513310(F, T):
    """중한반도체 ETF(513310) 설정·환매 누적(상해거래소 좌수 × 가격) + SK하이닉스"""
    f = flow('etf_kr', 2.2)
    if len(f) < 30:
        return None
    cum = f.cumsum()
    fig = canvas(T, '중한반도체 ETF(513310) 설정·환매', '누적 순설정(억위안, 왼쪽 — 새 좌수만 한국 주식 매수로 이어짐) · SK하이닉스(오른쪽) · 아래 = 일별 순설정(최근 60거래일)')
    ax, bx = two_panels(fig, T)
    ax.tick_params(right=False, labelright=False)
    rx = ax.twinx()
    style(rx, T)
    rx.grid(False)
    hs = [ax.plot(cum.index, cum.values, color=T['c'][0], lw=1.8, label=lab('누적 순설정 (억위안)', cum))[0]]
    try:
        import yfinance as yf
        h = yf.download('000660.KS', start=str(cum.index[0].date()), progress=False, auto_adjust=True)['Close'].squeeze().dropna()
        hs.append(rx.plot(h.index, h.values, color=T['c'][1], lw=1.3, label=lab('SK하이닉스 (오른쪽)', h))[0])
    except Exception:
        pass
    xdates(ax, cum.index[0], cum.index[-1])
    leg(ax, T, hs)
    bars(bx, T, f, f"일별 순설정(억위안) · 오늘 {sp(f.iloc[-1], '억', 1)} · 20일 합 {sp(f.iloc[-20:].sum(), '억', 0)}", n=60)
    note = f"20일 {sp(f.iloc[-20:].sum(), '억위안', 0)} · 연초 이후 {sp(f[f.index >= F['date'][:4]].sum(), '억위안', 0)} · 한국 비중 약 절반(3분기 보고 상위: 하이닉스 14.9%·삼성 14.0%)"
    foot(fig, T, '상해거래소 ETF 좌수 · Sina · Yahoo', note)
    return fig, f"513310 순설정 {note}"


CHARTS = [('ytd', ch_ytd), ('south', ch_south), ('margin', ch_margin), ('amount', ch_amount), ('rates', ch_rates), ('taiwan', ch_taiwan), ('kretf', ch_kretf), ('k513310', ch_513310), ('lithium', ch_lithium), ('freight', ch_freight)]


def draw(day, light=False):
    F = json.loads((config.ROOT / 'close' / 'days' / f'{day}.json').read_text(encoding='utf-8'))
    T = LIGHT if light else DARK
    font()
    OUT.mkdir(parents=True, exist_ok=True)
    for p in OUT.glob('*.png'):
        p.unlink()
    out = []
    for i, (name, fn) in enumerate(CHARTS, 1):
        try:
            r = fn(F, T)
        except Exception as e:
            print(f'charts: {name} 실패 — {type(e).__name__} {str(e)[:100]}')
            continue
        if r:
            fig, cap = r
            out.append((save(fig, f'{i:02d}-{name}.png'), cap.replace(MINUS, '−')))
    return out


if __name__ == '__main__':
    import matplotlib
    matplotlib.use('Agg')
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    for p, c in draw(args[0] if args else date.today().isoformat(), '--light' in sys.argv):
        print(p.name, '|', c)
