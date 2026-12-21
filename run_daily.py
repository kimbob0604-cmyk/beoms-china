"""매일 갱신: 수집 → 빌드.  python3 run_daily.py [--build]
수집기 하나가 실패해도 나머지는 계속하고, 실패는 status.json 에 남는다.
수집기 실패는 부분 성공이다: 빌드와 pairs 가 성공하면 종료 코드 0 (DB 올리기·배포가 이어서 돈다).
빌드나 pairs 가 실패하면 종료 코드 1. 수집기 실패는 로그 맨 끝에 사유와 함께 다시 모아 찍는다."""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = [('hog', ['collect_hog.py']), ('moa', ['collect_moa.py']), ('macro', ['collect_macro.py']), ('activity', ['collect_activity.py']), ('mkt', ['collect_mkt.py'])]
CRITICAL = ('build', 'pairs')       # 이 둘이 실패해야 종료 코드 1


def reason_of(text):
    """수집기 출력에서 실패 사유 줄을 뽑는다: '실패' 가 든 줄(최대 4줄), 없으면 마지막 줄."""
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    hit = [s for s in lines if '실패' in s or 'Error' in s or 'Traceback' in s]
    pick = hit[-4:] if hit else lines[-1:]
    return ' | '.join(pick)[:240] if pick else '출력 없음'


def main():
    log = ROOT / 'logs' / f'{datetime.now():%Y-%m-%d}.log'
    log.parent.mkdir(exist_ok=True)
    jobs = [] if '--build' in sys.argv else JOBS
    fatal = []       # (이름, 종료 코드): 빌드·pairs 실패
    warns = []       # (이름, 종료 코드, 사유): 수집기 실패, 부분 성공으로 취급
    with log.open('a', encoding='utf-8') as f:
        for name, cmd in [*jobs, ('build', ['build.py']), *([('pairs', ['pairs.py'])] if jobs else [])]:
            f.write(f'\n[{datetime.now():%H:%M:%S}] {name}\n')
            f.flush()
            start = log.stat().st_size
            r = subprocess.run([sys.executable, *cmd], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=1800)
            if r.returncode:
                if name in CRITICAL:
                    fatal.append((name, r.returncode))
                else:
                    f.flush()
                    with log.open('rb') as g:
                        g.seek(start)
                        why = reason_of(g.read().decode('utf-8', 'replace'))
                    warns.append((name, r.returncode, why))
                    import store
                    store.log(store.connect(), name, False, f'종료 코드 {r.returncode}: {why}')
            print(f'{name}: {"정상" if not r.returncode else f"실패({r.returncode})"}')
        if jobs:      # 텔레그램(열쇠가 없으면 아무것도 보내지 않는다). 정기 보고는 차트 캡처로 1~2분
            subprocess.run([sys.executable, 'alert.py'], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=600)
        summary = summarize(warns, fatal)
        f.write('\n' + summary + '\n')
    print(summary)
    if warns and os.environ.get('GITHUB_ACTIONS'):     # 실행 화면 맨 위 주석으로도 보이게
        for name, rc, why in warns:
            print(f'::warning title=수집기 실패 {name}::종료 코드 {rc}: {why}')
    return 1 if fatal else 0


def summarize(warns, fatal):
    out = ['== 실행 요약 ==']
    if fatal:
        out.append('치명 실패(종료 코드 1): ' + ', '.join(f'{n}({rc})' for n, rc in fatal))
    if warns:
        out.append(f'수집기 실패 {len(warns)}개 (부분 성공, 빌드와 pairs 가 정상이면 종료 코드 0):')
        out += [f'  - {n} 종료 코드 {rc}: {why}' for n, rc, why in warns]
    if not fatal and not warns:
        out.append('전부 정상')
    return '\n'.join(out)


if __name__ == '__main__':
    sys.exit(main())
