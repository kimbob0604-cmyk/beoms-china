#!/bin/zsh
# 중화권 마감 정리 (launchd com.kimbob.beomschina.close, 평일 17:40): 수집 → 글 → 화면 자료 → 차이나 봇 → 클라우드로 넘기고 사이트 다시 배포.
# 홍콩·A주 둘 다 휴장이면 수집기가 3 을 돌려주고 끝. 수집이 실패하면 5분 뒤 한 번 더.
cd "$HOME/Beom's China" || exit 1
mkdir -p logs
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
{
  echo "=== $(date '+%F %T')"
  .venv/bin/python close_collect.py; rc=$?
  if [ $rc -eq 3 ]; then echo "휴장 — 끝"; exit 0; fi
  if [ $rc -ne 0 ]; then echo "수집 실패($rc) — 5분 뒤 다시"; sleep 300; .venv/bin/python close_collect.py || { echo "수집 두 번 실패 — 끝"; exit 1; }; fi
  .venv/bin/python close_write.py | tail -3
  .venv/bin/python close_pairs.py | head -1
  .venv/bin/python build_close.py
  .venv/bin/python close_send.py
  if .venv/bin/python close_sync.py push; then
    gh workflow run daily.yml -R kimbob0604-cmyk/beoms-china -f force=true && echo "사이트 다시 배포 요청"
  fi
  echo "=== 끝 $(date '+%T')"
} >> logs/close.log 2>&1
