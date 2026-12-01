"""중화권 마감 — 수급·매크로 이력 (차트북용).  python3 close_flows.py   (close_collect.py 가 부른다)

close/flow/<이름>.csv (date,value) 로 쌓고, 요약(F['flows'])을 돌려준다. 받기 실패하면 지난 파일을 그대로 쓴다.
- south   남향자금 일별 순매수(억, 동방재부 沪深港通 历史)          · south_cum  누적
- margin  A주 융자융권 잔액(억위안, 동방재부 datacenter — 범스 매크로 collect_kr.china 와 같은 출처)
- cn10 · us10 · spread   중국·미국 10년 국채(%), 금리차(%p) (동방재부 中美国债收益率)
- cny     위안/달러 (Yahoo CNY=X)
- tw_*    대만 3대 기관 일별 순매수(억 대만달러, TWSE BFI82U) — 실행마다 빈 날을 30개까지 채움(약 반년치가 며칠에 걸쳐 찬다)
- amt     A주 거래대금(억위안, 상하이+선전 종합) — 매일 Sina 값을 쌓는다(과거치 출처 push2 는 자주 막혀 쓰지 않음)
"""
import time
from datetime import date, timedelta
from pathlib import Path

import requests

import config

DIR = config.ROOT / 'close' / 'flow'
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36'}


def load(name):
    p = DIR / f'{name}.csv'
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text().splitlines()[1:]:
        d, v = line.split(',')
        out[d] = float(v)
    return out


def save(name, rows: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f'{name}.csv').write_text('date,value\n' + '\n'.join(f'{d},{v}' for d, v in sorted(rows.items())))


def merge(name, new: dict):
    cur = load(name)
    cur.update({d: v for d, v in new.items() if v == v})
    save(name, cur)
    return cur


def south():
    import akshare as ak
    d = ak.stock_hsgt_hist_em(symbol='南向资金')
    d = d[d['当日成交净买额'].notna()]
    rows = {str(a)[:10]: float(b) for a, b in zip(d['日期'], d['当日成交净买额'])}
    merge('south', rows)


def margin():
    rows = {}
    for p in (1, 2):
        j = requests.get('https://datacenter-web.eastmoney.com/api/data/v1/get', params={'reportName': 'RPTA_RZRQ_LSHJ', 'columns': 'DIM_DATE,RZRQYE', 'sortColumns': 'dim_date',
                         'sortTypes': -1, 'pageSize': 500, 'pageNumber': p}, headers=UA, timeout=40).json()
        data = (j.get('result') or {}).get('data') or []
        rows.update({x['DIM_DATE'][:10]: round(x['RZRQYE'] / 1e8, 1) for x in data if x.get('RZRQYE')})
        if len(data) < 500:
            break
    merge('margin', rows)


def yields():
    import akshare as ak
    d = ak.bond_zh_us_yield_em(start_date=(date.today() - timedelta(days=3 * 366)).strftime('%Y%m%d'))
    ds = [str(x)[:10] for x in d['日期']]
    cn = dict(zip(ds, d['中国国债收益率10年'].astype(float)))
    us = dict(zip(ds, d['美国国债收益率10年'].astype(float)))
    merge('cn10', cn)
    merge('us10', us)
    merge('spread', {k: round(cn[k] - us[k], 4) for k in ds if cn.get(k) == cn.get(k) and us.get(k) == us.get(k) and cn.get(k) is not None and us.get(k) is not None})


def cny():
    import yfinance as yf
    s = yf.download('CNY=X', period='3y', progress=False, auto_adjust=True)['Close'].squeeze().dropna()
    merge('cny', {str(i.date()): round(float(v), 4) for i, v in s.items()})


def taiwan(today):
    """하루 몇 번까지만: 최근 190일 중 빈 평일을 새것부터 30개까지(3.2초 간격). 두 번 연속 실패하면 멈춘다 — TWSE 는 자주 부르면 한동안 막는다(2026-12-01)"""
    have = load('tw_total')
    todo = [d for d in (today - timedelta(days=i) for i in range(190)) if d.weekday() < 5 and d.isoformat() not in have][:30]
    new = {'tw_total': {}, 'tw_foreign': {}, 'tw_trust': {}, 'tw_dealer': {}}
    bad = 0
    for d in todo:
        try:
            j = requests.get('https://www.twse.com.tw/rwd/zh/fund/BFI82U', params={'type': 'day', 'dayDate': d.strftime('%Y%m%d'), 'response': 'json'}, headers=UA, timeout=8).json()
            bad = 0
        except Exception:
            bad += 1
            if bad >= 2:
                print('flows: TWSE 응답 없음 — 이번엔 여기까지')
                break
            continue
        finally:
            time.sleep(3.2)
        if j.get('stat') != 'OK':
            continue                      # 휴장일
        v = {r[0]: float(r[3].replace(',', '')) / 1e8 for r in j['data']}
        k = d.isoformat()
        new['tw_total'][k] = round(v.get('合計', 0), 1)
        new['tw_foreign'][k] = round(sum(x for n, x in v.items() if n.startswith('外資')), 1)
        new['tw_trust'][k] = round(v.get('投信', 0), 1)
        new['tw_dealer'][k] = round(sum(x for n, x in v.items() if n.startswith('自營商')), 1)
    for n, rows in new.items():
        merge(n, rows)


def amount(today, amt_today):
    if amt_today:
        merge('amt', {today.isoformat(): round(amt_today, 0)})
    # 과거치는 동방재부 일봉(push2)뿐인데 자주 막히고, 막히면 akshare 가 수십 분 기다린다(2026-12-01) → 매일 쌓기만 한다


# 중국 ETF 순설정(좌수 변화 × 종가) — 상해거래소 ETF 일별 좌수(akshare fund_etf_scale_sse) + Sina ETF 일봉
ETF = {
    'etf_broad': ('광역지수 ETF(국가대 프록시)', ['510300', '510310', '510330', '510050', '510500', '512100', '588000', '588080']),
    'etf_chip': ('반도체 ETF', ['512480', '512760', '588200']),
    'etf_hk': ('홍콩·중개 ETF(본토 상장)', ['513180', '513130', '513050', '513330']),
    'etf_kr': ('중한반도체 ETF(513310)', ['513310']),        # 2026-12-01 한국 연계 ETF 추적
}
SHARES = DIR / 'etf_shares.json'


def etf(today, limit=40):
    import json as _j
    import akshare as ak
    have = _j.loads(SHARES.read_text()) if SHARES.exists() else {}
    want = {c for _, cs in ETF.values() for c in cs}
    # 빈 날 + 새로 넣은 종목이 빠진 날(자료가 있던 날만) — 새 종목을 추가하면 과거치를 다시 받는다
    todo = [d for d in (today - timedelta(days=i) for i in range(730)) if d.weekday() < 5 and (d.isoformat() not in have or (have[d.isoformat()] and not want <= set(have[d.isoformat()]) and any(c not in have[d.isoformat()] for c in ETF['etf_kr'][1])))][:limit]
    for d in todo:
        try:
            x = ak.fund_etf_scale_sse(date=d.strftime('%Y%m%d'))
        except Exception:
            time.sleep(2)
            continue
        have[d.isoformat()] = {str(c): float(v) for c, v in zip(x['基金代码'], x['基金份额']) if str(c) in want} if len(x) else {}
        time.sleep(0.6)
    DIR.mkdir(parents=True, exist_ok=True)
    SHARES.write_text(_j.dumps(have, separators=(',', ':')))
    px = {}
    for c in want:
        try:
            h = ak.fund_etf_hist_sina(symbol='sh' + c)
            px[c] = dict(zip(h['date'].astype(str).str[:10], h['close'].astype(float)))
        except Exception:
            pass
        time.sleep(0.3)
    days = sorted(k for k, v in have.items() if v)
    for key, (_, codes) in ETF.items():
        rows = {}
        for a, b in zip(days, days[1:]):
            tot, ok = 0.0, False
            for c in codes:
                if c in have[a] and c in have[b] and px.get(c, {}).get(b):
                    tot += (have[b][c] - have[a][c]) * px[c][b] / 1e8
                    ok = True
            if ok:
                rows[b] = round(tot, 2)
        save(key, rows)                       # 좌수 파일에서 매번 다시 계산

def series(name, start=None):
    rows = load(name)
    L = sorted(rows.items())
    if start:
        L = [x for x in L if x[0] >= start]
    return [a for a, _ in L], [b for _, b in L]


def summary():
    """마지막 값과 변화 — 글 단계와 화면이 쓴다"""
    def last(name, back=None):
        d, v = series(name)
        if not v:
            return None
        o = {'date': d[-1], 'last': v[-1]}
        if back:
            for k, n in back.items():
                o[k] = round(v[-1] - v[-1 - n], 2) if len(v) > n else None
        return o
    d, v = series('south')
    s = {'date': d[-1], 'last': v[-1], 'sum5': round(sum(v[-5:]), 1), 'sum20': round(sum(v[-20:]), 1), 'ytd': round(sum(x for a, x in zip(d, v) if a[:4] == d[-1][:4]), 0)} if v else None
    d, v = series('tw_total')
    tw = {'date': d[-1], 'last': v[-1], 'sum5': round(sum(v[-5:]), 1), 'sum20': round(sum(v[-20:]), 1)} if v else None
    etfs = {}
    for k, (nm, _) in ETF.items():
        d, v = series(k)
        if v:
            etfs[k] = {'name': nm, 'date': d[-1], 'last': v[-1], 'sum5': round(sum(v[-5:]), 1), 'sum20': round(sum(v[-20:]), 1)}
    return {'south': s, 'margin': last('margin', {'d1': 1, 'd5': 5, 'd20': 20}), 'cn10': last('cn10', {'d5': 5}), 'us10': last('us10', {'d5': 5}),
            'spread': last('spread', {'d20': 20}), 'cny': last('cny', {'d5': 5}), 'tw': tw, 'etf': etfs, 'amt': last('amt', {'d1': 1}), 'unit': {'south': '억(동방재부)', 'margin': '억위안', 'tw': '억 대만달러', 'amt': '억위안'}}


def run(today, amt_today=None):
    for name, fn in (('south', south), ('margin', margin), ('yields', yields), ('cny', cny), ('taiwan', lambda: taiwan(today)), ('amount', lambda: amount(today, amt_today)), ('etf', lambda: etf(today))):
        t0 = time.time()
        try:
            fn()
        except Exception as e:
            print(f'flows: {name} 실패 — {type(e).__name__} {str(e)[:80]}')
        print(f'flows: {name} {time.time() - t0:.0f}초', flush=True)
        time.sleep(0.5)
    return summary()


if __name__ == '__main__':
    import json
    print(json.dumps(run(date.today()), ensure_ascii=False, indent=1))
