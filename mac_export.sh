#!/bin/zsh
# 맥에서 하루 두 번(launchd com.kimbob.beomschina.export): 미국 서버에서 막히는 중국 출처(농업농촌부 주간·玄田)를 받아
# inputs/*.csv 로 저장소에 올린다. 클라우드 수집은 웹이 막히면 이 파일을 읽는다.
cd "$HOME/Beom's China" || exit 1
mkdir -p logs
{
  echo "=== $(date '+%F %T')"
  .venv/bin/python collect_hog.py --export
  .venv/bin/python collect_moa.py --export
  git add inputs/hog_daily.csv inputs/moa_weekly.csv
  if ! git diff --cached --quiet; then
    git commit -q -m "맥 수집 $(date '+%F %H:%M'): 돼지 현물·농업농촌부 주간 (미국 서버에서 막히는 출처)" && git pull -q --rebase && git push -q && echo "올림"
  else
    echo "바뀐 것 없음"
  fi
} >> logs/mac_export.log 2>&1
