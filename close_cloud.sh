#!/bin/bash
# 클라우드(GitHub Actions close.yml)용 실행: 상태 받기 → 이미 보냈으면 끝 → 수집 → 글 → 페어 → 화면 자료 → 봇 → 상태 올리기 → 사이트 배포
# 맥의 close_run.sh 와 같은 순서. DAY(날짜) · AGAIN(다시 보냄) · DRY(시험) 는 워크플로 입력.
cd "$(dirname "$0")" || exit 1
mkdir -p logs
exec > >(tee -a logs/close.log) 2>&1
echo "=== $(date '+%F %T') 클라우드"
python3 close_sync.py pull
D="${DAY:-$(date +%F)}"
if [ -z "$AGAIN" ] && [ -z "$DRY" ] && python3 -c "import json,sys; sys.exit(0 if '$D' in json.load(open('close/sent.json')) else 1)" 2>/dev/null; then
  echo "$D 는 이미 보냄 — 끝"; exit 0
fi
python3 close_collect.py "$D"; rc=$?
if [ $rc -eq 3 ]; then echo "휴장 — 끝"; exit 0; fi
if [ $rc -ne 0 ]; then echo "수집 실패($rc) — 3분 뒤 다시"; sleep 180; python3 close_collect.py "$D" || { echo "수집 두 번 실패"; exit 1; }; fi
python3 close_write.py "$D" | tail -3
python3 close_pairs.py | head -1
python3 build_close.py
if [ -n "$DRY" ]; then echo "시험 — 보내지 않음"; head -40 "close/days/$D.txt"; exit 0; fi
python3 close_send.py "$D" ${AGAIN:+--again}
python3 close_sync.py push && gh workflow run daily.yml -R "$GITHUB_REPOSITORY" --ref main -f force=true && echo "사이트 다시 배포 요청"
echo "=== 끝 $(date '+%T')"
