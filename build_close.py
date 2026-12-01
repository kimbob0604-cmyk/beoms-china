"""중화권 마감 정리 → 화면 자료.  python3 build_close.py

close/days/<날짜>.json(맥 수집, 클라우드는 close_sync.py pull 로 받음) → public/data/close/<날짜>.json + public/data/close/index.json
index.json = 날짜 목록 + 날짜별 한 줄(지수·신고가 수)과 마지막 날짜. build.py 가 끝에서 부른다.
"""
import json

import config

SRC = config.ROOT / 'close' / 'days'
OUT = config.DATA / 'close'


def main():
    days = sorted(SRC.glob('*.json')) if SRC.exists() else []
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in days:
        try:
            F = json.loads(p.read_text(encoding='utf-8'))
        except Exception:
            continue
        I = {x['k']: x for x in F.get('idx', [])}
        H = F.get('highs') or {}
        rows.append({'date': F['date'], 'hsi': I.get('hsi', {}).get('chg'), 'hstech': I.get('hstech', {}).get('chg'), 'sh': I.get('sh', {}).get('chg'),
                     'cyb': I.get('cyb', {}).get('chg'), 'star50': I.get('star50', {}).get('chg'),
                     'hk_n': len(H['hk']['list']) if H.get('hk') else None, 'a_n': len(H['a']['list']) if H.get('a') else None,
                     'a_ret': H['a']['retention'] if H.get('a') else None, 'head': ((F.get('brief') or {}).get('head') or [None])[0]})
        (OUT / p.name).write_text(json.dumps(F, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for old in OUT.glob('*.json'):
        if old.name not in ('index.json', 'pairs.json') and not (SRC / old.name).exists():
            old.unlink()
    pj = config.ROOT / 'close' / 'pairs.json'         # 중국 수급·차트 ↔ 국내 지수·섹터 페어(close_pairs.py)
    if pj.exists():
        (OUT / 'pairs.json').write_bytes(pj.read_bytes())
    (OUT / 'index.json').write_text(json.dumps({'days': rows[::-1], 'latest': rows[-1]['date'] if rows else None}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'build_close: {len(rows)}일')
    return rows[-1] if rows else None


if __name__ == '__main__':
    main()
