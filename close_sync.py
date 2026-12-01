"""중화권 마감 자료를 클라우드 빌드로 넘긴다. 저장소가 공개라 git 에 올리지 않고, DB 사본과 같은 방식(CHINA_DB_PASS 로 암호화 → 릴리스 첨부)으로.

  python3 close_sync.py push      # 맥: close/days/*.json · freight.csv · bdi.csv → 릴리스 'chinaclose' 의 close.tar.xz.enc
  python3 close_sync.py pull      # 클라우드: 받아서 close/ 에 풀기 (build.py → build_close.py 가 화면 자료로)
"""
import io
import sys
import tarfile
import tempfile
from pathlib import Path

import config
import sync

TAG, ASSET = 'chinaclose', 'close.tar.xz.enc'
DIR = config.ROOT / 'close'


def push():
    pw = sync.password()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:xz') as t:
        keep = sorted(DIR.glob('days/*.json')) + sorted(DIR.glob('days/*.txt')) + sorted(DIR.glob('flow/*'))     # 클라우드가 이어 쓸 상태 전부(2026-12-01)
        for p in [x for x in keep if not x.name.endswith('.prompt.txt')] + [DIR / n for n in ('freight.csv', 'bdi.csv', 'pairs.json', 'sent.json', 'kr.csv')]:
            if p.exists():
                t.add(p, arcname=p.relative_to(DIR).as_posix())
    blob = sync.seal(pw, buf.getvalue())
    with tempfile.TemporaryDirectory() as tmp:
        a = Path(tmp) / ASSET
        a.write_bytes(blob)
        if sync.gh('release', 'view', TAG).returncode != 0:
            r = sync.gh('release', 'create', TAG, '--prerelease', '--title', '마감 정리 자료 (암호화)', '--notes', '맥이 매일 모으는 중화권 마감 정리 자료입니다. 암호화되어 있어 열 수 없습니다. 실행할 때마다 덮어씁니다.')
            if r.returncode != 0:
                raise SystemExit(f'close_sync: 릴리스 만들기 실패 — {r.stderr.strip()[:200]}')
        r = sync.gh('release', 'upload', TAG, '--clobber', str(a), timeout=600)
        if r.returncode != 0:
            raise SystemExit(f'close_sync: 올리기 실패 — {r.stderr.strip()[:200]}')
    print(f'close_sync push: {len(blob) / 1e6:.1f}MB')
    return 0


def pull():
    pw = sync.password()
    with tempfile.TemporaryDirectory() as tmp:
        r = sync.gh('release', 'download', TAG, '-p', ASSET, '-D', tmp, '--clobber', timeout=600)
        if r.returncode != 0:
            print('close_sync pull: 받을 것이 없다 —', r.stderr.strip()[:120])
            return 0
        raw = sync.unseal(pw, (Path(tmp) / ASSET).read_bytes())
    DIR.mkdir(exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:xz') as t:
        t.extractall(DIR, filter='data')
    print(f'close_sync pull: {len(list(DIR.glob("days/*.json")))}일')
    return 0


if __name__ == '__main__':
    sys.exit({'push': push, 'pull': pull}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: print(__doc__) or 1)())
