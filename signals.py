"""국면 신호와 '바뀐 것'. build.py 가 화면 JSON 을 만든 뒤 부른다.

신호마다 상태(문자열)를 정하고 DB blob 'signals' 의 직전 상태와 비교해, 바뀐 것만 changes 로 낸다(알림·오늘 탭).
국면 = 다섯 축(성장·물가·신용·부동산·돼지)의 방향을 한 줄로.
"""
import json
from datetime import datetime


def states(hog, price, g, cr, pr, ex):
    st = {}
    s = hog['ratio']['stage']
    st['저량비 단계'] = (s['label'] if s else '–', f"저량비 {hog['ratio']['last']}")
    y = hog['sows']['yoy']
    st['모돈 방향'] = ('감소' if y is not None and y < 0 else '증가' if y is not None else '–', f"능번모돈 {hog['sows']['last']:,.0f}만 두 (전년 {y:+.1f}%)" if y is not None else '')
    curve = hog['fut']['curve']
    if len(curve) >= 2:
        slope = curve[-1]['c'] / curve[0]['c'] - 1
        st['선물 곡선'] = ('우상향 (반등 기대)' if slope > 0.05 else '우하향 (하락 기대)' if slope < -0.05 else '평평', f"{curve[0]['m']} {curve[0]['c'] / 1000:.1f} → {curve[-1]['m']} {curve[-1]['c'] / 1000:.1f}위안")
    b4 = sum(1 for x in hog['bottom4'] if x['on'])
    st['바닥 확인 조건'] = (f'{b4}/4', ', '.join(x['name'] for x in hog['bottom4'] if x['on']))
    a = g['act']['last3']
    st['활동지수'] = ('0 위 (평균보다 강함)' if a > 0 else '−1 아래 (뚜렷이 약함)' if a <= -1 else '0~−1 (약함)', f'3개월 평균 {a:+.2f}')
    imp = cr['imp']['last']
    st['신용 임펄스'] = ('플러스' if imp > 0 else '마이너스', f'{imp:+.2f}% of GDP')
    gp = cr['gap']['last']
    st['M1−M2'] = ('플러스' if gp > 0 else '마이너스', f'{gp:+.1f}%p')
    up = pr.get('new_up', {}).get('last')
    if up is not None:
        st['주택가격 오른 도시'] = ('절반 이상' if up >= 35 else '절반 미만', f'70곳 중 {up:.0f}곳')
    ex_pork = price['pork']['ex_last']
    if ex_pork is not None:
        st['돼지 뺀 CPI'] = ('1% 이상' if ex_pork >= 1 else '0~1%' if ex_pork >= 0 else '마이너스', f'{ex_pork:+.1f}%')
    dfl = price['defl']['last']
    st['GDP 디플레이터'] = ('플러스' if dfl > 0 else '마이너스', f'{dfl:+.2f}%p')
    return st


def regime(st, g, cr, price, pr, hog):
    """다섯 축 한 줄 — 화면·알림 머리에 쓴다"""
    def arrow(v, good=True):
        return '↑' if v else '↓'
    axes = [
        ('성장', g['act']['last3'] > 0, f"활동지수 {g['act']['last3']:+.2f}"),
        ('신용', cr['imp']['last'] > 0, f"임펄스 {cr['imp']['last']:+.2f}%"),
        ('물가', price['defl']['last'] > 0, f"디플레이터 {price['defl']['last']:+.2f}%p"),
        ('부동산', (pr.get('new_up', {}).get('last') or 0) >= 35, f"오른 도시 {pr.get('new_up', {}).get('last', 0):.0f}/70"),
        ('돼지', (hog['ratio']['last'] or 0) >= 6, f"저량비 {hog['ratio']['last']}"),
    ]
    return [{'k': k, 'up': up, 'text': t} for k, up, t in axes]


def run(c, hog, price, g, cr, pr, ex):
    c.execute('CREATE TABLE IF NOT EXISTS blob (key TEXT PRIMARY KEY, date TEXT, json TEXT)')
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    st = states(hog, price, g, cr, pr, ex)
    row = c.execute("SELECT json FROM blob WHERE key='signals'").fetchone()
    prev = json.loads(row[0]) if row else {}
    old = prev.get('st', {})
    changes = []
    for k, (v, detail) in st.items():
        if k in old and old[k][0] != v:
            changes.append({'k': k, 'from': old[k][0], 'to': v, 'detail': detail, 'at': now})
    log = (prev.get('log', []) + changes)[-60:]           # 최근 바뀐 것 60건
    c.execute('INSERT OR REPLACE INTO blob VALUES (?,?,?)', ('signals', now, json.dumps({'st': st, 'log': log}, ensure_ascii=False)))
    c.commit()
    return {'states': [{'k': k, 'v': v, 'detail': d} for k, (v, d) in st.items()], 'changes': changes, 'log': log[::-1][:20],
            'regime': regime(st, g, cr, price, pr, hog)}
