"""돼지 사이클 재료 → china.db.  python3 collect_hog.py

출처(2026-11-26 확인)
  玄田数据(zhujia.zhuwang.com.cn, akshare): 외삼원 생돈가(일간, 약 1년 창) · 옥수수(일간) · 공식 저량비(주간) · 자돈·2원 모돈 가격 · 비축 냉동육 · 생돈 산능(능번모돈)
  돼지 가격 지수(주간 성교 평균가, 2015~): akshare futures_hog_spot_price
  대련 생돈 선물 LH·옥수수 C(일봉) · 월물 곡선: Sina 선물
  inputs/sows.csv: 능번모돈을 손으로 넣는 칸(무료 출처가 늦을 때, 농업농촌부·통계국 발표 값) — 'date,value[,note]'
玄田 창이 1년뿐이라 매일 받아 DB 에 쌓는다(이미 있는 날은 덮어쓴다).
"""
import json
import re
import sys
from datetime import date

import pandas as pd
import requests

import config  # noqa: F401  (요청 시간 제한도 여기서 켜진다)
import store

SINA = 'https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20x=/InnerFuturesNewService.getDailyKLine?symbol={}'
HDR = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn'}
M = dict(grp='돼지', source='玄田数据', freq='매일', use='돼지', diff=0, dec=2)


def sina(sym):
    t = requests.get(SINA.format(sym), headers=HDR, timeout=30).text
    return [(d, float(c), int(v)) for d, c, v in re.findall(r'"d":"([\d-]+)","o":"[\d.]+","h":"[\d.]+","l":"[\d.]+","c":"([\d.]+)","v":"(\d+)"', t)]


def rows(df, dcol, vcol):
    out = []
    for d, v in zip(df[dcol], df[vcol]):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v == v and v != 0:
            out.append((str(d)[:10], v))
    return out


def sows_from_capacity(df):
    """'2025年10月' 은 그달 말, '2025年三季度（末）' 은 분기 말로 바꾼다. 연도만 있는 줄은 그해 말"""
    q = {'一': '03-31', '二': '06-30', '三': '09-30', '四': '12-31'}
    out = []
    for p, v in zip(df['周期'], df['能繁母猪存栏']):
        p = str(p)
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if not v:
            continue
        m = re.match(r'(\d{4})年(\d{1,2})月', p)
        if m:
            y, mo = int(m[1]), int(m[2])
            d = (pd.Timestamp(y, mo, 1) + pd.offsets.MonthEnd(0)).strftime('%Y-%m-%d')
        elif re.match(r'(\d{4})年(.)季度', p):
            m = re.match(r'(\d{4})年(.)季度', p)
            d = f'{m[1]}-{q.get(m[2], "12-31")}'
        elif re.fullmatch(r'\d{4}', p):
            d = f'{p}-12-31'
        else:
            continue
        out.append((d, v))
    return out


def main():
    import akshare as ak
    c = store.connect()
    c.execute('CREATE TABLE IF NOT EXISTS blob (key TEXT PRIMARY KEY, date TEXT, json TEXT)')
    n, bad, why = 0, [], []

    def job(name, fn):
        nonlocal n
        try:
            n += fn()
        except Exception as e:
            bad.append(f'{name} {type(e).__name__}')
            why.append(f'{name} — {type(e).__name__}: {str(e)[:100]}')
            print(f'hog: {name} 실패 — {type(e).__name__}: {str(e)[:100]}')

    job('외삼원', lambda: store.put(c, 'hog:spot', rows(ak.futures_hog_core(symbol='外三元'), 'date', 'value'), name='생돈 현물가 (외삼원)', unit='위안/kg', **M))
    job('옥수수', lambda: store.put(c, 'hog:corn', rows(ak.futures_hog_cost(symbol='玉米'), 'date', 'value'), name='옥수수 현물가', unit='위안/t', **{**M, 'dec': 0}))
    job('저량비 공식', lambda: store.put(c, 'hog:ratio_off', rows(ak.futures_hog_supply(symbol='猪粮比价'), 'date', 'value'), name='저량비 (공식 주간)', unit='', **{**M, 'freq': '주간'}))
    job('자돈', lambda: store.put(c, 'hog:piglet', rows(ak.futures_hog_cost(symbol='仔猪价格'), 'date', 'value'), name='자돈 가격', unit='위안/kg', **{**M, 'freq': '주간'}))
    job('2원 모돈', lambda: store.put(c, 'hog:gilt', rows(ak.futures_hog_cost(symbol='二元母猪价格'), 'date', 'value'), name='2원 모돈 가격', unit='위안/kg', **{**M, 'freq': '주간'}))
    job('비축 냉동육', lambda: store.put(c, 'hog:reserve', rows(ak.futures_hog_supply(symbol='储备冻猪肉'), 'date', 'value'), name='비축 냉동 돼지고기 수매·방출 (만 톤)', unit='만t', **{**M, 'freq': '수시'}))

    def wk():
        df = ak.futures_hog_spot_price()
        return store.put(c, 'hog:spot_wk', rows(df, '日期', '成交均价'), name='돼지 성교 평균가 (주간, 2015~)', unit='위안/kg', **{**M, 'freq': '주간', 'source': '玄田 돼지가격 지수'})
    job('주간 돈가', wk)

    def sows():
        cap = sows_from_capacity(ak.futures_hog_supply(symbol='生猪产能'))
        man = []
        f = config.INPUTS / 'sows.csv'
        if f.exists():
            for line in f.read_text(encoding='utf-8').splitlines()[1:]:
                p = line.split(',')
                if len(p) >= 2 and p[1].strip():
                    man.append((p[0].strip(), float(p[1])))
        got = dict(cap)
        got.update(dict(man))          # 손으로 넣은 값이 우선
        return store.put(c, 'hog:sows', sorted(got.items()), name='능번모돈 존란 (만 두)', unit='만두', **{**M, 'freq': '월간', 'source': '玄田 생돈 산능 + inputs/sows.csv(농업농촌부·통계국 발표)', 'dec': 0})
    job('능번모돈', sows)

    # 선물: 연속 주력(LH0·C0) 일봉 + LH 월물 곡선(앞으로 12개월, 홀수 달)
    def fut():
        k = 0
        for sym, key, nm, unit in (('LH0', 'fut:lh', '생돈 선물 (대련 LH, 주력)', '위안/t'), ('C0', 'fut:c', '옥수수 선물 (대련 C, 주력)', '위안/t')):
            k += store.put(c, key, [(d, v) for d, v, _ in sina(sym)], name=nm, unit=unit, grp='선물', source='Sina 선물(대련상품거래소)', freq='매일', use='돼지', diff=0, dec=0)
        today = date.today()
        curve = []
        for i in range(0, 15):
            y, m = today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1
            if m % 2 == 0:
                continue
            sym = f'LH{y % 100:02d}{m:02d}'
            try:
                bars = sina(sym)
            except Exception:
                continue
            if bars and bars[-1][0] >= (pd.Timestamp(today) - pd.Timedelta(days=7)).strftime('%Y-%m-%d'):
                curve.append({'m': f'{y}-{m:02d}', 'sym': sym, 'd': bars[-1][0], 'c': bars[-1][1], 'v': bars[-1][2]})
        if curve:
            c.execute('INSERT OR REPLACE INTO blob VALUES (?,?,?)', ('lh_curve', curve[0]['d'], json.dumps(curve)))
        return k
    job('선물', fut)

    # 맥에서 받은 현물·옥수수를 저장소 파일로 남기고(--export), 클라우드에서 玄田이 막히면 그 파일로 채운다
    f = config.INPUTS / 'hog_daily.csv'
    if '--export' in sys.argv:
        q = pd.read_sql("SELECT date, key, value FROM series WHERE key IN ('hog:spot','hog:corn') AND date >= date('now','-400 day')", c)
        q.pivot(index='date', columns='key', values='value').rename(columns={'hog:spot': 'spot', 'hog:corn': 'corn'}).to_csv(f)
        print(f'hog: {f.name} 내보냄')
    elif ('외삼원' in ' '.join(bad) or '옥수수' in ' '.join(bad)) and f.exists():
        d = pd.read_csv(f)
        for col, key in (('spot', 'hog:spot'), ('corn', 'hog:corn')):
            if col in d:
                n += store.put(c, key, [(a, float(b)) for a, b in zip(d['date'], d[col]) if b == b])
        print(f'hog: 玄田이 막혀 {f.name}(맥에서 올린 값)으로 채움')
    c.commit()
    store.log(c, 'hog', not bad, f'{n}행' + (f', 실패: {", ".join(bad)}' if bad else ''))
    print(f'hog: {n}행 · 실패 {bad or "없음"}')
    if why:      # 로그 끝에서 사유가 보이게 종료 직전에 다시 찍는다
        print(f'hog: 실패 하위 작업 {len(why)}개 (종료 코드 {0 if len(bad) < 3 else 1})')
        for w in why:
            print(f'hog:   - {w}')
    return 0 if len(bad) < 3 else 1


if __name__ == '__main__':
    sys.exit(main())
