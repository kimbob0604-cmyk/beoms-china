"""시장 시세(yfinance) → china.db.  python3 collect_mkt.py   (처음엔 2010년부터, 그 뒤 최근 3개월)"""
import sys
import warnings

import store

warnings.filterwarnings('ignore')
A = [  # key, 티커, 이름, 묶음
    ('muyuan', '002714.SZ', '무위안 (牧原)', '양돈주'), ('wens', '300498.SZ', '원스 (温氏)', '양돈주'), ('newhope', '000876.SZ', '뉴호프 (新希望)', '양돈주'),
    ('hogetf', '159865.SZ', '양돈 ETF (159865)', '양돈주'),
    ('hsi', '^HSI', '항셍', '지수'),
    ('cny', 'CNY=X', '위안/달러', '환율'),
]


def main():
    import yfinance as yf
    c = store.connect()
    n, miss = 0, []
    for key, tk, nm, grp in A:
        have = c.execute('SELECT count(*) FROM series WHERE key=?', (f'px:{key}',)).fetchone()[0]
        kw = {'start': '2010-01-01'} if have < 300 else {'period': '3mo'}
        try:
            s = yf.download(tk, interval='1d', progress=False, auto_adjust=True, **kw)['Close'].squeeze().dropna()
        except Exception:
            s = []
        if len(s) == 0:
            miss.append(nm)
            continue
        n += store.put(c, f'px:{key}', [(str(i.date()), float(v)) for i, v in s.items()], name=nm, grp=grp, unit='', source='Yahoo Finance', freq='매일', use='시장', diff=0, dec=2)
    # 야후가 이력을 주지 않는 지수는 Sina(akshare)로
    import akshare as ak
    for key, fn, sym, nm in (('csi300', 'index_zh_daily_sina', 'sh000300', 'CSI300'), ('hstech', 'index_hk_daily_sina', 'HSTECH', '항셍테크')):
        try:
            d = getattr(ak, fn)(symbol=sym)
            n += store.put(c, f'px:{key}', [(str(a)[:10], float(b)) for a, b in zip(d['date'], d['close']) if str(a)[:10] >= '2010-01-01'], name=nm, grp='지수', unit='', source='Sina', freq='매일', use='시장', diff=0, dec=2)
        except Exception as e:
            miss.append(nm)
            print('mkt:', nm, type(e).__name__, str(e)[:80])
    c.commit()
    store.log(c, 'mkt', len(miss) < 3, f'{n}행' + (f', 못 받음: {", ".join(miss)}' if miss else ''))
    print(f'mkt: {n}행 · 못 받음 {miss or "없음"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
