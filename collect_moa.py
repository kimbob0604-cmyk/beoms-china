"""농업농촌부 축산국 주간 '축산물·사료 집무시장 가격'(전국 500개 현 감시) → china.db.  python3 collect_moa.py [--pages 12] [--export]

  자돈·생돈·돼지고기·옥수수·대두박·비육돈 배합사료 가격(위안/kg)과 전주비·전년비. 玄田 자돈 가격이 8월에서 멈춰 이걸 주 출처로 쓴다.
  http://www.xmsyj.moa.gov.cn/jcyj/ (목록 index_N.htm). 미국 서버에서 막히면 맥에서 --export 로 inputs/moa_weekly.csv 를 써서
  저장소에 올리고, 클라우드는 그 파일을 읽는다(같은 키로 넣는다).
"""
import csv
import re
import sys

import requests

import config
import store

BASE = 'http://www.xmsyj.moa.gov.cn/jcyj/'
HDR = {'User-Agent': 'Mozilla/5.0'}
ITEMS = [('仔猪', 'piglet', '자돈 (집무시장)'), ('生猪', 'hog', '생돈 (집무시장)'), ('猪肉', 'pork', '돼지고기 (집무시장)'),
         ('玉米', 'corn', '옥수수 (집무시장)'), ('豆粕', 'meal', '대두박 (집무시장)'), ('育肥猪配合饲料', 'feed', '비육돈 배합사료 (집무시장)')]
CSV = config.INPUTS / 'moa_weekly.csv'


def listing(pages):
    out = []
    for p in range(pages):
        url = BASE if p == 0 else f'{BASE}index_{p}.htm'
        r = requests.get(url, headers=HDR, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f'목록 {r.status_code}')
        r.encoding = 'utf-8'
        for href, t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
            t = re.sub(r'<[^>]+>|\s+', '', t)
            if '集贸市场价格情况' in t:
                out.append(href if href.startswith('http') else BASE + href.lstrip('./'))
    return list(dict.fromkeys(out))


def parse(url):
    t = requests.get(url, headers=HDR, timeout=30)
    t.encoding = 'utf-8'
    txt = re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', t.text)).replace('&nbsp;', '')
    m = re.search(r'(\d{1,2})月第\d周（采集日为(\d{1,2})月(\d{1,2})日）', txt)
    y = re.search(r'/(\d{4})(\d{2})/t\d', url)
    if not m or not y:
        return None
    yr = int(y[1]) - (1 if int(m[2]) == 12 and int(y[2]) == 1 else 0)
    d = f'{yr}-{int(m[2]):02d}-{int(m[3]):02d}'
    row = {'date': d}
    for zh, k, _ in ITEMS:
        mm = re.search(rf'全国{zh}平均价格(\d+(?:\.\d+)?)元/公斤', txt)
        if mm:
            row[k] = float(mm[1])
    return row if len(row) > 1 else None


def main():
    c = store.connect()
    first = not c.execute("SELECT 1 FROM series WHERE key='moa:piglet' LIMIT 1").fetchone()
    pages = int(sys.argv[sys.argv.index('--pages') + 1]) if '--pages' in sys.argv else (12 if first else 1)
    rows, src = [], '농업농촌부 축산국 주간'
    try:
        for u in listing(pages):
            try:
                r = parse(u)
            except Exception:
                continue          # 한 주가 늦게 답하면 건너뛴다
            if r:
                rows.append(r)
        if not rows:
            raise RuntimeError('보고서를 하나도 못 읽음')
    except Exception as e:
        print(f'moa: 웹에서 못 받음 ({type(e).__name__}: {str(e)[:80]}) — {CSV.name} 를 읽는다')
        if CSV.exists() and not rows:
            with CSV.open(encoding='utf-8') as f:
                rows = [{k: (float(v) if k != 'date' and v else v) for k, v in r.items() if v} for r in csv.DictReader(f)]
            src += ' (맥에서 받아 올린 파일)'
    if '--export' in sys.argv and rows:
        old = {}
        if CSV.exists():
            with CSV.open(encoding='utf-8') as f:
                old = {r['date']: r for r in csv.DictReader(f)}
        for r in rows:
            old[r['date']] = {k: r.get(k, '') for k in ['date'] + [k for _, k, _ in ITEMS]}
        with CSV.open('w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['date'] + [k for _, k, _ in ITEMS])
            w.writeheader()
            for d in sorted(old):
                w.writerow(old[d])
        print(f'moa: {CSV.name} {len(old)}주')
    n = 0
    for zh, k, nm in ITEMS:
        n += store.put(c, f'moa:{k}', [(r['date'], r[k]) for r in rows if k in r], name=nm, grp='돼지', unit='위안/kg', source=src, freq='주간', use='돼지', diff=0, dec=2)
    c.commit()
    store.log(c, 'moa', bool(rows), f'{n}행 · {len(rows)}주' + ('' if rows else ' (못 받음)'))
    print(f'moa: {n}행 · {len(rows)}주 ({min(r["date"] for r in rows) if rows else "-"} ~ {max(r["date"] for r in rows) if rows else "-"})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
