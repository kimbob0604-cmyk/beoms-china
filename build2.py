"""2단계 화면용 JSON: growth.json(자체 활동지수) · credit.json(신용 임펄스·M1−M2·금리) · property.json · external.json · market.json
build.py 가 불러 쓴다. 계산식은 화면에 그대로 적는다.

자체 활동지수 (SF Fed CCAT·Capital Economics CAP 방식을 무료 자료로): 산업생산·소매·고정투자(당월)·전력·수출 전년비, 제조업·비제조업 PMI(−50)를
2012~2019(코로나 전) 평균·표준편차로 표준화(z, ±3으로 자름)해 평균. 0 = 2010년대 평균 속도, −1 = 그보다 표준편차 하나만큼 약함.
신용 임펄스 (NY Fed 정의를 대출로): 최근 12개월 신규 대출 합 − 그 1년 전 12개월 합, 를 최근 4분기 명목 GDP 로 나눈 %.
  사회융자(정부채 포함)는 무료 출처가 약 7개월 늦어 같은 식을 따로 그린다.
"""
import numpy as np
import pandas as pd

from build import at, chg, r, tail

ACT = [('gr:ip', '산업생산', False), ('gr:retail', '소매판매', False), ('gr:fai', '고정투자(당월)', False), ('gr:power', '전력 소비', False),
       ('ex:exports', '수출', False), ('gr:pmi_m', '제조업 PMI', True), ('gr:pmi_s', '비제조업 PMI', True)]
BASE = ('2012-01-01', '2019-12-31')
HZ = {'6개월': 182, '12개월': 365}


def monthly(s):
    s = s.dropna()
    s.index = pd.to_datetime(s.index)
    return s.groupby(s.index.to_period('M')).last()


def events(mask, gap=6):
    """True 인 달 중 gap 개월 안의 반복은 한 번만"""
    out, last = [], None
    for p, v in mask.items():
        if v and (last is None or (p - last).n >= gap):
            out.append(p)
            last = p
    return out


def evidence(px, periods, start=None):
    """신호 달 말 뒤 px 수익률 vs 아무 달"""
    px = px.dropna()
    idx = pd.to_datetime(px.index)
    s = pd.Series(px.values, index=idx)
    def fwd(t0, days):
        a = s[s.index >= t0]
        if a.empty:
            return None
        b = s[s.index >= a.index[0] + pd.Timedelta(days=days)]
        return None if b.empty else (b.iloc[0] / a.iloc[0] - 1) * 100
    row = {'n': len(periods), 'dates': [str(p) for p in periods[-4:]]}
    months = pd.period_range(start or periods[0] if periods else '2012-01', s.index[-1].to_period('M'), freq='M') if len(periods) else []
    for h, days in HZ.items():
        v = [x for x in (fwd(p.to_timestamp(how='end'), days) for p in periods) if x is not None]
        b = [x for x in (fwd(p.to_timestamp(how='end'), days) for p in months) if x is not None]
        row[h] = {'mean': r(np.mean(v), 1) if v else None, 'win': r(np.mean([x > 0 for x in v]) * 100, 0) if v else None, 'n': len(v),
                  'base': r(np.mean(b), 1) if b else None}
    return row


def mtail(s, n=None, d=2):
    s = s.dropna()
    s = s if n is None else s.tail(n)
    return {'d': [p.strftime('%Y-%m-01') for p in s.index], 'v': [r(v, d) for v in s]}


def growth(S, M):
    comp, zs = [], {}
    for k, nm, pmi in ACT:
        if k not in S:
            continue
        m = monthly(S[k])
        if pmi:
            m = m - 50
        base = m[(m.index >= pd.Period(BASE[0], 'M')) & (m.index <= pd.Period(BASE[1], 'M'))]
        z = ((m - base.mean()) / base.std()).clip(-3, 3)
        zs[nm] = z
        comp.append({'k': k, 'name': nm, 'last': r(S[k].dropna().iloc[-1], 1), 'date': S[k].dropna().index[-1], 'z': r(z.iloc[-1], 2), 'z3': r(z.tail(3).mean(), 2),
                     'avg': r(base.mean() + (50 if pmi else 0), 1)})
    Z = pd.DataFrame(zs)
    act = Z.mean(axis=1, skipna=True)[Z.notna().sum(axis=1) >= 4]
    act3 = act.rolling(3).mean()
    gdp = S.get('cn:gdp_real', pd.Series(dtype=float))
    # 활동지수 0선 교차(아래→위) 뒤 CSI300
    up = (act3 > act3.shift(1)) & (act3.shift(1) < act3.shift(2)) & (act3 < 0)
    return {'act': {'last': r(act.iloc[-1], 2), 'last3': r(act3.iloc[-1], 2), 'date': act.index[-1].strftime('%Y-%m-01'), 'prev3': r(act3.iloc[-4], 2) if len(act3) > 4 else None,
                    'series': mtail(act[act.index >= pd.Period('2013-01', 'M')], None, 2), 's3': mtail(act3[act3.index >= pd.Period('2013-01', 'M')], None, 2),
                    'pct': r((act.dropna() <= act.iloc[-1]).mean() * 100, 0)},
            'comp': comp, 'gdp': tail(gdp[gdp.index >= '2013-01-01'], None, 1),
            'ev_turn': evidence(S['px:csi300'], events(up.dropna()), '2013-01') if 'px:csi300' in S else None}


def credit(S):
    loans = monthly(S['cr:loans'])
    gq = S['cn:gdp_q_nom'].dropna()
    gq.index = pd.to_datetime(gq.index).to_period('M')
    g4 = gq.rolling(4).sum()                                   # 최근 4분기 명목 GDP
    g4m = g4.reindex(pd.period_range(g4.index[0], loans.index[-1], freq='M')).ffill()
    def impulse(flow):
        s12 = flow.rolling(12).sum()
        return ((s12 - s12.shift(12)) / g4m.reindex(s12.index) * 100).dropna()
    imp = impulse(loans)
    tsf = monthly(S['cr:tsf']) if 'cr:tsf' in S else None
    imp_tsf = impulse(tsf) if tsf is not None else None
    m1, m2 = monthly(S['cr:m1']), monthly(S['cr:m2'])
    gap = (m1 - m2).dropna()
    # 우리 자료로 잰 시차: 신용 임펄스(k 개월 전) ↔ 활동지수 상관 — 활동지수가 필요해 growth() 뒤에 붙인다
    up = (imp > imp.shift(1)) & (imp.shift(1) > imp.shift(2)) & (imp.shift(2) <= imp.shift(3)) & (imp < 0)
    gap_up = (gap > gap.shift(1)) & (gap.shift(1) > gap.shift(2)) & (gap.shift(2) <= gap.shift(3)) & (gap < 0)
    cgb10, cgb2 = S['rt:cgb10'].dropna(), S['rt:cgb2'].dropna()
    return {'imp': {'last': r(imp.iloc[-1], 2), 'date': imp.index[-1].strftime('%Y-%m-01'), 'prev6': r(imp.iloc[-7], 2), 'series': mtail(imp[imp.index >= pd.Period('2012-01', 'M')], None, 2),
                    'tsf': mtail(imp_tsf[imp_tsf.index >= pd.Period('2016-01', 'M')], None, 2) if imp_tsf is not None else None,
                    'tsf_last': r(imp_tsf.iloc[-1], 2) if imp_tsf is not None else None, 'tsf_date': imp_tsf.index[-1].strftime('%Y-%m-01') if imp_tsf is not None else None,
                    'loans12': r(loans.tail(12).sum() / 1e4, 1), 'loans12_prev': r(loans.iloc[-24:-12].sum() / 1e4, 1), 'gdp4': r(g4m.iloc[-1] / 1e4, 1)},
            'loans': mtail(loans[loans.index >= pd.Period('2018-01', 'M')], None, 0), 'loans_last': r(loans.iloc[-1], 0), 'loans_date': loans.index[-1].strftime('%Y-%m-01'),
            'gap': {'last': r(gap.iloc[-1], 1), 'm1': r(m1.iloc[-1], 1), 'm2': r(m2.iloc[-1], 1), 'date': gap.index[-1].strftime('%Y-%m-01'), 'series': mtail(gap[gap.index >= pd.Period('2012-01', 'M')], None, 1)},
            'rates': {'lpr1': r(S['rt:lpr1'].dropna().iloc[-1], 2), 'lpr5': r(S['rt:lpr5'].dropna().iloc[-1], 2), 'lpr_date': S['rt:lpr1'].dropna().index[-1],
                      'cgb10': r(cgb10.iloc[-1], 2), 'cgb2': r(cgb2.iloc[-1], 2), 'date': cgb10.index[-1], 'cgb10_1y': r(cgb10.iloc[-1] - (at(cgb10, 365) or np.nan), 2),
                      'real': None, 'series': tail(cgb10[cgb10.index >= '2015-01-01'], None, 2), 'lpr_s': tail(S['rt:lpr1'][S['rt:lpr1'].index >= '2019-08-20'], None, 2)},
            'ev_imp': evidence(S['px:csi300'], events(up.dropna()), '2012-01'), 'ev_gap': evidence(S['px:csi300'], events(gap_up.dropna()), '2012-01'),
            '_imp': imp, '_gap': gap}


def lead(x, y, max_k=15):
    """x 를 k 개월 앞으로 밀었을 때 y 와의 상관 — 가장 높은 k"""
    out = []
    for k in range(0, max_k + 1):
        a = pd.concat([x.shift(k), y], axis=1).dropna()
        a = a[(a.index < pd.Period('2020-01', 'M')) | (a.index > pd.Period('2021-12', 'M'))]      # 코로나 기저효과 기간은 뺀다
        if len(a) > 24:
            out.append({'k': k, 'r': r(a.corr().iloc[0, 1], 2)})
    best = max(out, key=lambda x: x['r'] or -9) if out else None
    return {'rows': out, 'best': best}


def prop_manual():
    """민간 부동산 자료(손입력): 100대 개발사 누계 매출(中指·克而瑞), 50개 중점 도시 거래 면적 전년비(克而瑞) — 매달 기사 숫자를 inputs/property_hf.csv 에"""
    import config
    f = config.INPUTS / 'property_hf.csv'
    if not f.exists():
        return []
    d = pd.read_csv(f).sort_values('date')
    return [{k: (None if pd.isna(v) else v) for k, v in row.items()} for row in d.to_dict('records')][-12:]


def prop(S):
    ks = ['re:inv', 're:start', 're:sales_area', 're:sales_val', 're:funds', 're:unsold', 're:new_mom', 're:new_yoy', 're:new_up', 're:old_mom', 're:old_yoy', 're:old_up']
    out = {}
    for k in ks:
        if k in S:
            s = S[k].dropna()
            out[k.split(':')[1]] = {'last': r(s.iloc[-1], 2), 'date': s.index[-1], 'prev': r(s.iloc[-2], 2) if len(s) > 1 else None, 'series': tail(s, None, 2)}
    out['manual'] = prop_manual()
    return out


def external(S):
    out = {}
    for k in ('ex:exports', 'ex:imports'):
        s = S[k].dropna()
        out[k.split(':')[1]] = {'last': r(s.iloc[-1], 1), 'date': s.index[-1], 'avg3': r(s.tail(3).mean(), 1), 'series': tail(s[s.index >= '2015-01-01'], None, 1)}
    for k in ('ex:bdi', 'ex:ec', 'ex:rb', 'ex:rb_inv'):
        if k in S:
            s = S[k].dropna()
            out[k.split(':')[1]] = {'last': r(s.iloc[-1], 0), 'date': s.index[-1], 'c1m': chg(s, 30), 'c3m': chg(s, 91), 'c1y': chg(s, 365), 'series': tail(s[s.index >= '2021-01-01'], None, 0)}
    return out


def market(S, M):
    rows = []
    for k in ('px:csi300', 'px:hstech', 'px:hsi', 'px:hogetf', 'px:cny', 'rt:cgb10'):
        if k not in S:
            continue
        s = S[k].dropna()
        diff = k.startswith('rt:')
        rows.append({'k': k, 'name': M[k]['name'], 'last': r(s.iloc[-1], 3 if k == 'px:cny' else 2), 'date': s.index[-1],
                     'c1m': chg(s, 30, not diff), 'c3m': chg(s, 91, not diff), 'c1y': chg(s, 365, not diff), 'diff': diff,
                     'hi': None if diff else r((s.iloc[-1] / s.tail(750).max() - 1) * 100, 0)})
    csi = S['px:csi300'].dropna()
    return {'rows': rows, 'csi': tail(csi[csi.index >= '2015-01-01'], None, 0), 'hstech': tail(S['px:hstech'].dropna(), None, 0) if 'px:hstech' in S else None,
            'cny': tail(S['px:cny'].dropna()[S['px:cny'].dropna().index >= '2015-01-01'], None, 3) if 'px:cny' in S else None}


def build(S, M, dump, now):
    g = growth(S, M)
    cr = credit(S)
    act_m = pd.Series(g['act']['series']['v'], index=pd.PeriodIndex(g['act']['series']['d'], freq='M'))
    cr['lead'] = lead(cr.pop('_imp'), act_m)
    cr['lead_gap'] = lead(cr.pop('_gap'), act_m)
    p = prop(S)
    ex = external(S)
    mk = market(S, M)
    for name, obj in (('growth.json', g), ('credit.json', cr), ('property.json', p), ('external.json', ex), ('market.json', mk)):
        dump(name, {'built': now, **obj})
    return {'growth': g, 'credit': cr, 'property': p, 'external': ex, 'market': mk}
