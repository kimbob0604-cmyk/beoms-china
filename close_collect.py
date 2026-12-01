"""중화권 마감 정리 — 수집 (맥에서 매일 17:40, launchd com.kimbob.beomschina.close).

  python3 close_collect.py [YYYY-MM-DD]     # → close/days/<날짜>.json (사실만, 글은 close_write.py)

출처 (2026-11-30 접속 시험):
- TradingView 스캐너(사용자가 쓰던 히트맵·52주 신고가 화면이 쓰는 것): 지수·종목 등락·시총·업종·히트맵 구성종목(HSI·HSTECH·CSI300)·신고가 후보·A주 상승/하락 종목 수
- Sina: 종가 기준 신고가 검증용 일봉(종목별), 지수 이력(연속 하락일·연초 대비), 거래대금(상하이+선전 종합, 홍콩), 중국어 종목명, 7x24 뉴스, 선물(탄산리튬 등)
- 동방재부: 남향자금(하루 1번), BDI.  TWSE: 대만 3대 기관.  상해항운교역소: SCFI·CCFI(주간, 매주 금 발표 — 과거 조회는 로그인이 필요해 매주 쌓는다)

신고가 판정 (hk-market-close-brief 스킬 규칙): 52주 창 = 그날 −364일 ~ 전 거래일.
  종가 신고가 = 종가 ≥ 창 안 최고 종가 → 목록.  장중 고가만 창 안 최고 고가를 넘고 종가는 못 넘음 → '장중 신고가 후 미달'.
  연속 = 그날까지 종가 신고가가 이어진 거래일 수, 재진입 = 어제는 아니었고 직전 20거래일 안에 있었음, 신규 = 그 밖.
  시총 5B(홍콩 HKD·A주 CNY) 미만, ST, 베이징거래소, 상장 60거래일 미만 제외. 상장 1년 미만은 '상장 후 최고'로 표시.
"""
import json
import re
import sys
import unicodedata
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

import close_ko as KO
import config

KST = timezone(timedelta(hours=9))
CN = timezone(timedelta(hours=8))
DIR = config.ROOT / 'close'
DAYS = DIR / 'days'
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
TVH = {**UA, 'Content-Type': 'application/json', 'Origin': 'https://www.tradingview.com', 'Referer': 'https://www.tradingview.com/'}
SINA = {**UA, 'Referer': 'https://finance.sina.com.cn'}
MIN_CAP = 5e9

IDX = [  # key, 표시 이름, TradingView 티커, Sina 이력 (함수, 기호)
    ('cyb', '창업판', 'SZSE:399006', ('a', 'sz399006')), ('sz', '선전', 'SZSE:399001', ('a', 'sz399001')), ('sh', '상하이', 'SSE:000001', ('a', 'sh000001')),
    ('csi300', 'CSI300', 'SSE:000300', ('a', 'sh000300')), ('sh50', '상하이50', 'SSE:000016', ('a', 'sh000016')), ('star50', '과창50', None, ('a', 'sh000688')),
    ('hsi', 'HSI', 'HSI:HSI', ('hk', 'HSI')), ('hscei', 'HSCEI', 'HSI:HSCEI', ('hk', 'HSCEI')), ('hstech', 'HSTECH', 'HSI:HSTECH', ('hk', 'HSTECH')),
    ('taiex', 'TAIEX', 'TWSE:IX0001', None),
]
REF = [('kospi', 'KOSPI', 'KRX:KOSPI'), ('tsmc', 'TSMC', 'TWSE:2330'), ('usdcnh', '달러/위안(역외)', 'FX_IDC:USDCNH'), ('gold', '금', 'TVC:GOLD'), ('brent', '브렌트유', 'NYMEX:BZ1!')]
CM = [('lc', '탄산리튬', 'LC0', '위안/톤'), ('ps', '폴리실리콘', 'PS0', '위안/톤'), ('si', '공업용 실리콘', 'SI0', '위안/톤'), ('cu', '구리(상하이)', 'CU0', '위안/톤'), ('i', '철광석(다롄)', 'I0', '위안/톤')]
NEWS_KW = ['港股', '恒生', '恒指', 'A股', '沪指', '深成指', '创业板', '科创', '证监会', '央行', '人民银行', '国务院', '发改委', '商务部', '工信部', '财政部', '关税',
           '台股', '台湾', '锂', '涨停', '跌停', '板块', '指数', '美联储', '芯片', '半导体', '机器人', 'AI', '光模块', '黄金', '南向', '北向', '港交所', '纳入', '回购', '业绩', '净利润']


def log(*a):
    print(datetime.now(KST).strftime('%H:%M:%S'), *a, flush=True)


# ── TradingView ───────────────────────────────────────────────────────────
def tv(market, body, tries=3):
    for i in range(tries):
        try:
            r = requests.post(f'https://scanner.tradingview.com/{market}/scan', headers=TVH, data=json.dumps(body), timeout=40)
            if r.ok:
                return r.json().get('data') or []
        except Exception as e:
            log('tv', market, type(e).__name__)
        time.sleep(3 * (i + 1))
    return []


def tv_rows(market, cols, **kw):
    body = {'columns': cols, 'range': [0, kw.pop('n', 8000)], **kw}
    return [dict(zip(['s', *cols], [d['s'], *d['d']])) for d in tv(market, body)]


STOCK_COLS = ['name', 'description', 'close', 'change', 'high', 'volume', 'market_cap_basic', 'sector', 'industry', 'Value.Traded',
              'relative_volume_10d_calc', 'Perf.W', 'price_52_week_high']


def code_of(sym):
    ex, c = sym.split(':', 1)
    return c.zfill(5) if ex == 'HKEX' else c


def sina_sym(sym):
    ex, c = sym.split(':', 1)
    return {'HKEX': 'hk' + c.zfill(5), 'SSE': 'sh' + c, 'SZSE': 'sz' + c}.get(ex)


# ── Sina ──────────────────────────────────────────────────────────────────
def sina_quotes(syms):
    out = {}
    syms = list(dict.fromkeys(s for s in syms if s))
    for i in range(0, len(syms), 250):
        part = syms[i:i + 250]
        q = ','.join(('rt_' + s) if s.startswith('hk') else s for s in part)
        try:
            t = requests.get(f'https://hq.sinajs.cn/list={q}', headers=SINA, timeout=30).content.decode('gbk', 'ignore')
        except Exception as e:
            log('sina quotes', type(e).__name__)
            continue
        for m in re.finditer(r'hq_str_(?:rt_)?(\w+)="([^"]*)"', t):
            out[m.group(1)] = m.group(2).split(',')
        time.sleep(0.5)
    return out


def cn_names(syms):
    q = sina_quotes(syms)
    out = {}
    for s, f in q.items():
        nm = unicodedata.normalize('NFKC', f[1] if s.startswith('hk') and len(f) > 1 else f[0] if f else '').replace(' ', '')
        nm = re.sub(r'-(SW|W|SB|B|S|R)$', '', nm)          # 홍콩 이름 끝의 -W(차등의결권)·-B(바이오) 표시
        if nm:
            out[s[2:]] = nm
    return out


def hist(sym, today):
    """[(날짜, 고가, 종가, 거래량)] 오름차순. 홍콩은 전체, A주는 최근 420일."""
    import akshare as ak
    if sym.startswith('hk'):
        d = ak.stock_hk_hist_sina(symbol=sym[2:], adjust='')
    else:
        kw = dict(start_date=(today - timedelta(days=420)).strftime('%Y%m%d'), end_date=today.strftime('%Y%m%d'), adjust='')
        try:
            d = ak.stock_zh_a_hist_sina(symbol=sym, **kw)
        except Exception:                 # 미국 서버에서 Sina 일봉이 가끔 시간 초과(2026-12-01) → Tencent 일봉
            d = ak.stock_zh_a_hist_tx(symbol=sym, **kw)
    d['date'] = d['date'].astype(str).str[:10]
    return [(a, float(h), float(c), float(v or 0)) for a, h, c, v in zip(d['date'], d['high'], d['close'], d['volume'])]


# ── 신고가 판정 ───────────────────────────────────────────────────────────
def judge(rows, today_s, tvrow):
    """rows: 일봉(오늘 봉은 TradingView 값으로 덮어씀). 반환 dict 또는 None(자료 부족)."""
    rows = [r for r in rows if r[0] < today_s]
    if tvrow.get('close') is None:
        return None
    rows.append((today_s, float(tvrow.get('high') or tvrow['close']), float(tvrow['close']), float(tvrow.get('volume') or 0)))
    if len(rows) < 62:
        return None
    D = [date.fromisoformat(r[0]) for r in rows]
    first = D[0]

    def win(i):
        lo = D[i] - timedelta(days=364)
        j = i - 1
        out = []
        while j >= 0 and D[j] >= lo:
            out.append(j)
            j -= 1
        return out

    def new_close(i):
        w = win(i)
        return bool(w) and rows[i][2] >= max(rows[j][2] for j in w)

    t = len(rows) - 1
    w = win(t)
    if not w:
        return None
    jmax = max(w, key=lambda j: (rows[j][2], j))
    max_close, max_high = rows[jmax][2], max(rows[j][1] for j in w)
    flags = [new_close(i) for i in range(max(1, t - 21), t + 1)]      # 마지막이 오늘
    today_new, prev_new = flags[-1], flags[-2]
    streak = 0
    for f in reversed(flags):
        if not f:
            break
        streak += 1
    re_entry = (not prev_new) and any(flags[:-2])
    ret5 = rows[t][2] / rows[t - 5][2] - 1 if t >= 5 and rows[t - 5][2] else None
    vols = [r[3] for r in rows[max(0, t - 20):t] if r[3]]
    rvol = rows[t][3] / (sum(vols) / len(vols)) if vols and rows[t][3] else None
    return {
        'new': today_new, 'touch': rows[t][1] >= max_high and not today_new, 'prev_new': prev_new, 'streak': streak,
        'kind': f'{streak}일 연속' if today_new and streak >= 2 else ('재진입' if today_new and re_entry else ('신규' if today_new else '')),
        'prev_max': round(max_close, 4), 'prev_max_date': rows[jmax][0], 'ret5': None if ret5 is None else round(ret5 * 100, 2),
        'rvol': None if rvol is None else round(rvol, 2), 'young': (D[t] - first).days < 364, 'listed': first.isoformat(),
    }


def highs(market, rows, today, names):
    """rows: TradingView 종목 행(시총 필터 후). 후보 = 종가가 52주 고가의 90% 이상 → 일봉으로 검증."""
    today_s = today.isoformat()
    cand = [r for r in rows if r.get('close') and r.get('price_52_week_high') and r['close'] >= 0.9 * r['price_52_week_high']]
    cand.sort(key=lambda r: -(r['close'] / r['price_52_week_high']))
    cand = cand[:90 if market == 'hk' else 220]
    out, fails = [], 0
    for k, r in enumerate(cand):
        sym = sina_sym(r['s'])
        try:
            j = judge(hist(sym, today), today_s, r)
        except Exception as e:
            fails += 1
            log('hist 실패', sym, type(e).__name__, str(e)[:60])
            time.sleep(2)
            continue
        time.sleep(0.25)
        if not j:
            continue
        c = code_of(r['s'])
        out.append({'code': c, 'name': names.get(c, r.get('description') or c), 'chg': rnd(r.get('change')), 'close': rnd(r['close'], 4),
                    'cap': rnd((r.get('market_cap_basic') or 0) / 1e9, 1), 'ind': KO.ind(r.get('industry')), 'ind_en': r.get('industry'),
                    'amt': rnd((r.get('Value.Traded') or 0) / 1e8, 1), **j})
    new = sorted([x for x in out if x['new']], key=lambda x: -(x['chg'] or 0))
    prev = [x for x in out if x['prev_new']]
    lost = sorted([x for x in prev if not x['new']], key=lambda x: x['chg'] or 0)
    return {'list': new, 'touch': [x for x in out if x['touch']], 'prev_n': len(prev), 'kept': len(prev) - len(lost), 'lost': lost,
            'retention': rnd(100 * (len(prev) - len(lost)) / len(prev), 0) if prev else None, 'checked': len(cand), 'fails': fails}


def rnd(v, d=2):
    return None if v is None else round(float(v), d)


# ── 업종·종목 묶음 ─────────────────────────────────────────────────────────
def sectors(rows, min_n):
    g = {}
    for r in rows:
        if r.get('change') is None or not r.get('market_cap_basic') or not r.get('industry'):
            continue
        g.setdefault(r['industry'], []).append(r)
    out = []
    for k, L in g.items():
        if len(L) < min_n:
            continue
        cap = sum(x['market_cap_basic'] for x in L)
        ch = sum(x['market_cap_basic'] * x['change'] for x in L) / cap
        up = sum(x['change'] > 0 for x in L)
        lead = sorted(L, key=lambda x: -abs(x['change']) * (x['market_cap_basic'] ** 0.5))[:4]
        out.append({'ind': KO.ind(k), 'chg': rnd(ch), 'n': len(L), 'up': up, 'cap': rnd(cap / 1e9, 0), 'lead': [[code_of(x['s']), rnd(x['change'])] for x in lead]})
    out.sort(key=lambda x: -x['chg'])
    return out


def movers(rows, cap_min, n=12):
    L = [r for r in rows if r.get('change') is not None and (r.get('market_cap_basic') or 0) >= cap_min]
    L.sort(key=lambda r: -r['change'])
    f = lambda r: [code_of(r['s']), rnd(r['change']), rnd(r['market_cap_basic'] / 1e9, 0), KO.ind(r.get('industry')), rnd((r.get('Value.Traded') or 0) / 1e8, 1)]
    return {'up': [f(r) for r in L[:n]], 'down': [f(r) for r in L[::-1][:n]]}


def ah_pairs(hk, a):
    base = lambda s: re.sub(r'\s+Class\s+[AH]$', '', s or '').strip().lower()
    A = {base(r['description']): r for r in a if (r.get('description') or '').endswith('Class A')}
    out = []
    for r in hk:
        if not (r.get('description') or '').endswith('Class H'):
            continue
        x = A.get(base(r['description']))
        if x and r.get('change') is not None and x.get('change') is not None:
            out.append({'h': code_of(r['s']), 'a': code_of(x['s']), 'hchg': rnd(r['change']), 'achg': rnd(x['change']), 'gap': rnd(r['change'] - x['change']),
                        'cap': rnd((x.get('market_cap_basic') or 0) / 1e9, 0)})
    out.sort(key=lambda x: -x['cap'])
    big = out[:25]
    wide = sorted(out, key=lambda x: -abs(x['gap']))[:12]
    return list({(x['h']): x for x in big + wide}.values())


# ── 지수 ─────────────────────────────────────────────────────────────────
def idx_hist():
    """{key: [(날짜, 종가)]} 최근 3년 — Sina, TAIEX 는 Yahoo"""
    import akshare as ak
    cut = (date.today() - timedelta(days=3 * 366)).isoformat()
    out = {}
    for key, _, _, src in IDX:
        try:
            if src is None:
                import yfinance as yf
                s = yf.download('^TWII', period='3y', progress=False, auto_adjust=True)['Close'].squeeze().dropna()
                out[key] = [(str(i.date()), float(v)) for i, v in s.items()]
            else:
                d = (ak.index_zh_daily_sina if src[0] == 'a' else ak.index_hk_daily_sina)(symbol=src[1])
                out[key] = [(str(a)[:10], float(b)) for a, b in zip(d['date'], d['close']) if str(a)[:10] >= cut]
        except Exception as e:
            log('지수 이력 실패', key, type(e).__name__, str(e)[:80])
        time.sleep(0.3)
    return out


def streak(series):
    """마지막 거래일까지 같은 방향으로 이어진 거래일 수 (+면 연속 상승, −면 연속 하락)"""
    n, sgn = 0, 0
    for i in range(len(series) - 1, 0, -1):
        d = series[i][1] - series[i - 1][1]
        s = (d > 0) - (d < 0)
        if s == 0 or (sgn and s != sgn):
            break
        sgn, n = s, n + 1
    return n * sgn


# ── 원자재·운임·수급·뉴스 ──────────────────────────────────────────────────
def commodities():
    import akshare as ak
    out = {}
    for key, nm, sym, unit in CM:
        try:
            d = ak.futures_zh_daily_sina(symbol=sym)
            out[key] = {'name': nm, 'unit': unit, 'sym': sym, 'd': [str(x)[:10] for x in d['date']], 'v': [float(x) for x in d['close']]}
        except Exception as e:
            log('선물 실패', sym, type(e).__name__)
        time.sleep(0.3)
    return out


def freight(store_csv):
    """SCFI·CCFI(이번 주·지난 주)는 쌓고, BDI 는 이력 전체. 반환 {key: {'name','d','v'}}"""
    rows = {}
    if store_csv.exists():
        for line in store_csv.read_text().splitlines()[1:]:
            d, k, v = line.split(',')
            rows[(d, k)] = float(v)
    for idx, keys in (('scfi', [('Comprehensive Index', 'scfi'), ('欧洲', 'scfi_eu'), ('美西', 'scfi_usw'), ('美东', 'scfi_use')]), ('ccfi', [('综合指数', 'ccfi')])):
        try:
            h = requests.get(f'https://www.sse.net.cn/index/singleIndex?indexType={idx}', headers=UA, timeout=30).text
            dates = re.findall(r'(?:上期|本期)<br>\s*(\d{4}-\d{2}-\d{2})', h)
            for pat, key in keys:
                m = re.search(re.escape(pat) + r'.*?</td>.*?center">([\d.]+)</td>\s*<td align="center">([\d.]+)</td>', h, re.S)
                if m and len(dates) >= 2:
                    rows[(dates[0], key)], rows[(dates[1], key)] = float(m.group(1)), float(m.group(2))
        except Exception as e:
            log('운임 실패', idx, type(e).__name__)
    store_csv.write_text('date,key,value\n' + '\n'.join(f'{d},{k},{v}' for (d, k), v in sorted(rows.items())))
    names = {'scfi': 'SCFI 종합', 'scfi_eu': 'SCFI 유럽', 'scfi_usw': 'SCFI 미서안', 'scfi_use': 'SCFI 미동안', 'ccfi': 'CCFI 종합'}
    out = {}
    for k, nm in names.items():
        L = sorted((d, v) for (d, kk), v in rows.items() if kk == k)
        if L:
            out[k] = {'name': nm, 'd': [a for a, _ in L], 'v': [b for _, b in L]}
    cache = store_csv.with_name('bdi.csv')         # 동방재부가 가끔 끊겨(2026-11-30) 지난 값을 남겨 둔다
    for attempt in range(2):
        try:
            import akshare as ak
            b = ak.macro_shipping_bdi()
            b = b[b['日期'].astype(str) >= (date.today() - timedelta(days=3 * 366)).isoformat()]
            out['bdi'] = {'name': 'BDI', 'd': [str(x)[:10] for x in b['日期']], 'v': [float(x) for x in b['最新值']]}
            cache.write_text('date,value\n' + '\n'.join(f'{d},{v}' for d, v in zip(out['bdi']['d'], out['bdi']['v'])))
            break
        except Exception as e:
            log('BDI 실패', attempt + 1, type(e).__name__)
            time.sleep(20)
    if 'bdi' not in out and cache.exists():
        L = [x.split(',') for x in cache.read_text().splitlines()[1:]]
        out['bdi'] = {'name': 'BDI', 'd': [a for a, _ in L], 'v': [float(b) for _, b in L]}
    return out


def summ(s, today_s):
    """시계열 요약: 마지막·1일·1주·1개월·연초·52주 고저"""
    d, v = s['d'], s['v']
    if not v:
        return None
    last, ld = v[-1], d[-1]

    def back(days):
        cut = (date.fromisoformat(ld) - timedelta(days=days)).isoformat()
        c = [x for a, x in zip(d, v) if a <= cut]
        return c[-1] if c else None
    ytd0 = [x for a, x in zip(d, v) if a < ld[:4] + '-01-01']
    pct = lambda o: None if not o else round((last / o - 1) * 100, 2)
    yr = [x for a, x in zip(d, v) if a >= (date.fromisoformat(ld) - timedelta(days=364)).isoformat()]
    return {'name': s['name'], 'unit': s.get('unit', ''), 'last': last, 'date': ld, 'prev': v[-2] if len(v) > 1 else None,
            'd1': pct(v[-2] if len(v) > 1 else None), 'w1': pct(back(7)), 'm1': pct(back(30)), 'ytd': pct(ytd0[-1] if ytd0 else None),
            'hi52': max(yr) if yr else None, 'lo52': min(yr) if yr else None}


def southbound():
    try:
        import akshare as ak
        d = ak.stock_hsgt_fund_flow_summary_em()
        s = d[d['资金方向'] == '南向']
        return {'net': rnd(s['成交净买额'].astype(float).sum(), 1), 'date': str(s['交易日'].iloc[0])[:10], 'unit': '억위안(동방재부)'}
    except Exception as e:
        log('남향 실패', type(e).__name__)
        return None


def taiwan(today):
    try:
        j = requests.get('https://www.twse.com.tw/rwd/zh/fund/BFI82U', params={'type': 'day', 'dayDate': today.strftime('%Y%m%d'), 'response': 'json'}, headers=UA, timeout=20).json()
        if j.get('stat') != 'OK':
            return None
        v = {r[0]: float(r[3].replace(',', '')) / 1e8 for r in j['data']}
        fx = sum(x for k, x in v.items() if k.startswith('外資'))
        dealer = sum(x for k, x in v.items() if k.startswith('自營商'))
        return {'foreign': rnd(fx, 1), 'trust': rnd(v.get('投信'), 1), 'dealer': rnd(dealer, 1), 'total': rnd(v.get('合計'), 1), 'unit': '억 대만달러'}
    except Exception as e:
        log('대만 실패', type(e).__name__)
        return None


def news(today):
    """Sina 7x24: 어제 16:30(베이징) 이후. 핵심어가 많은 것 우선 160건."""
    cut = datetime.combine(today - timedelta(days=1), datetime.min.time()).replace(hour=16, minute=30)
    items = []
    for page in range(1, 9):
        try:
            j = requests.get('https://zhibo.sina.com.cn/api/zhibo/feed', params={'zhibo_id': 152, 'page': page, 'page_size': 100, 'tag_id': 0, 'type': 0}, headers=UA, timeout=20).json()
            L = j['result']['data']['feed']['list']
        except Exception as e:
            log('뉴스 실패', page, type(e).__name__)
            break
        stop = False
        for x in L:
            t = datetime.strptime(x['create_time'], '%Y-%m-%d %H:%M:%S')
            if t < cut:
                stop = True
                break
            txt = re.sub(r'\s+', ' ', x.get('rich_text') or '').strip()
            if txt:
                items.append((t, txt))
        if stop or not L:
            break
        time.sleep(0.4)
    seen, out = set(), []
    for t, txt in items:
        k = txt[:28]
        if k in seen:
            continue
        seen.add(k)
        out.append({'t': t.strftime('%m-%d %H:%M'), 'x': txt[:220], 'score': sum(w in txt for w in NEWS_KW)})
    out.sort(key=lambda x: (-x['score'], x['t']))
    keep = out[:160]
    keep.sort(key=lambda x: x['t'])
    return {'n_all': len(out), 'items': [{'t': x['t'], 'x': x['x']} for x in keep]}


# ── 본체 ─────────────────────────────────────────────────────────────────
def traded(today):
    """그날 홍콩·A주가 열렸는지 — Sina 지수 시세의 날짜. 접속이 안 되면 휴장으로 보지 않고 평일은 열린 것으로 본다
    (2026-12-01 17:40 에 Sina 접속이 한 번 끊겨 휴장으로 잘못 끝난 일이 있었다)"""
    q = {}
    for i in range(4):
        q = sina_quotes(['hkHSI', 'sh000001'])
        if q.get('hkHSI') or q.get('sh000001'):
            break
        time.sleep(15 * (i + 1))
    if not q:
        wk = today.weekday() < 5
        log('거래일: Sina 응답 없음 → 평일이면 열린 것으로 본다')
        return {'hk': wk, 'a': wk, 'hk_day': '', 'a_day': '', 'hk_amt': None, 'guess': True}
    hk = q.get('hkHSI') or []
    a = q.get('sh000001') or []
    hk_day = (hk[17] if len(hk) > 17 else '').replace('/', '-')
    a_day = a[30] if len(a) > 30 else ''
    return {'hk': hk_day == today.isoformat(), 'a': a_day == today.isoformat(), 'hk_day': hk_day, 'a_day': a_day,
            'hk_amt': rnd(float(hk[11]) / 1e5, 0) if len(hk) > 11 and hk[11] else None}      # 천 HKD → 억 HKD


def main():
    today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 and re.match(r'\d{4}-\d{2}-\d{2}', sys.argv[1]) else datetime.now(KST).date()
    DAYS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    tr = traded(today)
    log('거래일', tr)
    if not (tr['hk'] or tr['a']) and '--force' not in sys.argv:
        log('홍콩·A주 모두 휴장 → 끝')
        return 3
    F = {'date': today.isoformat(), 'made': datetime.now(KST).strftime('%Y-%m-%d %H:%M'), 'traded': tr}

    # 지수
    tvi = {d['s']: d for d in tv_rows('global', ['close', 'change', 'high', 'low', 'Perf.YTD'], symbols={'tickers': [x[2] for x in IDX if x[2]] + [x[2] for x in REF]})}
    q = sina_quotes(['s_sh000688', 'sh000688'])
    H = idx_hist()
    rows = []
    for key, nm, tk, _ in IDX:
        x = tvi.get(tk) if tk else None
        if key == 'star50':
            f = q.get('sh000688') or []
            x = {'close': float(f[3]), 'change': (float(f[3]) / float(f[2]) - 1) * 100, 'high': float(f[4]), 'low': float(f[5])} if len(f) > 5 and f[2] else None
        s = H.get(key, [])
        if x and x.get('close') is not None:
            s = [p for p in s if p[0] < today.isoformat()] + [(today.isoformat(), float(x['close']))]
            H[key] = s
        y0 = [v for d, v in s if d < f'{today.year}-01-01']
        rows.append({'k': key, 'name': nm, 'close': rnd(x and x.get('close')), 'chg': rnd(x and x.get('change')), 'high': rnd(x and x.get('high')),
                     'low': rnd(x and x.get('low')), 'ytd': rnd((s[-1][1] / y0[-1] - 1) * 100) if s and y0 else rnd(x and x.get('Perf.YTD')),
                     'streak': streak(s) if s else None})
    F['idx'] = rows
    F['ref'] = [{'k': k, 'name': nm, 'close': rnd(tvi.get(tk, {}).get('close'), 4), 'chg': rnd(tvi.get(tk, {}).get('change'))} for k, nm, tk in REF]
    F['idx_hist'] = {k: {'d': [a for a, _ in v if a >= f'{today.year - 1}-12-01'], 'v': [round(b, 2) for a, b in v if a >= f'{today.year - 1}-12-01']} for k, v in H.items()}
    log('지수', len(rows))

    # 종목 전체 (TradingView)
    hk = [r for r in tv_rows('hongkong', STOCK_COLS, filter=[{'left': 'type', 'operation': 'equal', 'right': 'stock'}, {'left': 'market_cap_basic', 'operation': 'egreater', 'right': 2e9}])
          if not (len(r['name']) == 5 and r['name'].startswith('8'))]       # 8xxxx = 위안화 거래 창구(같은 종목) 제외
    a_all = [r for r in tv_rows('china', STOCK_COLS + ['exchange'], filter=[{'left': 'type', 'operation': 'equal', 'right': 'stock'}]) if r['s'].split(':')[0] in ('SSE', 'SZSE')]
    a = [r for r in a_all if (r.get('market_cap_basic') or 0) >= 3e9 and re.match(r'^(00|30|60|68)', r['name'])]     # B주·기타 제외
    ch = [r['change'] for r in a_all if r.get('change') is not None]
    qa = sina_quotes(['s_sh000001', 's_sz399106'])
    amt = sum(float(qa[k][5]) for k in ('s_sh000001', 's_sz399106') if k in qa and len(qa[k]) > 5) / 1e4 if qa else None   # 만 위안 → 억 위안
    F['breadth'] = {'up': sum(c > 0 for c in ch), 'down': sum(c < 0 for c in ch), 'flat': sum(c == 0 for c in ch), 'lu': sum(c >= 9.9 for c in ch),
                    'ld': sum(c <= -9.9 for c in ch), 'amt': rnd(amt, 0), 'hk_amt': tr.get('hk_amt')}
    log('종목', len(hk), len(a_all))

    # 히트맵 구성종목
    heat, need = {}, set()
    for k, ss in (('hsi', 'SYML:HSI;HSI'), ('hstech', 'SYML:HSI;HSTECH'), ('csi300', 'SYML:SSE;000300')):
        L = [r for r in tv_rows('global', ['change', 'market_cap_basic', 'sector', 'industry', 'close'], symbols={'symbolset': [ss]}) if r.get('market_cap_basic')]
        need |= {r['s'] for r in L}
        heat[k] = [[code_of(r['s']), rnd(r.get('change')), rnd(r['market_cap_basic'] / 1e9, 1), KO.sec(r.get('sector')), KO.ind(r.get('industry'))] for r in L]

    # 중국어 이름 (나중에 한글로)
    need |= {r['s'] for r in hk} | {r['s'] for r in a if (r.get('market_cap_basic') or 0) >= MIN_CAP}
    names_cn = cn_names([sina_sym(s) for s in need])

    # 신고가 (TradingView 후보 → Sina 일봉으로 종가 검증)
    hk5 = [r for r in hk if (r.get('market_cap_basic') or 0) >= MIN_CAP]
    a5 = [r for r in a if (r.get('market_cap_basic') or 0) >= MIN_CAP and 'ST' not in (names_cn.get(r['name']) or '')]
    extra = cn_names([sina_sym(r['s']) for r in a5 if r['close'] and r.get('price_52_week_high') and r['close'] >= 0.9 * r['price_52_week_high'] and r['name'] not in names_cn])
    names_cn.update(extra)
    a5 = [r for r in a5 if 'ST' not in (names_cn.get(r['name']) or '')]
    F['highs'] = {'hk': highs('hk', hk5, today, names_cn) if tr['hk'] else None, 'a': highs('a', a5, today, names_cn) if tr['a'] else None}
    log('신고가', {k: (len(v['list']) if v else None) for k, v in F['highs'].items()})

    F['sectors'] = {'hk': sectors(hk, 3), 'a': sectors(a, 5)}
    F['movers'] = {'hk': movers(hk, 3e10), 'hk_small': movers(hk, MIN_CAP, 10), 'a': movers(a, 5e10), 'a_small': movers(a, MIN_CAP, 10)}
    F['hstech'] = sorted([x for x in heat['hstech']], key=lambda x: -(x[1] or 0))
    F['ah'] = ah_pairs(hk, a)
    F['heat'] = heat
    F['south'] = southbound()
    F['tw'] = taiwan(today)
    try:                                      # 수급·매크로 이력(차트북용, close_flows.py)
        import close_flows
        F['flows'] = close_flows.run(today, F['breadth'].get('amt') if tr['a'] else None)
    except Exception as e:
        log('수급 이력 실패', type(e).__name__, str(e)[:80])
    try:                                      # 한국 연계 ETF(7709·7747·513310 등, close_kretf.py)
        import close_kretf
        F['kretf'] = close_kretf.run(today.isoformat())
    except Exception as e:
        log('한국 연계 ETF 실패', type(e).__name__, str(e)[:80])

    cm = commodities()
    fr = freight(DIR / 'freight.csv')
    F['cm'] = {k: summ(v, today.isoformat()) for k, v in cm.items()}
    F['fr'] = {k: summ(v, today.isoformat()) for k, v in fr.items()}
    F['series'] = {'cm': {k: {'d': v['d'][-800:], 'v': v['v'][-800:], 'name': v['name'], 'unit': v['unit']} for k, v in cm.items()},
                   'fr': {k: {'d': v['d'], 'v': v['v'], 'name': v['name']} for k, v in fr.items()}}
    F['news'] = news(today)

    # 쓰인 종목 이름: 한글 캐시 → 없으면 중국어
    ko = KO.names()
    used = set()
    for side in ('hk', 'a'):
        h = F['highs'][side]
        if h:
            used |= {x['code'] for x in h['list'] + h['touch'] + h['lost']}
    for L in F['heat'].values():
        used |= {x[0] for x in L}
    for m in F['movers'].values():
        used |= {x[0] for x in m['up'] + m['down']}
    for s in F['sectors'].values():
        for x in s[:10] + s[-10:]:
            used |= {c for c, _ in x['lead']}
    used |= {x['h'] for x in F['ah']} | {x['a'] for x in F['ah']}
    cnmap = names_cn
    F['names'] = {c: {'ko': ko.get(c), 'cn': cnmap.get(c)} for c in sorted(used)}
    for side in ('hk', 'a'):
        h = F['highs'][side]
        if h:
            for x in h['list'] + h['touch'] + h['lost']:
                x['cn'] = cnmap.get(x['code']) or x['name']
                x['name'] = ko.get(x['code']) or x['cn']
    F['secs'] = round(time.time() - t0)
    p = DAYS / f'{today.isoformat()}.json'
    p.write_text(json.dumps(F, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    log(f'저장 {p.name} {p.stat().st_size / 1e3:.0f}KB, {F["secs"]}초')
    return 0


if __name__ == '__main__':
    sys.exit(main())
