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

## 중화권 마감 정리 (2026-11-30~)

사용자가 노션 「M/D 중화권 신고가」로 손으로 쓰던 정리를 매일 자동으로. 2026-12-01부터 클라우드: 평일 17:20 tick → `.github/workflows/close.yml` → `close_cloud.sh`(상태는 릴리스 chinaclose). 맥 `close_run.sh` 는 손으로 돌릴 때만(launchd 는 꺼 둠 — 두 번 보내지 않게).

```
close_collect.py   수집 → close/days/<날짜>.json (사실만)
close_write.py     글 → close/days/<날짜>.txt  (숫자·목록은 코드, 결론·단상·섹터·뉴스는 claude -p)
build_close.py     → public/data/close/ (build.py 끝에서도 부름) · 화면 close.html '중화권 마감' 탭
close_send.py      → @beomjun_china_bot (본문 + 히트맵·연초 대비·탄산리튬·운임 캡처 7장)
close_sync.py      → 릴리스 chinaclose 에 암호화해 올림(저장소가 공개라 git 에 안 올림), 클라우드 빌드가 pull
```

- 출처: TradingView 스캐너(지수·히트맵 구성·신고가 후보·시장폭 — 사용자가 쓰던 히트맵·스크리너와 같은 곳), Sina(종가 검증 일봉·거래대금·선물·7x24 뉴스), 동방재부(남향·BDI), TWSE(3대 기관), 상해항운교역소(SCFI·CCFI, 과거 조회는 로그인이 필요해 매주 쌓음).
- 신고가 규칙은 hk-market-close-brief 스킬: 종가 ≥ 직전 52주 최고 종가, 장중만 넘으면 '장중 신고가 후 미달', 연속/재진입/신규, 유지율 = 전일 목록 중 오늘도 종가 신고가.
- 글 단계 인증: `CLAUDE_CODE_OAUTH_TOKEN` (.env). 터미널에서 `claude setup-token` 으로 받는다. 없거나 실패하면 숫자판만 보낸다.
- 종목 한글 표기: `close_ko.py` SEED(노션에서 쓰던 표기) + `inputs/name_ko.json`(글 단계가 새로 옮긴 것).
- 손으로 다시: `.venv/bin/python close_send.py <날짜> --again`, 시험 발송 `--test`, 글 없이 `close_write.py --no-llm`.
- 차트북(2026-12-01~, `close_charts.py` · `close_flows.py`): 범스 매크로 chartbook 꼴로 연초 대비 · 남향자금(누적·일별) · A주 신용잔고 · A주 거래대금 · 미중 10년 금리차와 위안 · 대만 3대 기관 · 탄산리튬(50·200일선) · 운임(BDI·SCFI). 히트맵 3장과 함께 봇에 사진 묶음으로. 이력은 `close/flow/*.csv`(대만은 실행마다 30일치씩 채움, 거래대금은 매일 쌓음).
- 페어(2026-12-01~, `close_pairs.py`): 중국 수급·차트(남향·ETF 순설정·신용잔고·금리차·위안·리튬·구리·BDI·홍콩·중국·대만 지수) ↔ 국내 KOSPI·KOSDAQ·섹터 ETF 12개, 주간(금→금) 같은 주·1·2주 선행. 유의 = BH q<0.05 + 앞뒤 두 구간 같은 부호·|r|≥0.15. '최근만' = 뒤 구간에서만 강함. 화면 '중화권 마감' 페어 칸, 봇은 금요일에 차트 1장(`close_send.py --pairs` 로 언제든).
- 한국 연계 ETF(2026-12-01~, `close_kretf.py`): 7709 하이닉스 2배·7747 삼성 2배·7347 삼성 −2배·513310 중한반도체·3121/3537 KOSPI200·3431·159687. 규모·1개월/3개월/연초 자금(TradingView 시장별 스캐너 — global 은 달러로 바꿔 줌, TV 좌수·NAV 는 상품마다 어긋나 안 씀), 513310 은 상해거래소 좌수로 일별 설정. 2배 조정 매매 추정 = L(L−1) × 전일 규모 × 기초자산 등락률. 본문 #한국연계ETF, 차트 2장.
