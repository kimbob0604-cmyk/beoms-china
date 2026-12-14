#!/bin/zsh
# 맥에서 하루 두 번(launchd com.kimbob.beomschina.export): 미국 서버에서 막히는 중국 출처(농업농촌부 주간·玄田)를 받아
# inputs/*.csv 로 저장소에 올린다. 클라우드 수집은 웹이 막히면 이 파일을 읽는다.
cd "$HOME/Beom's China" || exit 1
mkdir -p logs

# 망이 없으면 바로 실패하지 않고 대상 이름 조회가 될 때까지 기다린다. 30초 간격 60번(약 30분)이 지나면 그대로 진행.
wait_net() {
  local py=${NET_PY:-/opt/homebrew/bin/python3.14} tries=0 result="성공"
  [[ -x $py ]] || py=.venv/bin/python
  while ! "$py" -c 'import socket, sys; [socket.getaddrinfo(h, 443) for h in sys.argv[1:]]' "$@" >/dev/null 2>&1; do
    (( tries == 0 )) && echo "망 대기 시작 $(date '+%F %T'): $*"
    (( tries >= 60 )) && { result="상한 지남, 그대로 진행"; break; }
    sleep 30
    (( tries += 1 ))
  done
  (( tries > 0 )) && echo "망 대기 끝 $(date '+%F %T'): $result (재시도 ${tries}번)"
  return 0
}

{
  echo "=== $(date '+%F %T')"
  wait_net xt.yangzhu.vip www.xmsyj.moa.gov.cn github.com
  .venv/bin/python collect_hog.py --export
  .venv/bin/python collect_moa.py --export
  git add inputs/hog_daily.csv inputs/moa_weekly.csv
  if ! git diff --cached --quiet; then
    git commit -q -m "맥 수집 $(date '+%F %H:%M'): 돼지 현물·농업농촌부 주간 (미국 서버에서 막히는 출처)"
  else
    echo "바뀐 것 없음"
  fi
  # 지난번에 못 올린 커밋도 여기서 다시 올린다
  # 다른 커밋(승인 전 병합 등)이 섞여 있으면 자동으로 올리지 않는다
  local ahead=$(git log '@{u}..' --format=%s 2>/dev/null)
  if [[ -n $ahead ]]; then
    if print -r -- "$ahead" | grep -qv '^맥 수집'; then
      echo "못 올린 커밋에 맥 수집 외 커밋이 있어 올리지 않음"
    else
      git pull -q --rebase && git push -q && echo "올림" || { git rebase --abort 2>/dev/null; echo "올리기 실패, 다음 실행에서 다시"; }
    fi
  fi
} >> logs/mac_export.log 2>&1
