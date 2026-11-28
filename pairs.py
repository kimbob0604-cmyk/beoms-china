"""지표 ↔ 시장 지수 페어 분석.  python3 pairs.py   → public/data/pairs.json (+ 표 출력)

동행: 지표(월말 값)와 지수 1년 수익률의 상관을, 지표를 k 개월 앞으로 밀어 가며(k = −6 ~ +12) 잰다. k>0 에서 높으면 지표가 지수를 앞선다.
예측: 지표의 지금 값·3개월 변화와 '다음 6개월' 지수 수익률의 상관, 그리고 지표가 오를 때 vs 내릴 때 다음 6개월 평균 수익률.
안정성: 2012~2018 과 2019~지금을 따로 재서 부호가 같은지 본다(2020~2021 코로나 기저효과 기간은 뺀다).
"""
import json
import sys
import warnings

import numpy as np
import pandas as pd

import build
import build2
import config
import store

warnings.filterwarnings('ignore')
EXTRA = [('kospi', '^KS11', 'KOSPI'), ('copper', 'HG=F', '구리'), ('ewy', 'EWY', '한국 ETF (달러)')]
ASSETS = [('px:csi300', 'CSI300'), ('px:hsi', '항셍'), ('px:hstech', '항셍테크'), ('x:kospi', 'KOSPI'), ('x:copper', '구리'), ('px:muyuan', '무위안'), ('px:cny', '위안/달러 (오르면 위안 약세)'), ('rt:cgb10', '중국 국채 10년 (금리 변화 %p)')]
COVID = (pd.Period('2020-01', 'M'), pd.Period('2021-12', 'M'))


def me(s):
    s = s.dropna()
    s.index = pd.to_datetime(s.index)
    return s.groupby(s.index.to_period('M')).last()


def mavg(s):
    s = s.dropna()
    s.index = pd.to_datetime(s.index)
    return s.groupby(s.index.to_period('M')).mean()


def indicators(S, M):
    g = build2.growth(S, M)
    act = pd.Series(g['act']['s3']['v'], index=pd.PeriodIndex(g['act']['s3']['d'], freq='M'))
    cr = build2.credit(S)
    imp, gap = cr['_imp'], cr['_gap']
    defl = me(S['cn:deflator']).resample('M').ffill() if hasattr(me(S['cn:deflator']), 'resample') else me(S['cn:deflator'])
    defl = me(S['cn:deflator'])
    defl = defl.reindex(pd.period_range(defl.index[0], defl.index[-1], freq='M')).ffill()
    hogp = mavg(S['hog:spot_wk'])
    ind = {
        '자체 활동지수': act, '신용 임펄스': imp, 'M1−M2': gap,
        '제조업 PMI': me(S['gr:pmi_m']), 'PPI 전년비': me(S['cn:ppi']), 'CPI 전년비': me(S['cn:cpi']), 'GDP 디플레이터': defl,
        '수출 전년비': me(S['ex:exports']).rolling(3).mean(), '수입 전년비': me(S['ex:imports']).rolling(3).mean(),
        '대종상품 지수 전년비': (mavg(S['nc:commodity']) / mavg(S['nc:commodity']).shift(12) - 1) * 100,
        '돼지값 전년비': (hogp / hogp.shift(12) - 1) * 100, '저량비': mavg(build_ratio(S)),
        '10년 국채 금리': me(S['rt:cgb10']),
    }
    return {k: v.dropna() for k, v in ind.items()}


def build_ratio(S):
    calc = (S['hog:spot'] / (S['hog:corn'] / 1000)).dropna()
    off = S['hog:ratio_off'].dropna()
    return pd.concat([off[off.index < calc.index[0]], calc]).sort_index()


def assets(S):
    import yfinance as yf
    out = {}
    for k, name in ASSETS:
        if k.startswith('x:'):
            tk = dict((a, t) for a, t, _ in EXTRA)[k[2:]]
            s = yf.download(tk, start='2010-01-01', progress=False, auto_adjust=True)['Close'].squeeze().dropna()
            s.index = s.index.strftime('%Y-%m-%d')
        else:
            s = S[k]
        out[name] = me(s)
    return out


def ok(idx):
    return (idx < COVID[0]) | (idx > COVID[1])


def corr(a, b):
    x = pd.concat([a, b], axis=1).dropna()
    x = x[ok(x.index)]
    return (float(x.corr().iloc[0, 1]), len(x)) if len(x) >= 24 else (None, len(x))


def p_corr(r, n, overlap=12):
    """1년 변화율끼리는 이웃한 달이 11개월씩 겹쳐 표본이 부풀려진다 → 실효 표본 n/overlap 로 t 검정(양측)"""
    from scipy import stats
    ne = max(n / overlap, 3)
    if r is None or abs(r) >= 1:
        return None
    t = r * np.sqrt((ne - 2) / (1 - r * r))
    return float(2 * stats.t.sf(abs(t), ne - 2))


def p_split(x, fwd):
    """3개월 방향(오름/내림) 뒤 6개월 수익률 차이 — 겹치지 않게 6개월마다 한 번만 뽑아 웰치 t 검정"""
    from scipy import stats
    a = pd.concat([(x - x.shift(3)).rename('d'), fwd.rename('f')], axis=1).dropna()
    a = a[ok(a.index)].iloc[::6]
    u, d = a[a.d > 0].f, a[a.d <= 0].f
    if len(u) < 6 or len(d) < 6:
        return None, len(a)
    return float(stats.ttest_ind(u, d, equal_var=False).pvalue), len(a)


def fit(x, y):
    """직선 y = c0 + b·x 와, 맞춘 표본의 x 범위(5~95%) — 지금 x 가 범위 밖이면 숫자 짐작을 하지 않는다"""
    a = pd.concat([x.rename('x'), y.rename('y')], axis=1).dropna()
    a = a[ok(a.index)]
    b, c0 = np.polyfit(a.x, a.y, 1)
    return float(b), float(c0), (float(a.x.quantile(0.05)), float(a.x.quantile(0.95)))


def implied(b, c0, rng, xnow, what, when, now):
    inside = rng[0] <= xnow <= rng[1]
    v = round(c0 + b * xnow, 1)
    edge = '높은' if xnow > rng[1] else '낮은'
    return {'what': what, 'when': when, 'value': v if inside else None, 'now': now, 'inside': inside,
            'dir': ('오름' if v > now else '내림'), 'note': '' if inside else f'지금 값이 과거 범위({rng[0]:.1f}~{rng[1]:.1f})보다 {edge} 쪽이라 숫자는 짐작하지 않고 방향만'}


def mtail(s, start='2014-01'):
    s = s.dropna()
    s = s[s.index >= pd.Period(start, 'M')]
    return {'d': [p.strftime('%Y-%m-01') for p in s.index], 'v': [round(float(v), 2) for v in s]}


# 텔레그램에 매번 보낼 만큼 강한 것만: 실효 표본 p<0.02, |r|≥0.6, 2012~18·2019~ 두 구간 모두 같은 방향 |r|≥0.5, 100개월 이상.
# 시차가 0 이면 '동행'이라 예측에 못 쓰므로 뺀다(최소 2개월 앞서야 한다).
PICK = dict(r=0.6, p=0.02, half=0.5, n=100, k=2)   # 2026-11-28: 104쌍 동시 시험이라 다중 검정 보정(BH)을 하면 하나도 남지 않는다 → 두 구간 반복을 엄격히


def describe(row):
    """사람이 읽는 한 줄: 누가 몇 개월 앞서고, 지금 값으로 보면 어느 쪽인가"""
    k = row['best_k']
    lead, lag = (row['ind'], row['asset']) if k > 0 else (row['asset'], row['ind'])
    sign = '같은 방향' if row['best_r'] > 0 else '반대 방향'
    return f"{lead} → {abs(k)}개월 뒤 {lag} ({sign}, 상관 {row['best_r']:+.2f})"


def main():
    c = store.connect()
    S, M = build.load(c)
    IND, AS = indicators(S, M), assets(S)
    res, picks, series = [], [], {}
    for iname, x in IND.items():
        for aname, p in AS.items():
            rate = aname.startswith('중국 국채')
            yoy = (p - p.shift(12)) if rate else (p / p.shift(12) - 1) * 100            # 지수 1년 변화
            fwd = (p.shift(-6) - p) if rate else (p.shift(-6) / p - 1) * 100            # 다음 6개월
            lags = []
            for k in range(-6, 13):
                cc, n = corr(x.shift(k), yoy)
                lags.append({'k': k, 'r': None if cc is None else round(cc, 2), 'n': n})
            good = [l for l in lags if l['r'] is not None]
            if not good:
                continue
            best = max(good, key=lambda l: abs(l['r']))
            c0 = next(l for l in lags if l['k'] == 0)
            lvl, _ = corr(x, fwd)
            d3, _ = corr(x - x.shift(3), fwd)
            a = pd.concat([(x - x.shift(3)).rename('d'), fwd.rename('f')], axis=1).dropna()
            a = a[ok(a.index)]
            upm, dnm = (a[a.d > 0].f.mean(), a[a.d <= 0].f.mean()) if len(a) >= 24 else (None, None)
            ps, ns = p_split(x, fwd)
            k = best['k']
            e1, _ = corr(x.shift(k)[x.index <= pd.Period('2018-12', 'M')], yoy[yoy.index <= pd.Period('2018-12', 'M')])
            e2, _ = corr(x.shift(k)[x.index >= pd.Period('2019-01', 'M')], yoy[yoy.index >= pd.Period('2019-01', 'M')])
            row = {'ind': iname, 'asset': aname, 'r0': c0['r'], 'best_k': k, 'best_r': best['r'], 'n': best['n'], 'p': p_corr(best['r'], best['n']),
                   'lvl6': None if lvl is None else round(lvl, 2), 'd3_6': None if d3 is None else round(d3, 2),
                   'up6': None if upm is None else round(float(upm), 1), 'dn6': None if dnm is None else round(float(dnm), 1), 'p_split': ps, 'n_split': ns,
                   'early': None if e1 is None else round(e1, 2), 'late': None if e2 is None else round(e2, 2), 'lags': lags,
                   'now': round(float(x.iloc[-1]), 2), 'now_d3': round(float(x.iloc[-1] - x.iloc[-4]), 2) if len(x) > 4 else None, 'now_m': str(x.index[-1]),
                   'asset_yoy': round(float(yoy.dropna().iloc[-1]), 2), 'asset_m': str(yoy.dropna().index[-1]), 'unit': '%p' if rate else '%'}
            # 지금 값으로 본 함의: 앞서는 쪽의 지금 값 → |k| 개월 뒤 따라오는 쪽의 짐작
            if k > 0:      # 지표가 앞섬: 지표(지금) → k 개월 뒤 지수 1년 변화
                b, c1, rng = fit(x.shift(k), yoy)
                row['implied'] = implied(b, c1, rng, float(x.iloc[-1]), f'{aname} 1년 변화', str(x.index[-1] + k), row['asset_yoy'])
            elif k < 0:    # 지수가 앞섬: 지수(지금) → |k| 개월 뒤 지표
                b, c1, rng = fit(yoy.shift(-k), x)
                ylast = yoy.dropna()
                row['implied'] = implied(b, c1, rng, float(ylast.iloc[-1]), iname, str(ylast.index[-1] - k), row['now'])
            row['text'] = describe(row) if k != 0 else f"{iname} ↔ {aname} 동행 (상관 {best['r']:+.2f})"
            same = e1 is not None and e2 is not None and np.sign(e1) == np.sign(e2) == np.sign(best['r']) and min(abs(e1), abs(e2)) >= PICK['half']
            row['pick'] = bool(abs(best['r']) >= PICK['r'] and row['p'] is not None and row['p'] < PICK['p'] and same and best['n'] >= PICK['n'] and abs(k) >= PICK['k'])
            row['pick_split'] = bool(ps is not None and ps < 0.05 and not rate)
            res.append(row)
            if row['pick'] or row['pick_split']:
                key = f'{iname}|{aname}'
                series[key] = {'x': mtail(x), 'y': mtail(yoy), 'k': k}
    picks = [r for r in res if r['pick']]
    splits = [r for r in res if r['pick_split']]
    config.DATA.mkdir(parents=True, exist_ok=True)
    (config.DATA / 'pairs.json').write_text(json.dumps({'built': build.datetime.now().strftime('%Y-%m-%d %H:%M'), 'rule': PICK, 'rows': res, 'series': series,
                                                        'picks': [r['ind'] + '|' + r['asset'] for r in picks], 'splits': [r['ind'] + '|' + r['asset'] for r in splits]},
                                                       ensure_ascii=False), encoding='utf-8')
    print(f'pairs: 쌍 {len(res)} · 유의한 선행 {len(picks)} · 유의한 방향 신호 {len(splits)}')
    if '--print' in sys.argv:
        for r in picks:
            print('PICK', r['text'], f"p={r['p']:.3f}", r['early'], r['late'], r.get('implied'))
        for r in splits:
            print('SPLIT', r['ind'], '→', r['asset'], r['up6'], r['dn6'], f"p={r['p_split']:.3f}", 'now_d3', r['now_d3'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
