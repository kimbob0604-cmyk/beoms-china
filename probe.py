"""출처 접속 시험: 지금 이 컴퓨터(또는 클라우드 서버)에서 각 출처가 열리는지 HTTP 코드와 걸린 시간을 찍는다.
  python3 probe.py        → 표 출력 + public/data/probe.json"""
import json
import time
from datetime import datetime

import requests

import config

H = {'User-Agent': 'Mozilla/5.0'}
URLS = [
    ('玄田 돼지 (zhuwang)', 'https://zhujia.zhuwang.com.cn/'),
    ('Sina 선물 LH', 'https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20x=/InnerFuturesNewService.getDailyKLine?symbol=LH0'),
    ('동방재부 데이터센터', 'https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_ECONOMY_CPI&columns=ALL&pageSize=1'),
    ('국가통계국 발표', 'https://www.stats.gov.cn/sj/zxfb/'),
    ('국가통계국 데이터 포털', 'https://data.stats.gov.cn/easyquery.htm'),
    ('Sina 지수', 'https://finance.sina.com.cn/realstock/company/sh000300/hisdata/klc_kl.js'),
    ('Yahoo', 'https://query1.finance.yahoo.com/v8/finance/chart/002714.SZ?range=5d&interval=1d'),
    ('농업농촌부', 'https://www.moa.gov.cn/'),
    ('농업농촌부 축산국 주간', 'http://www.xmsyj.moa.gov.cn/jcyj/'),
    ('발개위', 'https://www.ndrc.gov.cn/'),
    ('상해항운교역소', 'https://www.sse.net.cn/'),
]


def main():
    rows = []
    for name, url in URLS:
        t = time.time()
        try:
            r = requests.get(url, headers={**H, 'Referer': 'https://finance.sina.com.cn'} if 'sina' in url else H, timeout=25)
            code, size = r.status_code, len(r.content)
        except Exception as e:
            code, size = type(e).__name__, 0
        rows.append({'name': name, 'url': url, 'code': code, 'bytes': size, 'sec': round(time.time() - t, 1)})
        print(f'{name:22s} {code!s:>22s} {size:>8d}B {rows[-1]["sec"]:>5.1f}s')
    config.DATA.mkdir(parents=True, exist_ok=True)
    (config.DATA / 'probe.json').write_text(json.dumps({'at': datetime.now().strftime('%Y-%m-%d %H:%M'), 'rows': rows}, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
