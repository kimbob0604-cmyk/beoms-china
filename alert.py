"""텔레그램: 하루 한 번 정기 보고(08시 이후 첫 실행) + 신호가 바뀌면 바로 알림.   python3 alert.py [--dry] [--preview]

봇·방: CHINA_TG_TOKEN · CHINA_TG_CHAT (없으면 아무것도 보내지 않는다). 보낸 기록은 DB blob 'alerted'.
정기 보고 = 국면 다섯 줄 + 신호판에서 바뀐 것 + 축별 숫자 + 차트 4장(snap.py, 장마다 전월·MoM·QoQ·YoY 변화와 한 줄 해석).
"""
import html
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

import config
import store

KST = timezone(timedelta(hours=9))
SITE = 'https://kimbob0604-cmyk.github.io/beoms-china/'
REPORT_FROM = 8          # 08시 이후 그날 첫 실행에 정기 보고
esc = html.escape


def tg(method, **kw):
    return requests.post(f"https://api.telegram.org/bot{config.key('CHINA_TG_TOKEN')}/{method}", timeout=60, **kw)


def send(text, shots=()):
    chat = config.key('CHINA_TG_CHAT')
    r = tg('sendMessage', json={'chat_id': chat, 'text': text, 'parse_mode': 'HTML', 'disable_web_page_preview': True})
    if r.status_code != 200:
        print('alert: 보내기 실패', r.status_code, r.text[:150])
        return False
    for i, (f, cap) in enumerate(shots, 1):
        first, _, rest = cap.partition('\n')
        c = f'<b>{i}. {esc(first)}</b>' + (f'\n{esc(rest)}' if rest else '')
        rp = tg('sendPhoto', data={'chat_id': chat, 'caption': c[:1020], 'parse_mode': 'HTML'}, files={'photo': (Path(f).name, Path(f).read_bytes(), 'image/png')})
        if rp.status_code != 200:
            print(f'alert: 사진 {i} 실패 {rp.status_code}')
    return True


def load(name):
    return json.loads((config.DATA / name).read_text(encoding='utf-8'))


def head(now, tag=''):
    return f"<b>Beom's China</b>{tag} · {now:%m/%d}({'월화수목금토일'[now.weekday()]}) {now:%H:%M}"


def regime_line(T):
    return '  '.join(f"{'▲' if a['up'] else '▼'} <b>{esc(a['k'])}</b> {esc(a['text'])}" for a in T.get('regime', []))


def pair_lines():
    """페어·상관에서 통계적으로 유의한 것만(pairs.py 기준) — 앞서는 쪽의 지금 값으로 본 함의"""
    try:
        P = load('pairs.json')
    except Exception:
        return []
    by = {r['ind'] + '|' + r['asset']: r for r in P['rows']}
    picks = sorted((by[k] for k in P.get('picks', []) if k in by), key=lambda r: -abs(r['best_r']))
    L = []
    for r in picks[:7]:
        m = r.get('implied') or {}
        if m.get('value') is not None:
            y, mo = m['when'].split('-')
            tail_ = f"{y}년 {int(mo)}월쯤 {m['what']} 약 {m['value']:+.1f}% (지금 {m['now']:+.1f}%, {m['dir']})"
        else:
            tail_ = f"{m.get('what', '')} {m.get('dir', '')} 쪽 (지금 값이 과거 범위 밖 — 방향만)"
        L.append(f"• {esc(r['text'])}\n   → {esc(tail_)}")
    return (['', f"<b>페어 신호</b> <i>(2012~18·2019~ 두 구간 모두에서 반복된 강한 선행 관계만)</i>"] + L) if L else []


def report_text(T, now, tag='', shots=0):
    L = [head(now, tag), '', regime_line(T), '']
    if T.get('changes'):
        L += ['<b>바뀐 신호</b>', *[f"• {esc(c['k'])}: {esc(c['from'])} → <b>{esc(c['to'])}</b> ({esc(c['detail'])})" for c in T['changes']], '']
    L += ['<b>축별 숫자</b>', *[f"• <b>{esc(l['k'])}</b> {esc(l['text'])}" for l in T['lines'] if l.get('tone') != 'muted']]
    st = {x['k']: x for x in T.get('states', [])}
    if '바닥 확인 조건' in st:
        L += ['', f"<i>돼지 바닥 확인 {esc(st['바닥 확인 조건']['v'])} · 선물 곡선 {esc(st.get('선물 곡선', {}).get('v', '–'))}</i>"]
    L += pair_lines()
    if shots:
        L += ['', f'<i>아래 차트 {shots}장 — 최근 2년, 장마다 직전·MoM·QoQ·YoY 변화</i>']
    L += ['', f'<a href="{SITE}">사이트에서 보기</a>']
    t = '\n'.join(L)
    return t if len(t) <= 4000 else t[:3990] + '…'


def change_text(T, now, tag=''):
    return '\n'.join([head(now, tag), '', '<b>신호가 바뀌었다</b>',
                      *[f"• {esc(c['k'])}: {esc(c['from'])} → <b>{esc(c['to'])}</b> ({esc(c['detail'])})" for c in T['changes']],
                      '', regime_line(T), '', f'<a href="{SITE}">사이트에서 보기</a>'])


def main():
    dry, preview = '--dry' in sys.argv, '--preview' in sys.argv
    if not (config.key('CHINA_TG_TOKEN') and config.key('CHINA_TG_CHAT')) and not dry:
        print('alert: CHINA_TG_TOKEN·CHINA_TG_CHAT 이 없어 보내지 않음')
        return 0
    c = store.connect()
    c.execute('CREATE TABLE IF NOT EXISTS alerted (key TEXT PRIMARY KEY, at TEXT)')
    T = load('today.json')
    now = datetime.now(KST)
    key = f'report:{now:%Y-%m-%d}'
    due = preview or (now.hour >= REPORT_FROM and not c.execute('SELECT 1 FROM alerted WHERE key=?', (key,)).fetchone())
    tag = ' [미리보기]' if preview else ''
    sent = 0
    if due:
        shots = []
        try:
            import snap
            shots = snap.shoot()
        except Exception as e:
            print(f'alert: 캡처 실패 — {type(e).__name__}: {str(e)[:120]}')
        text = report_text(T, now, tag, len(shots))
        if dry:
            print(text)
            for f, cap in shots:
                print(' -', Path(f).name, '|', cap.replace('\n', ' / '))
        elif send(text, shots):
            sent += 1
            if not preview:
                c.execute('INSERT OR REPLACE INTO alerted VALUES (?,?)', (key, now.isoformat()))
    elif T.get('changes'):
        ck = 'change:' + '|'.join(f"{x['k']}={x['to']}" for x in T['changes'])
        if not c.execute('SELECT 1 FROM alerted WHERE key=?', (ck,)).fetchone():
            text = change_text(T, now, tag)
            if dry:
                print(text)
            elif send(text):
                sent += 1
                c.execute('INSERT OR REPLACE INTO alerted VALUES (?,?)', (ck, now.isoformat()))
    c.commit()
    print(f'alert: {"보고" if due else "변화" if T.get("changes") else "없음"} · {sent}건 보냄')
    return 0


if __name__ == '__main__':
    sys.exit(main())
