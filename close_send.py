"""중화권 마감 정리 — 텔레그램 발송 (@beomjun_china_bot, CHINA_TG_TOKEN · CHINA_TG_CHAT).

  python3 close_send.py [YYYY-MM-DD] [--again] [--test] [--no-photo]

본문(close/days/<날짜>.txt) → 4,000자 넘으면 빈 줄에서 나눠 여러 개.
그다음 차트 사진 묶음: 로컬 화면(public/close.html, 다크 모드)을 이 컴퓨터 안에서 잠깐 띄워 칸별로 찍는다 — HSI·HSTECH·CSI300 히트맵, 연초 대비, 탄산리튬, 운임.
보낸 날은 close/sent.json 에 적어 두 번 보내지 않는다(--again 이면 다시). --test 는 본문 앞에 [시험] 을 붙인다.
"""
import functools
import http.server
import json
import shutil
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

import config
import snap

KST = timezone(timedelta(hours=9))
DIR = config.ROOT / 'close'
SHOT = DIR / '_shots'
SENT = DIR / 'sent.json'
SHOTS = [('hm-hsi', 'HSI 히트맵'), ('hm-hstech', 'HSTECH 히트맵'), ('hm-csi300', 'CSI300 히트맵')]     # 나머지 차트는 close_charts.py(차트북)


def tg(method, **kw):
    for i in range(3):
        try:
            r = requests.post(f"https://api.telegram.org/bot{config.key('CHINA_TG_TOKEN')}/{method}", timeout=120, **kw)
            if r.status_code == 429:
                time.sleep(int(r.json().get('parameters', {}).get('retry_after', 5)) + 1)
                continue
            return r
        except Exception as e:
            print('send:', method, type(e).__name__)
            time.sleep(5)
    return None


def chunks(text, n=4000):
    out, cur = [], ''
    for part in text.split('\n\n'):
        add = (cur + '\n\n' + part) if cur else part
        if len(add) > n and cur:
            out.append(cur)
            cur = part
        else:
            cur = add
    if cur:
        out.append(cur)
    return [c[:4096] for c in out]


def shoot(day):
    snap._ensure_playwright()
    from playwright.sync_api import sync_playwright
    shutil.rmtree(SHOT, ignore_errors=True)
    SHOT.mkdir(parents=True)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(config.PUBLIC)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = []
    try:
        with sync_playwright() as p:
            b = snap._browser(p)
            pg = b.new_page(viewport={'width': 1100, 'height': 1200}, device_scale_factor=2, color_scheme='dark')
            pg.add_init_script("try { localStorage.setItem('theme', 'dark'); } catch (e) {}")
            pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/close.html?d={day}', wait_until='networkidle', timeout=60000)
            pg.add_style_tag(content='.top { display: none !important; } main { padding-top: 0 !important; }')   # 붙어 있는 머리가 캡처를 가리지 않게
            pg.wait_for_timeout(1500)
            for i, (sec, cap) in enumerate(SHOTS, 1):
                try:
                    el = pg.locator(f'#{sec}').first
                    el.scroll_into_view_if_needed(timeout=10000)
                    f = SHOT / f'{i:02d}-{sec}.png'
                    el.screenshot(path=str(f), timeout=20000)
                    out.append((f, cap))
                except Exception as e:
                    print(f'send: #{sec} 못 찍음 — {type(e).__name__}')
            b.close()
    finally:
        srv.shutdown()
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    day = args[0] if args else datetime.now(KST).date().isoformat()
    if not (config.key('CHINA_TG_TOKEN') and config.key('CHINA_TG_CHAT')):
        print('send: CHINA_TG_TOKEN·CHINA_TG_CHAT 이 없어 보내지 않는다')
        return 1
    sent = json.loads(SENT.read_text()) if SENT.exists() else {}
    if day in sent and '--again' not in sys.argv and '--test' not in sys.argv:
        print(f'send: {day} 는 {sent[day]} 에 이미 보냈다 (--again)')
        return 0
    txt = (DIR / 'days' / f'{day}.txt').read_text(encoding='utf-8')
    if '--test' in sys.argv:
        txt = '[시험] ' + txt
    chat = config.key('CHINA_TG_CHAT')
    ok = True
    for c in chunks(txt):
        r = tg('sendMessage', json={'chat_id': chat, 'text': c, 'disable_web_page_preview': True})
        if not r or r.status_code != 200:
            print('send: 본문 실패', r and r.status_code, r and r.text[:200])
            ok = False
            break
    if ok and '--no-photo' not in sys.argv:
        shots = shoot(day)                   # 히트맵 3장(화면 캡처)
        try:                                 # 차트북(범스 매크로 꼴, close_charts.py)
            import matplotlib
            matplotlib.use('Agg')
            import close_charts
            shots += close_charts.draw(day)
            if date.fromisoformat(day).weekday() == 4 or '--pairs' in sys.argv:     # 페어는 주간 자료라 금요일에만
                import close_pairs
                pc = close_pairs.chart(json.loads((DIR / 'pairs.json').read_text(encoding='utf-8')))
                if pc:
                    shots.append(pc)
        except Exception as e:
            print('send: 차트북 실패 —', type(e).__name__, str(e)[:120])
        for k in range(0, len(shots), 10):   # 텔레그램 사진 묶음은 10장까지
            part = shots[k:k + 10]
            files, media = {}, []
            for i, (f, cap) in enumerate(part):
                files[f'p{i}'] = (f.name, f.read_bytes(), 'image/png')
                media.append({'type': 'photo', 'media': f'attach://p{i}', 'caption': cap[:1000]})
            r = tg('sendMediaGroup', data={'chat_id': chat, 'media': json.dumps(media, ensure_ascii=False)}, files=files)
            if not r or r.status_code != 200:
                print('send: 사진 묶음 실패', r and r.status_code, r and r.text[:200])
    if ok and '--test' not in sys.argv:
        sent[day] = datetime.now(KST).strftime('%H:%M')
        SENT.write_text(json.dumps(sent, indent=0))
    print(f'send: {day} {"보냄" if ok else "실패"}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
