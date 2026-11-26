# Beom's China

중국을 원인에서 결과 순서로 추적하는 개인 대시보드. 출발점은 '중국 돼지 사이클 → CPI' 논리이고, 해외 IB·연준식 추적 틀(합성 활동지수·신용 임펄스·디플레이터)을 단계적으로 더한다. 계획: Beom's Dashboard `docs/china-plan.md`.

```
.venv/bin/python run_daily.py     # 수집(collect_hog·collect_macro·collect_mkt) → 빌드(build.py)
.venv/bin/python serve.py         # http://127.0.0.1:8780
.venv/bin/python probe.py         # 출처 접속 시험(HTTP 코드)
```

- 화면: 오늘 · 성장(자체 활동지수) · 물가·디플레 · 돼지 사이클 · 신용·정책(신용 임펄스·M1−M2, 시차 측정) · 부동산 · 대외·원자재 · 시장. 3단계: 늦는 자료 수집·국면 알림·텔레그램.
- `inputs/sows.csv`: 능번모돈(만 두)을 손으로 넣는 칸 — 무료 출처가 늦을 때 통계국·농업농촌부 발표 값.
- 클라우드: `.github/workflows/daily.yml` (3시간마다, DB 는 릴리스 첨부로 이어 줌 `sync.py`, 화면은 `site_crypt.py` 로 잠가 배포). 비밀값 CHINA_PASS·CHINA_DB_PASS 는 사용자가 넣는다.
