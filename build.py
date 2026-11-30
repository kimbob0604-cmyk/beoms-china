"""china.db → public/data/*.json (화면용).  python3 build.py

hog.json    돼지 사이클: 현물·옥수수·저량비(공식+계산)·경보 단계·양돈 손익·모돈·선물 곡선·자돈·비축·과거 사이클 바닥·양돈주
price.json  물가·디플레: CPI·PPI·디플레이터·돼지고기 CPI·축산육 기여
today.json  오늘: 국면 다섯 줄 + 바뀐 것          status.json  신선도·수집 결과
기준값(저량비 경보, 정상 보유량)은 docs/china-plan.md 조사 값 — 원문 확인 전이라 화면에 '확인 필요'를 단다.
"""
import json
from datetime import date, datetime

import numpy as np
import pandas as pd

import config
import store

H = {'3개월': 63, '6개월': 126, '12개월': 250}
RATIO_LINES = [(6.0, '업계 손익분기'), (5.5, '대기업 손익분기'), (5.0, '정부 경보·수매')]
SOWS_NORMAL = 3750          # 2026-05 정상 보유량(만 두) — 조사 값, 원문 확인 필요(3,650만 설도 있음)
SOWS_ZONE = [(92, 103, '녹색 (정상)'), (88, 92, '황색 (부족)'), (103, 106, '황색 (과잉)')]
COST = {'무위안 완전원가': 11.5, '원스 완전원가': 12.1, '업계 평균 (추정)': 13.5}   # 위안/kg — 무위안 2026-09·원스 2026H1 공시 인용, 업계 평균은 자번자양 적자(두당 −359위안, 9.10위안)에서 역산한 추정
WEIGHT = 120                # 출하 체중 가정(kg)
PORK_W = 2.3                # 돼지고기 CPI 가중치 추정(%) — 2022-01 사례 역산, 확인 필요
STALE = {'매일': 5, '주간': 14, '월간': 75, '분기': 140, '수시': 9999}


def r(v, d=2):
    return None if v is None or v != v or (isinstance(v, float) and np.isinf(v)) else round(float(v), d)


def load(c):
    df = pd.read_sql('SELECT key, date, value FROM series', c)
    S = {k: g.set_index('date').value.sort_index() for k, g in df.groupby('key')}
    M = {row[0]: dict(zip(['name', 'grp', 'unit', 'source', 'freq', 'use', 'diff', 'dec', 'note', 'asof', 'fetched_at'], row[1:]))
         for row in c.execute('SELECT key,name,grp,unit,source,freq,use,diff,dec,note,asof,fetched_at FROM meta')}
    return S, M


def tail(s, n=None, d=2):
    s = s.dropna()
    s = s if n is None else s.tail(n)
    return {'d': list(s.index), 'v': [r(v, d) for v in s]}


def at(s, days):
    """마지막 날짜에서 days 일 전(그날 또는 그 전 가장 가까운 값)"""
    s = s.dropna()
    cut = (pd.Timestamp(s.index[-1]) - pd.Timedelta(days=days)).strftime('%Y-%m-%d')
    x = s[s.index <= cut]
    return None if x.empty else float(x.iloc[-1])


def chg(s, days, pct=True):
    s = s.dropna()
    old = at(s, days)
    if old is None or not len(s):
        return None
    return r((s.iloc[-1] / old - 1) * 100 if pct else s.iloc[-1] - old, 1)


def stage(ratio):
    if ratio is None:
        return None
    if ratio < 5:
        return {'n': 3, 'label': '3단계 — 5 미만', 'text': '정부 경보·비축 수매 구간(글 기준: 무제한 수매). 업계 전체가 큰 적자'}
    if ratio < 5.5:
        return {'n': 2, 'label': '2단계 — 5~5.5', 'text': '대기업도 적자. 3주 넘게 이어지면 정부 2차 경보·수매'}
    if ratio < 6:
        return {'n': 1, 'label': '1단계 — 5.5~6', 'text': '업계 평균 손익분기(6) 아래. 1차 경보'}
    return {'n': 0, 'label': '정상 — 6 이상', 'text': '업계 평균 손익분기 위'}


def bottoms(s, win=26):
    """주간 돈가의 사이클 바닥: 앞뒤 win 주 안에서 가장 낮은 주. 바닥 뒤 26·52주 돈가 변화"""
    s = s.dropna()
    out = []
    v = s.values
    for i in range(win, len(v) - 4):
        lo = max(0, i - win)
        hi = min(len(v), i + win + 1)
        if v[i] == v[lo:hi].min() and (not out or i - out[-1]['i'] > win):
            out.append({'i': i, 'd': s.index[i], 'p': r(v[i], 2),
                        'p26': r((v[i + 26] / v[i] - 1) * 100, 0) if i + 26 < len(v) else None,
                        'p52': r((v[i + 52] / v[i] - 1) * 100, 0) if i + 52 < len(v) else None})
    return out


def fwd(px, dates, days):
    """dates 각 날짜 뒤 days 일 수익률(%) — 그날 또는 그 뒤 첫 거래일 기준"""
    px = px.dropna()
    out = []
    for d in dates:
        a = px[px.index >= d]
        if a.empty:
            out.append(None)
            continue
        t0 = pd.Timestamp(a.index[0])
        b = px[px.index >= (t0 + pd.Timedelta(days=days)).strftime('%Y-%m-%d')]
        out.append(r((b.iloc[0] / a.iloc[0] - 1) * 100, 0) if not b.empty else None)
    return out


def piglet(S):
    """자돈 가격: 농업농촌부 주간(집무시장)을 먼저, 없으면 玄田"""
    for k, src in (('moa:piglet', '농업농촌부 주간'), ('hog:piglet', '玄田')):
        if k in S and len(S[k].dropna()):
            s = S[k].dropna()
            return {'last': r(s.iloc[-1], 2), 'date': s.index[-1], 'series': tail(s, None, 2), 'src': src, 'c1y': chg(s, 365)}
    return None


def moa(S):
    """농업농촌부 주간: 생돈·자돈·돼지고기·옥수수 + 자돈/생돈 배율(재입식 열기)·생돈/옥수수(공식 저량비와 같은 재료)"""
    if 'moa:hog' not in S:
        return None
    h, p, c = S['moa:hog'].dropna(), S.get('moa:piglet', pd.Series(dtype=float)).dropna(), S.get('moa:corn', pd.Series(dtype=float)).dropna()
    pr = (p / h).dropna()
    gr = (h / c).dropna()
    return {'date': h.index[-1], 'hog': r(h.iloc[-1], 2), 'piglet': r(p.iloc[-1], 2) if len(p) else None, 'pork': r(S['moa:pork'].dropna().iloc[-1], 2) if 'moa:pork' in S else None,
            'corn': r(c.iloc[-1], 2) if len(c) else None, 'pr': r(pr.iloc[-1], 2) if len(pr) else None, 'gr': r(gr.iloc[-1], 2) if len(gr) else None,
            'pr_s': tail(pr, None, 2), 'gr_s': tail(gr, None, 2)}


def manual4():
    """바닥 확인 조건 3개 — 무료 자동 출처가 없어 inputs/hog_manual.csv 에 증권사 주간 자료 숫자를 손으로 넣는다.
    출하 체중·냉동육 재고는 4주 전보다 낮으면 켜짐, 도태 모돈 할인율은 70% 미만이면 켜짐."""
    f = config.INPUTS / 'hog_manual.csv'
    df = pd.read_csv(f) if f.exists() else pd.DataFrame()
    out = []
    for col, nm, unit in (('weight', '출하 평균 체중 하락', 'kg'), ('frozen', '냉동육 재고 하락', '%'), ('cull_discount', '도태 모돈 할인율 70% 하회', '%')):
        s = df[['date', col]].dropna().sort_values('date') if col in df else pd.DataFrame()
        if s.empty:
            out.append({'name': nm, 'on': None, 'val': '자료 없음 — inputs/hog_manual.csv 에 증권사 주간 숫자를 넣으면 켜진다', 'src': ''})
            continue
        last, d = float(s[col].iloc[-1]), s['date'].iloc[-1]
        if col == 'cull_discount':
            on, val = last < 70, f'{last:.0f}% ({d})'
        else:
            old = s[s['date'] <= (pd.Timestamp(d) - pd.Timedelta(days=25)).strftime('%Y-%m-%d')]
            prev = float(old[col].iloc[-1]) if len(old) else None
            on = prev is not None and last < prev
            val = f'{last:g}{unit} ({d})' + (f' · 4주 전 {prev:g}{unit}' if prev is not None else ' · 4주 전 값 없음')
        out.append({'name': nm, 'on': on, 'val': val, 'src': str(s['src'].iloc[-1]) if 'src' in df and len(s) else ''})
    return out


def build_hog(S, M, c):
    spot, corn = S['hog:spot'].dropna(), S['hog:corn'].dropna()
    calc = (spot / (corn / 1000)).dropna()
    off = S['hog:ratio_off'].dropna() if 'hog:ratio_off' in S else pd.Series(dtype=float)
    # 공식(주간)과 계산(일간)이 겹치는 기간으로 차이를 본다 → 화면에 '계산값은 공식보다 평균 x 높다/낮다'
    both = pd.concat([off.rename('o'), calc.rename('c')], axis=1).dropna()
    bias = r((both.c - both.o).mean(), 2) if len(both) >= 4 else None
    ratio = pd.concat([off[off.index < calc.index[0]], calc]).sort_index() if len(off) else calc
    now = r(calc.iloc[-1], 2)
    # 양돈 손익: 두당 = (현물 − 원가) × 체중
    p = float(spot.iloc[-1])
    margin = {k: {'cost': v, 'head': r((p - v) * WEIGHT, 0)} for k, v in COST.items()}
    # 모돈
    sows = S['hog:sows'].dropna()
    sl = float(sows.iloc[-1])
    pct = sl / SOWS_NORMAL * 100
    zone = next((z for lo, hi, z in SOWS_ZONE if lo <= pct < hi), '적색 (크게 벗어남)')
    yoy_s = sows[sows.index <= (pd.Timestamp(sows.index[-1]) - pd.Timedelta(days=360)).strftime('%Y-%m-%d')]
    sows_yoy = r((sl / yoy_s.iloc[-1] - 1) * 100, 1) if len(yoy_s) and (pd.Timestamp(sows.index[-1]) - pd.Timestamp(yoy_s.index[-1])).days < 420 else None
    # 선물
    lh, cfut = S['fut:lh'].dropna(), S['fut:c'].dropna()
    row = c.execute("SELECT json FROM blob WHERE key='lh_curve'").fetchone()
    curve = json.loads(row[0]) if row else []
    basis = r(float(lh.iloc[-1]) / 1000 - p, 2)
    far = curve[-1] if curve else None
    # 과거 사이클 바닥(주간 돈가) + 그 뒤 무위안 주가
    wk = S['hog:spot_wk'].dropna()
    bt = bottoms(wk)
    mu = S['px:muyuan'].dropna()
    for b, m26, m52 in zip(bt, fwd(mu, [b['d'] for b in bt], 182), fwd(mu, [b['d'] for b in bt], 365)):
        b['mu26'], b['mu52'] = m26, m52
        b.pop('i')
    # 저량비 5 미만 진입(60일 안 반복은 한 번) 뒤 돈가·무위안
    below = ratio[ratio < 5]
    ev = []
    for d in below.index:
        if not ev or (pd.Timestamp(d) - pd.Timestamp(ev[-1])).days > 90:
            ev.append(d)
    ev_rows = [{'d': d, 'ratio': r(ratio[d], 2), 'mu6': a, 'mu12': b} for d, a, b in zip(ev, fwd(mu, ev, 182), fwd(mu, ev, 365))]
    stocks = {k: {'name': M[f'px:{k}']['name'], 'last': r(S[f'px:{k}'].iloc[-1], 2), 'date': S[f'px:{k}'].index[-1],
                  'c1m': chg(S[f'px:{k}'], 30), 'c3m': chg(S[f'px:{k}'], 91), 'c1y': chg(S[f'px:{k}'], 365),
                  'hi': r((S[f'px:{k}'].iloc[-1] / S[f'px:{k}'].tail(750).max() - 1) * 100, 0)}
              for k in ('muyuan', 'wens', 'newhope', 'hogetf', 'csi300') if f'px:{k}' in S}
    return {
        'spot': {'last': r(p, 2), 'date': spot.index[-1], 'c1m': chg(spot, 30), 'c3m': chg(spot, 91), 'c1y': chg(spot, 365), 'series': tail(spot, None, 2)},
        'corn': {'last': r(corn.iloc[-1], 0), 'date': corn.index[-1], 'c1y': chg(corn, 365)},
        'ratio': {'last': now, 'date': calc.index[-1], 'stage': stage(now), 'off_last': r(off.iloc[-1], 2) if len(off) else None, 'off_date': off.index[-1] if len(off) else None,
                  'bias': bias, 'n_both': len(both), 'lines': RATIO_LINES, 'series': tail(ratio, None, 2), 'calc': tail(calc, None, 2),
                  'min': r(ratio.min(), 2), 'min_d': ratio.idxmin(), 'max': r(ratio.max(), 2), 'max_d': ratio.idxmax(), 'since': ratio.index[0], 'ev': ev_rows},
        'margin': {'price': r(p, 2), 'weight': WEIGHT, 'rows': margin},
        'sows': {'last': sl, 'date': sows.index[-1], 'normal': SOWS_NORMAL, 'pct': r(pct, 1), 'zone': zone, 'yoy': sows_yoy, 'series': tail(sows, None, 0),
                 'stale_days': (date.today() - date.fromisoformat(sows.index[-1])).days},
        'fut': {'lh': r(lh.iloc[-1], 0), 'lh_date': lh.index[-1], 'basis': basis, 'curve': curve, 'far': far, 'lh_s': tail(lh, 750, 0), 'c': r(cfut.iloc[-1], 0)},
        'piglet': piglet(S),
        'moa': moa(S),
        'reserve': [{'d': d, 'v': r(v, 2)} for d, v in S['hog:reserve'].dropna().tail(12).items()] if 'hog:reserve' in S else [],
        'wk': tail(wk, None, 2), 'bottoms': bt, 'stocks': stocks,
        'mu': tail(mu[mu.index >= '2015-01-01'], None, 2),
        'bottom4': [{'name': '능번모돈 감소 지속', 'on': sows_yoy is not None and sows_yoy < 0, 'val': f'{sl:,.0f}만 두 · 전년비 {sows_yoy:+.1f}%' if sows_yoy is not None else f'{sl:,.0f}만 두', 'src': '통계국·농업농촌부'}] + manual4(),
    }


def nowcast(S, target, src, label, start='2012-01'):
    """일간 지수(src)의 월평균 전년비로 월간 물가(target, 전년비)를 미리 짐작한다.
    겹치는 달로 직선(target = a + b × 지수 전년비)을 맞추고, 이번 달(발표 전) 지수 전년비를 넣는다."""
    if target not in S or src not in S:
        return None
    x = S[src].dropna()
    x.index = pd.to_datetime(x.index)
    xm = x.groupby(x.index.to_period('M')).mean()
    xy = (xm / xm.shift(12) - 1) * 100
    y = S[target].dropna()
    y.index = pd.to_datetime(y.index).to_period('M')
    a = pd.concat([xy.rename('x'), y.rename('y')], axis=1).dropna()
    a = a[a.index >= pd.Period(start, 'M')]
    if len(a) < 12:
        return None
    b, c0 = np.polyfit(a.x, a.y, 1)
    corr = float(a.corr().iloc[0, 1])
    nxt = y.index[-1] + 1                                   # 아직 발표 안 된 달
    days = int((x.index.to_period('M') == nxt).sum())
    est = c0 + b * xy.get(nxt, np.nan) if nxt in xy.index else None
    return {'label': label, 'corr': r(corr, 2), 'n': len(a), 'b': r(b, 3), 'a': r(c0, 2), 'month': str(nxt), 'days': days,
            'x_now': r(xy.get(nxt), 1) if nxt in xy.index else None, 'est': r(est, 1), 'last': r(y.iloc[-1], 1), 'last_m': str(y.index[-1]),
            'xs': {'d': [p.strftime('%Y-%m-01') for p in xy.index if p >= pd.Period('2018-01', 'M')], 'v': [r(v, 1) for p, v in xy.items() if p >= pd.Period('2018-01', 'M')]},
            'ys': {'d': [p.strftime('%Y-%m-01') for p in y.index if p >= pd.Period('2018-01', 'M')], 'v': [r(v, 1) for p, v in y.items() if p >= pd.Period('2018-01', 'M')]}}


def build_price(S, M):
    cpi, ppi, defl = S['cn:cpi'].dropna(), S['cn:ppi'].dropna(), S['cn:deflator'].dropna()
    pork = S.get('cn:cpi_pork', pd.Series(dtype=float)).dropna()
    meat_c = S.get('cn:cpi_meat_c', pd.Series(dtype=float)).dropna()
    food = S.get('cn:cpi_food', pd.Series(dtype=float)).dropna()
    est = (pork * PORK_W / 100).round(2)
    ex = (cpi.reindex(est.index) - est).dropna()           # 돼지고기를 뺀 CPI(추정)
    neg = int((cpi.tail(12) < 0).sum())
    return {
        'cpi': {'last': r(cpi.iloc[-1], 1), 'date': cpi.index[-1], 'prev': r(cpi.iloc[-2], 1), 'avg12': r(cpi.tail(12).mean(), 2), 'neg12': neg, 'series': tail(cpi, 240, 1)},
        'ppi': {'last': r(ppi.iloc[-1], 1), 'date': ppi.index[-1], 'prev': r(ppi.iloc[-2], 1), 'series': tail(ppi, 240, 1),
                'neg_run': int((ppi[::-1] < 0).cumprod().sum())},
        'defl': {'last': r(defl.iloc[-1], 2), 'date': defl.index[-1], 'prev': r(defl.iloc[-2], 2), 'series': tail(defl, None, 2),
                 'neg_q': int((defl[::-1] < 0).cumprod().sum())},
        'pork': {'last': r(pork.iloc[-1], 1) if len(pork) else None, 'date': pork.index[-1] if len(pork) else None, 'series': tail(pork, None, 1),
                 'meat_c': tail(meat_c, None, 2), 'meat_c_last': r(meat_c.iloc[-1], 2) if len(meat_c) else None,
                 'est': tail(est, None, 2), 'est_last': r(est.iloc[-1], 2) if len(est) else None, 'ex': tail(ex, None, 2), 'ex_last': r(ex.iloc[-1], 2) if len(ex) else None,
                 'w': PORK_W, 'food': tail(food, None, 1), 'food_last': r(food.iloc[-1], 1) if len(food) else None},
        'spot_wk': tail(S['hog:spot_wk'][S['hog:spot_wk'].index >= '2015-01-01'], None, 2) if 'hog:spot_wk' in S else None,
        'nc_food': nowcast(S, 'cn:cpi_food', 'nc:agri', '식품 CPI ← 농산물 도매가격 지수', '2024-09'),
        'nc_cpi': nowcast(S, 'cn:cpi', 'nc:agri', 'CPI ← 농산물 도매가격 지수'),
        'nc_ppi': nowcast(S, 'cn:ppi', 'nc:commodity', 'PPI ← 대종상품 가격 지수'),
        'pmi_px': {'input': tail(S['nc:pmi_input'], None, 1), 'output': tail(S['nc:pmi_output'], None, 1), 'in_last': r(S['nc:pmi_input'].iloc[-1], 1), 'out_last': r(S['nc:pmi_output'].iloc[-1], 1),
                   'date': S['nc:pmi_input'].index[-1], 'ppi': tail(ppi[ppi.index >= '2022-12-01'], None, 1)} if 'nc:pmi_input' in S else None,
    }


def main():
    c = store.connect()
    S, M = load(c)
    out = config.DATA
    out.mkdir(parents=True, exist_ok=True)
    dump = lambda name, obj: (out / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    hog = build_hog(S, M, c)
    price = build_price(S, M)
    dump('hog.json', {'built': now, **hog})
    dump('price.json', {'built': now, **price})
    import build2
    B = build2.build(S, M, dump, now)          # 성장·신용·부동산·대외·시장
    g, cr, pr = B['growth'], B['credit'], B['property']
    # 오늘: 다섯 줄 (1단계는 돼지·물가·시장, 나머지는 자리만)
    st = hog['ratio']['stage']
    far = hog['fut']['far']
    lines = [
        {'k': '돼지', 'tab': 'hog.html', 'tone': 'down' if st and st['n'] >= 2 else 'up' if st and st['n'] == 0 else '',
         'text': f"저량비 {hog['ratio']['last']} ({st['label'] if st else '–'}) · 현물 {hog['spot']['last']}위안/kg (1년 {hog['spot']['c1y']:+.0f}%) · 모돈 정상 보유량의 {hog['sows']['pct']}%"
                 + (f" · 선물 {far['m'][2:].replace('-', '/')}월물 {far['c'] / 1000:.1f}위안 (현물 대비 {(far['c'] / 1000 / hog['spot']['last'] - 1) * 100:+.0f}%)" if far else '')},
        {'k': '물가', 'tab': 'price.html', 'tone': 'down' if price['cpi']['last'] is not None and price['cpi']['last'] < 1 else '',
         'text': f"CPI {price['cpi']['last']:+.1f}% · PPI {price['ppi']['last']:+.1f}% · 디플레이터 {price['defl']['last']:+.2f}%p · 돼지고기 CPI {price['pork']['last']:+.1f}%"
                 + (f" · {price['nc_food']['month'][5:].lstrip('0')}월 짐작: 식품 {price['nc_food']['est']:+.1f}%, PPI {price['nc_ppi']['est']:+.1f}%" if price.get('nc_food') and price.get('nc_ppi') and price['nc_food']['est'] is not None and price['nc_ppi']['est'] is not None else '')},
        {'k': '성장', 'tab': 'growth.html', 'tone': 'down' if g['act']['last3'] is not None and g['act']['last3'] < -0.5 else 'up' if g['act']['last3'] and g['act']['last3'] > 0.5 else '',
         'text': f"자체 활동지수 {g['act']['last3']:+.2f} (3개월 평균, 0 = 2010년대 평균 속도) · 3개월 전 {g['act']['prev3']:+.2f} · " + ' · '.join(f"{x['name']} {x['last']:+.1f}" for x in g['comp'][:4])},
        {'k': '신용', 'tab': 'credit.html', 'tone': 'down' if cr['imp']['last'] < 0 else 'up',
         'text': f"신용 임펄스 {cr['imp']['last']:+.2f}% of GDP (6개월 전 {cr['imp']['prev6']:+.2f}) · M1−M2 {cr['gap']['last']:+.1f}%p · 10년 국채 {cr['rates']['cgb10']:.2f}% · LPR 1년 {cr['rates']['lpr1']:.2f}%"},
        {'k': '부동산', 'tab': 'property.html', 'tone': 'down' if pr.get('new_yoy', {}).get('last', 0) < 0 else '',
         'text': f"70개 도시 신규 주택가격 전년 {pr['new_yoy']['last']:+.1f}% · 전월보다 오른 도시 {pr['new_up']['last']:.0f}곳 · 판매 면적 누계 {pr['sales_area']['last']:+.1f}% · 착공 {pr['start']['last']:+.1f}%" if 'new_yoy' in pr and 'sales_area' in pr else '자료 없음'},
        {'k': '시장', 'tab': 'market.html', 'tone': '',
         'text': ' · '.join(f"{x['name']} {x['c1m']:+.1f}{'%p' if x['diff'] else '%'} (1개월)" for x in B['market']['rows'][:3] if x['c1m'] is not None)},
    ]
    try:                                       # 중화권 마감 정리(맥 수집) — 있으면 오늘 화면에 한 줄
        import build_close
        cl = build_close.main()
        if cl:
            f = lambda v: '–' if v is None else f'{v:+.2f}%'
            lines.append({'k': '마감', 'tab': 'close.html', 'tone': '',
                          'text': f"{cl['date'][5:].replace('-', '/')} HSI {f(cl['hsi'])} · HSTECH {f(cl['hstech'])} · 상하이 {f(cl['sh'])} · 창업판 {f(cl['cyb'])}"
                                  + (f" · A주 신고가 {cl['a_n']}종" if cl['a_n'] is not None else '') + (f" · 홍콩 {cl['hk_n']}종" if cl['hk_n'] is not None else '')})
    except Exception as e:
        print('build: 마감 정리 건너뜀 —', type(e).__name__, e)
    today = date.today()
    stale = [{'k': k, 'name': m['name'], 'asof': m['asof'], 'days': (today - date.fromisoformat(m['asof'])).days}
             for k, m in M.items() if m['asof'] and (today - date.fromisoformat(m['asof'])).days > STALE.get(m.get('freq') or '매일', 5)]
    jobs = {job: {'at': at_, 'ok': bool(ok), 'msg': msg} for at_, job, ok, msg in c.execute('SELECT at, job, ok, msg FROM runlog ORDER BY at')}
    import signals
    sig = signals.run(c, hog, price, g, cr, pr, B['external'])
    dump('today.json', {'built': now, 'lines': lines, **sig})
    dump('status.json', {'built': now, 'stale': stale, 'jobs': jobs, 'n_series': len(S),
                         'series': [{'k': k, **{f: M[k][f] for f in ('name', 'grp', 'unit', 'source', 'freq', 'asof')}} for k in sorted(M)]})
    store.log(c, 'build', True, f'계열 {len(S)}')
    print(f"build: 계열 {len(S)} · 저량비 {hog['ratio']['last']} · CPI {price['cpi']['last']} · 늦은 계열 {len(stale)}")
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
