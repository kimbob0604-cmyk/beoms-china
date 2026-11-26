"""성장·신용·부동산·대외 재료 → china.db.  python3 collect_activity.py [--pages 30]

동방재부·Sina(akshare): 산업생산·소매·고정투자(당월)·PMI·전력·수출입·신규대출·M1·M2·사회융자(약 7개월 늦음)·LPR·국채·BDI
                         GDP 누계 명목값(신용 임펄스 분모)
국가통계국 발표문(www.stats.gov.cn/sj/zxfb/): 전국 부동산(투자·착공·판매·자금, 누계 전년비) · 70개 도시 주택가격(도시별 표 → 평균·오른 도시 수)
Sina 선물: 컨테이너 운임(상해 EC 주력) · 철근(RB 주력) / 동방재부: 철근 거래소 재고
월 자료 날짜는 그달 1일(YYYY-MM-01).
"""
import re
import sys

import requests

import store

NBS = 'https://www.stats.gov.cn/sj/zxfb/'
HDR = {'User-Agent': 'Mozilla/5.0'}


def ym(s):
    s = str(s)
    m = re.match(r'(\d{4})年(\d{1,2})月', s) or re.match(r'(\d{4})[.-](\d{1,2})$', s) or re.match(r'(\d{4})(\d{2})$', s)
    return f'{m[1]}-{int(m[2]):02d}-01' if m else None


def num(x):
    try:
        x = float(str(x).replace('%', '').replace(',', ''))
        return x if x == x else None
    except (TypeError, ValueError):
        return None


def col(df, dcol, vcol, conv=ym):
    return [(conv(a), num(b)) for a, b in zip(df[dcol], df[vcol]) if conv(a) and num(b) is not None]


def nbs_pages(pages, keyword):
    """국가통계국 최신 발표 목록에서 제목에 keyword 가 든 글 [(제목, url)]"""
    out, seen = [], set()
    for p in range(pages):
        try:
            r = requests.get(NBS if p == 0 else f'{NBS}index_{p}.html', headers=HDR, timeout=30)
        except Exception:
            break
        r.encoding = 'utf-8'
        for href, title in re.findall(r'href="([^"]+\.html)"[^>]*>\s*([^<]*)<', r.text):
            if keyword in title and href not in seen:
                seen.add(href)
                out.append((title.strip(), href if href.startswith('http') else NBS + href.lstrip('./')))
    return out


def text(url):
    t = requests.get(url, headers=HDR, timeout=30)
    t.encoding = 'utf-8'
    return re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', t.text))


def pct(txt, pat):
    m = re.search(pat + r'[^。；，]*?(增长|下降|持平)(\d+(?:\.\d+)?)?%', txt)
    if not m:
        return None
    return 0.0 if m[1] == '持平' else float(m[2]) * (1 if m[1] == '增长' else -1)


def property_releases(pages):
    out = {}
    for title, url in nbs_pages(pages, '房地产市场基本情况'):
        m = re.search(r'(\d{4})年1?[—-]?(\d{1,2})月份', title)
        if not m:
            continue
        d = f'{m[1]}-{int(m[2]):02d}-01'
        try:
            t = text(url)
        except Exception:
            continue
        out[d] = {'inv': pct(t, r'全国房地产开发投资\d+亿元，同比'), 'start': pct(t, r'房屋新开工面积\d+万平方米，'),
                  'sales_area': pct(t, r'新建商品房销售面积\d+万平方米，同比'), 'sales_val': pct(t, r'新建商品房销售额\d+亿元，'),
                  'funds': pct(t, r'房地产开发企业到位资金\d+亿元，同比'), 'unsold': pct(t, r'新建商品房待售面积\d+万平方米，同比')}
    return out


def city_prices(pages):
    """70개 도시 표 1(신규)·표 2(기존 주택): 도시별 전월비·전년비 → 평균과 전월보다 오른 도시 수"""
    out = {}
    for title, url in nbs_pages(pages, '70个大中城市商品住宅销售价格变动情况'):
        m = re.search(r'(\d{4})年(\d{1,2})月份', title)
        if not m:
            continue
        d = f'{m[1]}-{int(m[2]):02d}-01'
        try:
            t = text(url)
        except Exception:
            continue
        row = {}
        for key, a, b in (('new', '表1', '表2'), ('old', '表3', '表4')):
            i, j = t.find(a), t.find(b, t.find(a) + 2)
            seg = t[i:j if j > i else i + 6000] if i >= 0 else ''
            cells = re.findall(r'([一-龥]{2,4})(\d{2,3}\.\d)(\d{2,3}\.\d)(\d{2,3}\.\d)', seg)
            if len(cells) >= 60:
                mom = [float(x[1]) - 100 for x in cells]
                yoy = [float(x[2]) - 100 for x in cells]
                row[key] = {'mom': round(sum(mom) / len(mom), 2), 'yoy': round(sum(yoy) / len(yoy), 2), 'up': sum(1 for x in mom if x > 0), 'n': len(cells)}
        if row:
            out[d] = row
    return out


def sina(sym):
    t = requests.get(f'https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20x=/InnerFuturesNewService.getDailyKLine?symbol={sym}',
                     headers={**HDR, 'Referer': 'https://finance.sina.com.cn'}, timeout=30).text
    return [(d, float(c)) for d, c in re.findall(r'"d":"([\d-]+)","o":"[\d.]+","h":"[\d.]+","l":"[\d.]+","c":"([\d.]+)"', t)]


def main():
    import akshare as ak
    c = store.connect()
    pages = int(sys.argv[sys.argv.index('--pages') + 1]) if '--pages' in sys.argv else (30 if not c.execute("SELECT 1 FROM series WHERE key='re:sales_area' LIMIT 1").fetchone() else 2)
    n, bad = 0, []

    def put(key, rows, name, grp, unit='%', freq='월간', source='동방재부(국가통계국)', dec=1, diff=1):
        nonlocal n
        n += store.put(c, key, rows, name=name, grp=grp, unit=unit, source=source, freq=freq, use=grp, diff=diff, dec=dec)

    def job(name, fn):
        try:
            fn()
        except Exception as e:
            bad.append(name)
            print(f'activity: {name} 실패 — {type(e).__name__}: {str(e)[:120]}')

    # 성장
    job('산업생산', lambda: put('gr:ip', col(ak.macro_china_industrial_value_added(), '月份', '同比增长'), '산업생산 전년비', '성장'))
    job('소매판매', lambda: put('gr:retail', col(ak.macro_china_consumer_goods_retail(), '月份', '同比增长'), '소매판매 전년비', '성장'))
    job('고정투자', lambda: put('gr:fai', col(ak.macro_china_fixed_asset_investment(), '月份', '同比增长'), '고정자산투자 당월 전년비', '성장'))

    def pmi():
        df = ak.macro_china_pmi()
        put('gr:pmi_m', col(df, '月份', '制造业-指数'), '제조업 PMI (공식)', '성장', unit='', diff=1)
        put('gr:pmi_s', col(df, '月份', '非制造业-指数'), '비제조업 PMI (공식)', '성장', unit='', diff=1)
    job('PMI', pmi)
    job('전력', lambda: put('gr:power', col(ak.macro_china_society_electricity(), '统计时间', '全社会用电量同比'), '전체 전력 소비 전년비', '성장', source='Sina(중국전력기업연합회)'))

    def trade():
        df = ak.macro_china_customs_trade()
        put('ex:exports', col(df, '月份', '当月出口额-同比增长'), '수출 전년비 (달러)', '대외', source='동방재부(해관총서)')
        put('ex:imports', col(df, '月份', '当月进口额-同比增长'), '수입 전년비 (달러)', '대외', source='동방재부(해관총서)')
    job('수출입', trade)

    # 신용
    def credit():
        df = ak.macro_china_new_financial_credit()
        put('cr:loans', col(df, '月份', '当月'), '신규 위안화 대출 (당월)', '신용', unit='억 위안', dec=0, diff=0)
        df = ak.macro_china_money_supply_em()
        put('cr:m1', col(df, '月份', '货币(M1)-同比增长'), 'M1 전년비', '신용')
        put('cr:m2', col(df, '月份', '货币和准货币(M2)-同比增长'), 'M2 전년비', '신용')
        df = ak.macro_china_social_financing()
        put('cr:tsf', col(df, '月份', '社会融资规模增量'), '사회융자 증량 (당월, 약 7개월 늦음)', '신용', unit='억 위안', dec=0, diff=0)
    job('신용', credit)

    def rates():
        df = ak.interest_rate_lpr_em()
        put('rt:lpr1', [(str(a)[:10], num(b)) for a, b in zip(df['日期'], df['1年期LPR']) if num(b) is not None], 'LPR 1년', '신용', freq='매일', source='동방재부(인민은행)', dec=2)
        put('rt:lpr5', [(str(a)[:10], num(b)) for a, b in zip(df['日期'], df['5年期以上LPR']) if num(b) is not None], 'LPR 5년 이상', '신용', freq='매일', source='동방재부(인민은행)', dec=2)
        df = ak.bond_zh_us_yield_em()
        put('rt:cgb10', [(str(a)[:10], num(b)) for a, b in zip(df['日期'], df['中国国债收益率10年']) if num(b) is not None and str(a)[:4] >= '2010'], '중국 국채 10년', '신용', freq='매일', source='동방재부', dec=2)
        put('rt:cgb2', [(str(a)[:10], num(b)) for a, b in zip(df['日期'], df['中国国债收益率2年']) if num(b) is not None and str(a)[:4] >= '2010'], '중국 국채 2년', '신용', freq='매일', source='동방재부', dec=2)
    job('금리', rates)

    def gdp_level():     # 신용 임펄스 분모: 분기 명목 GDP (누계에서 단독 분기로)
        df = ak.macro_china_gdp()
        cum = {}
        for s, v in zip(df['季度'], df['国内生产总值-绝对值']):
            m = re.match(r'(\d{4})年第1-(\d)季度', str(s)) or re.match(r'(\d{4})年第(\d)季度', str(s))
            if m and num(v):
                cum[(int(m[1]), int(m[2]))] = num(v)
        rows = []
        for (y, q), v in sorted(cum.items()):
            single = v - cum.get((y, q - 1), 0) if q > 1 else v
            rows.append((f'{y}-{q * 3:02d}-01', round(single, 1)))
        put('cn:gdp_q_nom', rows, '명목 GDP (분기 단독)', '성장', unit='억 위안', freq='분기', dec=0, diff=0)
    job('GDP 수준', gdp_level)

    # 대외·원자재 고빈도
    def ext():
        df = ak.macro_china_freight_index()
        put('ex:bdi', [(str(a)[:10], num(b)) for a, b in zip(df['截止日期'], df['波罗的海综合运价指数BDI']) if num(b) is not None], '발틱 건화물 운임 (BDI)', '대외', unit='', freq='매일', source='Sina', dec=0, diff=0)
        put('ex:ec', sina('EC0'), '컨테이너 운임 선물 (상해 EC, 유럽선)', '대외', unit='pt', freq='매일', source='Sina 선물(상해국제에너지거래소)', dec=0, diff=0)
        put('ex:rb', sina('RB0'), '철근 선물 (상해 RB)', '대외', unit='위안/t', freq='매일', source='Sina 선물', dec=0, diff=0)
    job('운임·철근', ext)

    def rebar_inv():
        df = ak.futures_inventory_em(symbol='螺纹钢')
        dc = [x for x in df.columns if '日期' in x][0]
        vc = [x for x in df.columns if '库存' in x][0]
        put('ex:rb_inv', [(str(a)[:10], num(b)) for a, b in zip(df[dc], df[vc]) if num(b) is not None], '철근 거래소 재고', '대외', unit='t', freq='매일', source='동방재부(상해선물거래소)', dec=0, diff=0)
    job('철근 재고', rebar_inv)

    # 부동산 (통계국 발표문)
    def prop():
        got = property_releases(pages)
        for k, nm in (('inv', '부동산 개발투자 (누계 전년비)'), ('start', '신규 착공 면적 (누계 전년비)'), ('sales_area', '신규 주택 판매 면적 (누계 전년비)'),
                      ('sales_val', '신규 주택 판매액 (누계 전년비)'), ('funds', '개발사 조달 자금 (누계 전년비)'), ('unsold', '미분양 면적 (월말, 전년비)')):
            put(f're:{k}', [(d, v[k]) for d, v in got.items() if v.get(k) is not None], nm, '부동산', source='국가통계국 발표문')
        cp = city_prices(pages)
        for kind, nm in (('new', '신규'), ('old', '기존')):
            put(f're:{kind}_mom', [(d, v[kind]['mom']) for d, v in cp.items() if kind in v], f'70개 도시 {nm} 주택가격 전월비 (평균)', '부동산', source='국가통계국 발표문', dec=2)
            put(f're:{kind}_yoy', [(d, v[kind]['yoy']) for d, v in cp.items() if kind in v], f'70개 도시 {nm} 주택가격 전년비 (평균)', '부동산', source='국가통계국 발표문', dec=2)
            put(f're:{kind}_up', [(d, v[kind]['up']) for d, v in cp.items() if kind in v], f'70개 도시 중 {nm} 주택가격이 전월보다 오른 곳', '부동산', unit='곳', source='국가통계국 발표문', dec=0)
        print(f'activity: 부동산 발표 {len(got)}개월, 70개 도시 {len(cp)}개월')
    job('부동산', prop)

    c.commit()
    store.log(c, 'activity', len(bad) < 3, f'{n}행' + (f', 실패: {", ".join(bad)}' if bad else ''))
    print(f'activity: {n}행 · 실패 {bad or "없음"}')
    return 0 if len(bad) < 3 else 1


if __name__ == '__main__':
    sys.exit(main())
