"""매일 갱신: 수집 → 빌드.  python3 run_daily.py [--build]
수집기 하나가 실패해도 나머지는 계속하고, 실패는 status.json 에 남는다."""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = [('hog', ['collect_hog.py']), ('moa', ['collect_moa.py']), ('macro', ['collect_macro.py']), ('activity', ['collect_activity.py']), ('mkt', ['collect_mkt.py'])]


def main():
    log = ROOT / 'logs' / f'{datetime.now():%Y-%m-%d}.log'
    log.parent.mkdir(exist_ok=True)
    jobs = [] if '--build' in sys.argv else JOBS
    bad = 0
    with log.open('a', encoding='utf-8') as f:
        for name, cmd in [*jobs, ('build', ['build.py']), *([('pairs', ['pairs.py'])] if jobs else [])]:
            f.write(f'\n[{datetime.now():%H:%M:%S}] {name}\n')
            f.flush()
            r = subprocess.run([sys.executable, *cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=1800)
            if r.returncode:
                bad += 1
                if name not in ('build', 'pairs'):
                    import store
                    store.log(store.connect(), name, False, f'종료 코드 {r.returncode}')
            print(f'{name}: {"정상" if not r.returncode else f"실패({r.returncode})"}')
        if jobs:      # 텔레그램(열쇠가 없으면 아무것도 보내지 않는다). 정기 보고는 차트 캡처로 1~2분
            subprocess.run([sys.executable, 'alert.py'], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=600)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
