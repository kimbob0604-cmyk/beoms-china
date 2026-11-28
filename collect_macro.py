"""중국 물가·성장 재료 → china.db.  python3 collect_macro.py [--pages 30]

  동방재부(akshare): CPI 전년비·전월비, PPI 전년비, GDP 누계 명목·실질(→ 디플레이터)
  국가통계국 CPI 발표문(중문, www.stats.gov.cn/sj/zxfb/): 식품·돼지고기 전년비, 축산육 CPI 기여(%p)
    발표 목록을 앞에서부터 --pages 쪽까지 훑는다(처음엔 30쪽 ≈ 3년, 매일은 2쪽).
"""
import re
import sys

import requests

import store

NBS = 'https://www.stats.gov.cn/sj/zxfb/'
HDR = {'User-Agent': 'Mozilla/5.0'}
M = dict(grp='물가', source='동방재부(국가통계국)', freq='월간', use='물가', diff=1, dec=1)


def ym(s):
    m = re.match(r'(\d{4})年(\d{1,2})月', str(s))
    return f'{m[1]}-{int(m[2]):02d}-01' if m else None


def num(x):
    try:
        x = float(x)
        return x if x == x else None
    except (TypeError, ValueError):
        return None


def nbs_cpi(pages):
    """발표문에서 {월: {food, pork, meat_c}}"""
    out = {}
    seen = set()
    for p in range(pages):
        url = NBS if p == 0 else f'{NBS}index_{p}.html'
        try:
            r = requests.get(url, headers=HDR, timeout=30)
        except Exception:
            break
        r.encoding = 'utf-8'
        for href, title in re.findall(r'href="([^"]+\.html)"[^>]*>\s*([^<]*居民消费价格[^<]*)<', r.text):
            m = re.search(r'(\d{4})年(\d{1,2})月', title)
            if not m or href in seen:
                continue
            seen.add(href)
            d = f'{m[1]}-{int(m[2]):02d}-01'
            u = href if href.startswith('http') else NBS + href.lstrip('./')
            try:
                t = requests.get(u, headers=HDR, timeout=30)
            except Exception:
                continue
            t.encoding = 'utf-8'
            txt = re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', t.text))
            yoy = txt.split('环比')[0] if '二、各类商品及服务价格环比' not in txt else txt.split('二、各类商品及服务价格环比')[0]
            row = {}
            mm = re.search(r'其中猪肉价格(上涨|下降|持平)(\d+(?:\.\d+)?)?%?', yoy)
            if mm:
                row['pork'] = 0.0 if mm[1] == '持平' else float(mm[2]) * (1 if mm[1] == '上涨' else -1)
            mm = re.search(r'食品价格(上涨|下降|持平)(\d+(?:\.\d+)?)?%', yoy)
            if mm:
                row['food'] = 0.0 if mm[1] == '持平' else float(mm[2]) * (1 if mm[1] == '上涨' else -1)
            mm = re.search(r'畜肉类价格(上涨|下降)(\d+(?:\.\d+)?)%，影响CPI(上涨|下降)约(\d+(?:\.\d+)?)个百分点', yoy)
            if mm:
                row['meat'] = float(mm[2]) * (1 if mm[1] == '上涨' else -1)
                row['meat_c'] = float(mm[4]) * (1 if mm[3] == '上涨' else -1)
            if row:
                out[d] = row
    return out


def pmi_prices(pages):
    """통계국 PMI 발표문 표 2(계절조정): 월마다 8개 값 — 신규수출주문·수입·구매량·원재료 구입가·출하가·완제품 재고·수주잔고·경영 기대.
    발표문 하나에 13개월이 들어 있어 몇 개만 읽어도 이력이 쌓인다."""
    out = {}
    seen = set()
    for p in range(pages):
        try:
            r = requests.get(NBS if p == 0 else f'{NBS}index_{p}.html', headers=HDR, timeout=30)
        except Exception:
            break
        r.encoding = 'utf-8'
        for href, title in re.findall(r'href="([^"]+\.html)"[^>]*>\s*([^<]*采购经理指数运行情况[^<]*)<', r.text):
            if href in seen:
                continue
            seen.add(href)
            u = href if href.startswith('http') else NBS + href.lstrip('./')
            try:
                t = requests.get(u, headers=HDR, timeout=30)
            except Exception:
                continue
            t.encoding = 'utf-8'
            txt = re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', t.text))
            i = txt.find('表2中国制造业PMI其他相关指标')
            if i < 0:
                continue
            seg = txt[i:i + 1500]
            for y, m, vals in re.findall(r'(\d{4})年(\d{1,2})月((?:\d{2}\.\d){8})', seg):
                v = [float(vals[k:k + 4]) for k in range(0, 32, 4)]
                out[f'{y}-{int(m):02d}-01'] = {'input': v[3], 'output': v[4]}
    return out


def main():
    import akshare as ak
    pages = int(sys.argv[sys.argv.index('--pages') + 1]) if '--pages' in sys.argv else None
    c = store.connect()
    if pages is None:
        pages = 30 if not c.execute("SELECT 1 FROM series WHERE key='cn:cpi_pork' LIMIT 1").fetchone() else 2
    n, bad = 0, []
    try:
        df = ak.macro_china_cpi()
        n += store.put(c, 'cn:cpi', [(ym(a), num(b)) for a, b in zip(df['月份'], df['全国-同比增长']) if ym(a)], name='CPI 전년비', unit='%', **M)
        n += store.put(c, 'cn:cpi_mom', [(ym(a), num(b)) for a, b in zip(df['月份'], df['全国-环比增长']) if ym(a)], name='CPI 전월비', unit='%', **M)
    except Exception as e:
        bad.append('CPI')
        print('macro: CPI 실패', type(e).__name__, str(e)[:100])
    try:
        df = ak.macro_china_ppi()
        n += store.put(c, 'cn:ppi', [(ym(a), num(b)) for a, b in zip(df['月份'], df['当月同比增长']) if ym(a)], name='PPI 전년비', unit='%', **M)
    except Exception as e:
        bad.append('PPI')
        print('macro: PPI 실패', type(e).__name__, str(e)[:100])
    try:      # GDP 누계 → 분기 단독 명목값, 명목 성장률 − 실질 성장률 = 디플레이터
        df = ak.macro_china_gdp()
        q = {}
        for s, v, real in zip(df['季度'], df['国内生产总值-绝对值'], df['国内生产总值-同比增长']):
            m = re.match(r'(\d{4})年第1-(\d)季度', str(s)) or re.match(r'(\d{4})年第(\d)季度', str(s))
            if m:
                q[(int(m[1]), int(m[2]))] = (num(v), num(real))
        nom, real, defl = [], [], []
        for (y, k), (v, rl) in sorted(q.items()):
            prev = q.get((y - 1, k))
            d = f'{y}-{k * 3:02d}-01'
            if prev and prev[0] and v:
                g = (v / prev[0] - 1) * 100
                nom.append((d, round(g, 2)))
                if rl is not None:
                    real.append((d, rl))
                    defl.append((d, round(g - rl, 2)))
        n += store.put(c, 'cn:gdp_nom', nom, name='명목 GDP 성장률 (누계, 전년비)', unit='%', **{**M, 'freq': '분기', 'grp': '성장'})
        n += store.put(c, 'cn:gdp_real', real, name='실질 GDP 성장률 (누계, 전년비)', unit='%', **{**M, 'freq': '분기', 'grp': '성장'})
        n += store.put(c, 'cn:deflator', defl, name='GDP 디플레이터 (명목 − 실질, 누계)', unit='%p', **{**M, 'freq': '분기', 'source': '동방재부 GDP 로 계산'})
    except Exception as e:
        bad.append('GDP')
        print('macro: GDP 실패', type(e).__name__, str(e)[:100])
    try:
        got = nbs_cpi(pages)
        for k, nm, u in (('pork', '돼지고기 CPI 전년비', '%'), ('food', '식품 CPI 전년비', '%'), ('meat', '축산육 CPI 전년비', '%'), ('meat_c', '축산육이 CPI 에 준 기여', '%p')):
            n += store.put(c, f'cn:cpi_{k}', [(d, v[k]) for d, v in got.items() if k in v], name=nm, unit=u, **{**M, 'source': '국가통계국 CPI 발표문'})
        print(f'macro: 통계국 발표문 {len(got)}개월 ({min(got) if got else "-"} ~ {max(got) if got else "-"})')
    except Exception as e:
        bad.append('통계국')
        print('macro: 통계국 실패', type(e).__name__, str(e)[:100])
    # 물가 나우캐스트 재료: 동방재부 일간 지수(농산물 도매·채소바구니·대종상품·에너지) + PMI 가격 지수
    for fn, key, nm in (('macro_china_agricultural_product', 'nc:agri', '농산물 도매가격 총지수 (농업농촌부 200 지수)'), ('macro_china_vegetable_basket', 'nc:basket', '채소바구니 도매가격 지수'),
                        ('macro_china_commodity_price_index', 'nc:commodity', '대종상품 가격 지수'), ('macro_china_energy_index', 'nc:energy', '에너지 가격 지수')):
        try:
            df = getattr(ak, fn)()
            n += store.put(c, key, [(str(a)[:10], num(b)) for a, b in zip(df['日期'], df['最新值']) if num(b) is not None], name=nm, unit='', **{**M, 'freq': '매일', 'source': '동방재부', 'diff': 0})
        except Exception as e:
            bad.append(key)
            print('macro:', key, type(e).__name__, str(e)[:80])
    try:
        got = pmi_prices(6 if c.execute("SELECT 1 FROM series WHERE key='nc:pmi_input' LIMIT 1").fetchone() else 40)
        n += store.put(c, 'nc:pmi_input', [(d, v['input']) for d, v in got.items()], name='제조업 PMI 원재료 구입가 지수', unit='', **{**M, 'source': '국가통계국 PMI 발표문'})
        n += store.put(c, 'nc:pmi_output', [(d, v['output']) for d, v in got.items()], name='제조업 PMI 출하가 지수', unit='', **{**M, 'source': '국가통계국 PMI 발표문'})
        print(f'macro: PMI 가격 지수 {len(got)}개월')
    except Exception as e:
        bad.append('PMI 가격')
        print('macro: PMI 가격 실패', type(e).__name__, str(e)[:80])
    c.commit()
    store.log(c, 'macro', not bad, f'{n}행' + (f', 실패: {", ".join(bad)}' if bad else ''))
    print(f'macro: {n}행 · 실패 {bad or "없음"}')
    return 0 if len(bad) < 3 else 1


if __name__ == '__main__':
    sys.exit(main())
