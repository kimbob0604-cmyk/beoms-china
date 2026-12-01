"""한국 연계 ETF — 중국·홍콩 상장이지만 한국 주식에 돈이 들어가는 상품의 매일 규모·자금·조정 매매 추정.  (close_collect.py 가 부른다)

  python3 close_kretf.py [YYYY-MM-DD]     # 오늘 값을 받아 close/flow/kretf.json 에 쌓고 요약을 찍는다

상품 (2026-12-01 조사): 7709 CSOP SK하이닉스 2배 · 7747 CSOP 삼성전자 2배 · 7347 삼성전자 −2배 (홍콩) · 513310 중한반도체(상해, 한국 비중 약 절반) ·
      3121 CSOP KOSPI200 · 3537 KOSPI200 커버드콜 · 3431 홍콩·한국 테크+ (홍콩) · 159687 아태정선(선전, 한국 비중 미확인).
자료: TradingView 스캐너(종가·등락·규모 aum·괴리율·1개월/3개월/연초 자금 유출입), 상해거래소 좌수(513310), 환율·삼성·하이닉스 종가와 거래대금(TradingView).

추정 (공개 자료로 검증되지 않은 계산 — 숫자 옆에 '추정'):
  레버리지 L배 상품의 그날 조정 매매 ≈ L(L−1) × 전일 규모 × 기초자산 등락률  (2배·−2배 모두 기초자산이 움직인 방향으로 사는 쪽)
  자금 유입(설정) ≈ 오늘 규모 − 전일 규모 × (1 + L × 기초자산 등락률)  → 기초자산 노출 변화 = L × 유입
  실제 한국 시장 매매는 스와프 상대 은행의 헤지로 일어나며, 홍콩장이 한국보다 늦게 끝나 하루 늦을 수 있다.
  513310 은 2차 시장 거래대금이 한국으로 가지 않는다 — 새 좌수 설정(QDII 한도 안)만 한국 주식 매수로 이어진다.
"""
import json
import sys
from datetime import date

import requests

import config

DIR = config.ROOT / 'close' / 'flow'
STORE = DIR / 'kretf.json'
TVH = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json', 'Origin': 'https://www.tradingview.com', 'Referer': 'https://www.tradingview.com/'}
P = [  # 코드, TV 티커, 이름, 기초자산(KRX 코드|None), 배수, 통화
    ('7709', 'HKEX:7709', 'SK하이닉스 2배', '000660', 2, 'HKD'),
    ('7747', 'HKEX:7747', '삼성전자 2배', '005930', 2, 'HKD'),
    ('7347', 'HKEX:7347', '삼성전자 −2배', '005930', -2, 'HKD'),
    ('513310', 'SSE:513310', '중한반도체', None, 1, 'CNY'),
    ('3121', 'HKEX:3121', 'KOSPI200', None, 1, 'HKD'),
    ('3537', 'HKEX:3537', 'KOSPI200 커버드콜', None, 1, 'HKD'),
    ('3431', 'HKEX:3431', '홍콩·한국 테크+', None, 1, 'HKD'),
    ('159687', 'SZSE:159687', '아태정선', None, 1, 'CNY'),
]
KR_W_513310 = {'000660': 0.1485, '005930': 0.1395}       # 2026년 3분기 보고 비중 (운용사 공개 상위) — 분기마다 고칠 것
UNDER = {'000660': 'SK하이닉스', '005930': '삼성전자'}


def tv(tickers, cols):
    """시장별 스캐너로 부른다 — global 은 규모·NAV 를 달러로 바꿔 준다(2026-12-01 확인), hongkong·china·korea 는 현지 통화"""
    mk = {'HKEX': 'hongkong', 'SSE': 'china', 'SZSE': 'china', 'KRX': 'korea', 'FX_IDC': 'forex'}
    out = {}
    for m in set(mk.get(t.split(':')[0], 'global') for t in tickers):
        ts = [t for t in tickers if mk.get(t.split(':')[0], 'global') == m]
        r = requests.post(f'https://scanner.tradingview.com/{m}/scan', headers=TVH, data=json.dumps({'symbols': {'tickers': ts}, 'columns': cols}), timeout=30)
        out.update({d['s']: dict(zip(cols, d['d'])) for d in r.json().get('data', [])})
    return out


def load():
    return json.loads(STORE.read_text()) if STORE.exists() else {}


def collect(day):
    cols = ['close', 'change', 'aum', 'nav', 'shares_outstanding', 'nav_discount_premium', 'fund_flows.1M', 'fund_flows.3M', 'fund_flows.YTD', 'Value.Traded', 'volume']
    X = tv([p[1] for p in P] + ['FX_IDC:HKDKRW', 'FX_IDC:CNYKRW', 'KRX:000660', 'KRX:005930'], cols)
    fx = {'HKD': (X.get('FX_IDC:HKDKRW') or {}).get('close'), 'CNY': (X.get('FX_IDC:CNYKRW') or {}).get('close')}
    snap = {'fx': fx, 'under': {}, 'p': {}}
    for k in ('000660', '005930'):
        u = X.get(f'KRX:{k}') or {}
        snap['under'][k] = {'close': u.get('close'), 'chg': u.get('change'), 'amt': (u.get('close') or 0) * (u.get('volume') or 0)}       # 원
    shares = None
    try:                                                     # 513310 규모 = 상해거래소 좌수 × 순자산가치(가격 ÷ (1 + 괴리율))
        import akshare as ak
        x = ak.fund_etf_scale_sse(date=day.replace('-', ''))
        m = x[x['基金代码'].astype(str) == '513310']
        shares = float(m['基金份额'].iloc[0]) if len(m) else None
    except Exception:
        pass
    for code, t, nm, und, L, cur in P:
        d = X.get(t) or {}
        units, nav = d.get('shares_outstanding'), d.get('nav')
        if code == '513310' and shares and d.get('close'):
            units, nav = shares, d['close'] / (1 + (d.get('nav_discount_premium') or 0) / 100)
        # 홍콩 상품: TV 규모(aum, 현지 통화)를 쓴다. TV 좌수·NAV 는 상품마다 어긋나 쓰지 않는다(7347 이 1.7조원으로 나오는 등, 2026-12-01)
        # 513310: 상해거래소 공식 좌수 × NAV(가격 ÷ (1 + 괴리율))
        aum = units * nav if code == '513310' and units and nav else d.get('aum')
        snap['p'][code] = {'close': d.get('close'), 'chg': d.get('change'), 'aum': aum, 'units': units, 'nav': nav, 'prem': d.get('nav_discount_premium'), 'f1m': d.get('fund_flows.1M'),
                           'f3m': d.get('fund_flows.3M'), 'fytd': d.get('fund_flows.YTD'), 'turnover': d.get('Value.Traded'), 'shares': shares if code == '513310' else None}
    S = load()
    S[day] = snap
    DIR.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(S, ensure_ascii=False, separators=(',', ':')))
    return snap


def analyze(day=None):
    """오늘 요약: 상품별 규모(원)·자금·조정 매매 추정, 기초자산별 합계"""
    S = load()
    if not S:
        return None
    days = sorted(S)
    day = day if day in S else days[-1]
    prev = S[days[days.index(day) - 1]] if days.index(day) > 0 else None
    s = S[day]
    rows, under = [], {k: {'name': UNDER[k], 'chg': (s['under'].get(k) or {}).get('chg'), 'amt': (s['under'].get(k) or {}).get('amt'), 'rebal': 0.0, 'flow_exp': 0.0}
                       for k in UNDER}
    for code, t, nm, und, L, cur in P:
        d = s['p'].get(code) or {}
        fx = s['fx'].get(cur) or 0
        aum_krw = (d.get('aum') or 0) * fx
        o = {'code': code, 'name': nm, 'L': L, 'cur': cur, 'chg': d.get('chg'), 'prem': d.get('prem'), 'aum_krw': aum_krw,
             'f1m_krw': (d.get('f1m') or 0) * fx if d.get('f1m') is not None else None, 'f3m_krw': (d.get('f3m') or 0) * fx if d.get('f3m') is not None else None,
             'fytd_krw': (d.get('fytd') or 0) * fx if d.get('fytd') is not None else None, 'flow_krw': None, 'rebal_krw': None}
        pd_ = (prev or {}).get('p', {}).get(code) or {}
        if und and under.get(und) and under[und]['chg'] is not None and aum_krw:
            r = under[und]['chg'] / 100
            base = aum_krw / (1 + L * r)                                  # 전일 규모 짐작(자금 유입이 없다고 볼 때)
            if pd_.get('aum') and d.get('aum') and abs(d['aum'] / pd_['aum'] - 1) > 1e-6:
                base = pd_['aum'] * ((prev or s)['fx'].get(cur) or fx)
                o['flow_krw'] = aum_krw - base * (1 + L * r)
            elif pd_.get('aum'):
                o['stale'] = True             # TV 규모가 전일 그대로(갱신 전) — 자금을 계산하면 가짜 유출이 나온다(2026-12-01)

            o['rebal_krw'] = L * (L - 1) * base * r
            under[und]['rebal'] += o['rebal_krw']
            under[und]['flow_exp'] += L * (o['flow_krw'] or 0)
        elif code == '513310' and d.get('shares') and pd_.get('shares') and d.get('close'):
            nav = d['close'] / (1 + (d.get('prem') or 0) / 100)
            o['flow_krw'] = (d['shares'] - pd_['shares']) * nav * fx
            o['d_shares'] = d['shares'] - pd_['shares']
            for k, w in KR_W_513310.items():
                under[k]['flow_exp'] += o['flow_krw'] * w
        rows.append(o)
    for u in under.values():
        u['total'] = u['rebal'] + u['flow_exp']
        u['pct_amt'] = round(u['total'] / u['amt'] * 100, 1) if u.get('amt') else None
    return {'date': day, 'prev': days[days.index(day) - 1] if prev else None, 'rows': rows, 'under': under, 'n_days': len(days)}


def eok(v, d=0):
    return '–' if v is None else f"{'+' if v > 0 else ('−' if v < 0 else '')}{abs(v) / 1e8:,.{d}f}억"


def lines(A):
    """텔레그램 본문용 #한국 연계 ETF 섹션"""
    if not A:
        return []
    R = {r['code']: r for r in A['rows']}
    out = ['#한국연계ETF']
    for code in ('7709', '7747'):
        r = R.get(code)
        if not r or not r['aum_krw']:
            continue
        u = A['under'][P[[p[0] for p in P].index(code)][3]]
        out.append(f"{r['name']}({code}) {('+' if (r['chg'] or 0) > 0 else '')}{(r['chg'] or 0):.2f}% · 규모 {r['aum_krw'] / 1e12:.2f}조원 · 조정매매 추정 {eok(r['rebal_krw'])}" +
                   (f" · 자금 {eok(r['flow_krw'])}" if r['flow_krw'] is not None else f" · 1개월 자금 {eok(r['f1m_krw'])}" + (' (규모 갱신 전)' if r.get('stale') else '')))
    r = R.get('513310')
    if r and r['aum_krw']:
        out.append(f"중한반도체(513310) {('+' if (r['chg'] or 0) > 0 else '')}{(r['chg'] or 0):.2f}% · 규모 {r['aum_krw'] / 1e12:.2f}조원 · 괴리 {r['prem'] or 0:+.2f}%" +
                   (f" · 설정 {eok(r['flow_krw'])}(한국 몫 약 {eok(r['flow_krw'] * sum(KR_W_513310.values()))})" if r.get('flow_krw') is not None else ''))
    for k, u in A['under'].items():
        if u['total']:
            out.append(f"→ {u['name']} 노출 변화 추정 {eok(u['total'])}" + (f" (그날 거래대금의 {u['pct_amt']:+.1f}%)" if u['pct_amt'] is not None else ''))
    small = [R[c] for c in ('3121', '3537', '3431') if R.get(c) and R[c]['aum_krw']]
    if small:
        out.append(f"KOSPI200 등 소형 3종 규모 {sum(r['aum_krw'] for r in small) / 1e8:,.0f}억원 · 1개월 자금 {eok(sum(r['f1m_krw'] or 0 for r in small))}")
    return out


def run(day):
    try:
        collect(day)
    except Exception as e:
        print('kretf: 수집 실패 —', type(e).__name__, str(e)[:100])
    return analyze(day)


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    A = run(d)
    print('\n'.join(lines(A)))
