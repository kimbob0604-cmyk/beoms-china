"""중화권 마감 정리 — 글쓰기.  python3 close_write.py [YYYY-MM-DD] [--no-llm]

close/days/<날짜>.json(사실) → close/days/<날짜>.txt(텔레그램 본문) + JSON 의 'brief' 칸.

나눠 맡는다:
- 코드가 그대로 찍는 것: #지수 숫자, 홍콩·A주 거래대금·종목 수, HSTECH 상승/하락 종목, 연초 대비, 52주 신고가 목록·유지율, 원자재·운임.
- Claude(맥의 claude CLI, `claude -p`)가 쓰는 것: #결론(단상·→ 줄), 홍콩·상하이 상승/하락 섹터 줄, HSTECH 한 줄, #핵심뉴스, 신고가 종목의 업종 한 구절, 처음 보는 종목의 한글 표기.
  넘기는 자료 안의 숫자만 쓰게 하고, 글 속 % 숫자가 자료에 없으면 로그에 남긴다.
  인증: CLAUDE_CODE_OAUTH_TOKEN(이 폴더 .env, `claude setup-token` 으로 받은 1년짜리) — 없거나 실패하면 글 칸을 비우고 숫자판만 보낸다.
문체는 사용자의 노션 '중화권 신고가'(11/23·11/26)와 hk-market-close-brief 스킬 규칙을 따른다.
"""
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import close_ko as KO
import config

KST = timezone(timedelta(hours=9))
DAYS = config.ROOT / 'close' / 'days'
MINUS = '−'

STYLE = """너는 여의도 바이사이드 운용사의 중화권(홍콩·A주) 담당 애널리스트를 돕는다. 매일 장 마감 뒤 텔레그램으로 보낼 '중화권 신고가' 정리의 글 부분을 쓴다.

[절대 원칙]
1. 숫자는 아래 자료(JSON)에 있는 것만 쓴다. 자료에 없는 수치·사실을 만들지 않는다. 등락률은 소수 둘째 자리, 음수는 '−'(U+2212)로.
2. 이유를 지어내지 않는다. 뉴스로 확인되는 재료가 없으면 원인을 쓰지 말고 가격 움직임의 성격만 쓴다(예: '전일 급등 반도체·성장주 되돌림, 희토류·부동산으로 순환', '섹터 동조'). '확인 안 됨'·'계기 없음'·'재료 없음' 같은 말은 쓰지 않는다(사용자: 의미 없음). 보도와 공시를 구분한다(보도 단계면 '보도').
3. 반도체와 AI 하드웨어 부품(광모듈·PCB·광통신)을 뭉뚱그리지 않는다. 반도체 논증은 과창50, AI 부품 논증은 창업판과 대조한다. 항셍테크는 인터넷·소비 중심이다.
4. '홍콩 소외'를 말하기 전에 같은 종목 A/H 등락(자료 ah)을 비교한다. 양쪽이 같이 약하면 산업 공통 요인이다.
5. 남향자금 순매수가 곧 상승은 아니다.
6. 신고가 목록에 초소형주·상한가가 몰리면 '시장 전체 확산으로 보기 어렵다'고 쓴다. 유지율 급락은 분포일 신호로 본다.

[문체]
- 한국어. 데이터 중심 간결체, 명사형 종결. '→'로 논리 전개. 감정어·과장·비유 금지.
- 금지어: 탄생일, 아킬레스건, 최전선, 전형적, 서프라이즈 러시, 공진, 반가운, 뚜렷한, 주목할 만한, 눈에 띄는, 견인, 랠리 등 수사.
- 종목 표기: 한글 이름 + 필요하면 등락률. 예) 위수커지 +20.00%, 중지쉬촹 H +4.80%. 중국 종목 한글 표기는 사용자가 쓰던 방식(아래 names 에 있으면 그대로, 없으면 새로 만든다: 은행·전력처럼 익숙한 단어는 한자음(중신은행·화넝수력), 고유명은 중국어 발음(위수커지·야거얼·베이웨이커지), 잘 알려진 영문명은 영문(CATL·BYD·SMIC)).
- 섹터 줄은 '상승: 로봇, AI 숏폼 드라마 미디어, 광모듈, 귀금속' 처럼 쉼표로 나열. 업종명은 자료 업종보다 시장에서 부르는 테마 이름이 자연스러우면 그걸 쓴다(종목 구성으로 판단).

[길이 — 텔레그램 한 화면 분량. 전체 본문(코드가 붙이는 숫자 포함) 2,500자 안팎이 목표]
- head 4~5줄, 줄마다 45자 이내 — 결론이 본문의 중심이다. 다룰 것: ① 지수 성격(반전·연속 기록) ② 시장폭·거래대금 ③ 주도 테마와 약세 테마 ④ 신고가 수·유지율과 그 성격 ⑤ 홍콩·HSTECH(필요하면 대만). 하루 성격을 판단하는 문장이지 뉴스 요약이 아니다.
- thought 1문장 50자 이내, '단상:' 머리 없이: 그날 움직임의 계기를 이름만 짚는다. 뉴스로 확인되는 계기가 없으면 그날 흐름의 성격(되돌림·순환·동조)을 한 줄로(예: '메모리 공급 부족 보도와 SK하이닉스 자사주 확대가 계기'). 본문에서는 #단상 섹션 첫 줄, 그 아래 arrows 가 이어진다. 수치·세부 내용은 #핵심뉴스에만 쓰고 단상·화살표에서 되풀이하지 않는다.
- arrows 3~4줄, 줄마다 55자 이내, 종목은 줄마다 2개까지. 뉴스 내용을 다시 쓰지 말고 가격 반응(무엇이 오르고 무엇이 반납했는지, A/H·지수 간 비교)만.
- hk_up·hk_down·sh_up·sh_down: 테마 이름만 4~5개(종목 이름·등락률 없이), 줄마다 45자 이내. 꼭 필요하면 종목 1개.
- hstech_note: 35자 이내 한 줄, 특기할 것이 없으면 빈 문자열.
- news: 4~6건, 건마다 75자 이내 한 줄. 괄호 설명·출처 표기 최소화.
- pick_hk(최대 5)·pick_a(최대 8): 신고가 목록에서 대표성 기준으로 고른 코드. 시총·테마를 대표하는 것 우선, 초소형 상한가가 몰리면 1~2개만. 나머지는 코드가 '외 N종'으로 묶는다.
- 거래대금은 '1조 5,529억위안'처럼 조 단위. breadth_a.lu 는 '+9.9% 이상 종목 수'(창업판·과창판 상한가는 20%라 '상한가'로 부르지 않는다).
- 자료가 장중 값일 수 있으니 '마감 3,676' 같은 지수 수준은 쓰지 않는다(지수 줄은 코드가 따로 찍는다).

[사용자가 직접 쓴 예시 — 형식·말투 기준. 단, 여기 단상은 길다: 지금은 결론을 4~5줄로 늘리고 단상은 계기 이름만 한 문장]
#결론
중국 증시 안정 3대 조치 첫날, 상하이 장중 −1.62%에서 +0.15% 반전
창업판 +3.08%, 상승 4,658종
A주 신고가 23종 → 7종, 유지율 17%
HSTECH −0.09%, 9거래일 연속 하락

단상: 융자증거금 비율 하한 100% → 80%(11/30 시행, 이론상 약 4,000억위안), 창업판 시장조성자 제도, 수수료 감면.
-> 상승은 중소형 성장주: 로봇, AI 숏폼 드라마 미디어, 광모듈, 귀금속. 위수커지 상한가
-> 11/20 방어 대형주 반납: 페트로차이나, 핑안, 마오타이, 대형 은행. 상하이50 −0.86%
-> 홍콩은 HSTECH 편입 확정 광통신 PCB와 금광 강세, 전기차 약세
-> 대만 금감위 공매도 제한 3차 조치와 국안기금, TAIEX +2.16%. 3대 기관 순매도는 지속

#홍콩 −0.12%
상승: 금광, HSTECH 편입 광통신 PCB, 레노버, 바이오, 상미커지
하락: 전기차, 쉬인, 왕왕, 거래소. 플랫폼은 보합권

#핵심뉴스
1. 중국 증시 안정 3대 조치(11/22): 융자증거금 비율 하한 100% → 80%(11/30 시행), 창업판 시장조성자 제도 의견수렴, 거래소 수수료 감면 및 기존 면제 2028년까지 연장
2. HSTECH 30종 → 50종, 20종 편입 확정(12/7 시행): CATL, 중지쉬촹, 리쉰정밀, 성훙과기, 란치과기, 비런과기, 창페이광섬유 등.
3. 중국 집적회로 수입 10월 60%대 후반 증가, 수입량 +2%로 단가가 증가 주도

[출력] 아래 JSON 하나만. 다른 말·코드블록 표시 없이.
{
 "names": {"종목코드": "한글 표기", ...},           // need_names 의 모든 코드
 "tags": {"종목코드": "업종·테마 한 구절", ...},      // 신고가 목록(highs)의 모든 코드, 10자 안팎. 예: "냉동 공조", "지방은행", "AI 광모듈"
 "pick_hk": ["코드", ...], "pick_a": ["코드", ...],   // 위 [길이] 참고
 "head": ["결론 첫 줄", ...],                         // 4~5줄. 그날 성격 판단(지수·시장폭·주도/약세 테마·신고가·홍콩)
 "thought": "...",                              // 1문장 50자 이내. 계기 이름만, 수치는 뉴스에
 "arrows": ["-> ...", ...],                           // 3~4줄. 무엇이 오르고 무엇이 반납했는지, 홍콩·대만 한 줄씩
 "hk_up": "상승: ...", "hk_down": "하락: ...",
 "hstech_note": "HSTECH 한 줄(장중 흐름·연속 기록 등, 자료로 확인되는 것만)",
 "sh_up": "상승: ...", "sh_down": "하락: ...",
 "news": ["1. ...", ...]                              // 4~6건. 뉴스 원문(중국어)에서 시장에 중요한 것만 한국어로 요약, 수치 포함, 날짜는 M/D
}"""


def pct(v, d=2):
    if v is None:
        return '–'
    return f"{'+' if v > 0 else (MINUS if v < 0 else '')}{abs(v):.{d}f}%"


def num(v, d=0):
    return '–' if v is None else f'{v:,.{d}f}'


def jo(v):
    """억 단위 → '1조 9,833억'"""
    if v is None:
        return '–'
    j, e = divmod(int(round(v)), 10000)
    return f'{j}조 {e:,}억' if j else f'{e:,}억'


def name_of(F, code, ko):
    return ko.get(code) or (F['names'].get(code) or {}).get('ko') or (F['names'].get(code) or {}).get('cn') or code


def prev_day(today):
    L = sorted(p for p in DAYS.glob('*.json') if p.stem < today)
    if not L:
        return None
    try:
        return json.loads(L[-1].read_text(encoding='utf-8'))
    except Exception:
        return None


def llm_input(F, P, ko):
    nm = lambda c: name_of(F, c, ko)
    need = set()
    def lead(L):
        return [{'ind': x['ind'], 'chg': x['chg'], 'n': x['n'], 'up': x['up'], 'lead': [f'{nm(c)}({c}) {pct(v)}' for c, v in x['lead']]} for x in L]
    S = F['sectors']
    data = {
        'date': F['date'], 'traded': F['traded'],
        'idx': F['idx'], 'ref': F['ref'], 'breadth_a': F['breadth'], 'southbound': F['south'], 'taiwan_3inst': F['tw'],
        'flows_history': F.get('flows'),
        'korea_linked_etf': [{k: r.get(k) for k in ('code', 'name', 'chg', 'aum_krw', 'flow_krw', 'rebal_krw', 'f1m_krw', 'prem')} for r in (F.get('kretf') or {}).get('rows', [])],   # 원 단위, 조정매매·자금은 추정
        'korea_linked_under': (F.get('kretf') or {}).get('under'),          # 남향 5·20일 합, 신용잔고 변화, 미중 금리차, 위안, 대만 기관 5·20일 합
        'hk_sectors_top': lead(S['hk'][:10]), 'hk_sectors_bottom': lead(S['hk'][-10:]),
        'a_sectors_top': lead(S['a'][:12]), 'a_sectors_bottom': lead(S['a'][-12:]),
        'hk_bigcap_movers': {k: [f'{nm(x[0])}({x[0]}) {pct(x[1])} 시총{x[2]}B {x[3]}' for x in v] for k, v in F['movers']['hk'].items()},
        'hk_movers_5b+': {k: [f'{nm(x[0])}({x[0]}) {pct(x[1])} 시총{x[2]}B {x[3]}' for x in v] for k, v in F['movers']['hk_small'].items()},
        'a_bigcap_movers': {k: [f'{nm(x[0])}({x[0]}) {pct(x[1])} 시총{x[2]}B {x[3]}' for x in v] for k, v in F['movers']['a'].items()},
        'a_movers_5b+': {k: [f'{nm(x[0])}({x[0]}) {pct(x[1])} 시총{x[2]}B {x[3]}' for x in v] for k, v in F['movers']['a_small'].items()},
        'hstech_members': [f'{nm(x[0])}({x[0]}) {pct(x[1])}' for x in F['hstech']],
        'ah': [f"{nm(x['h'])} H {pct(x['hchg'])} vs A {pct(x['achg'])}" for x in F['ah']],
        'highs': {}, 'commodities': F['cm'], 'freight': F['fr'],
        'news_cn': [f"[{x['t']}] {x['x']}" for x in F['news']['items']],
    }
    for side in ('hk', 'a'):
        h = F['highs'].get(side)
        if not h:
            continue
        data['highs'][side] = {
            'n': len(h['list']), 'prev_n': h['prev_n'], 'kept': h['kept'], 'retention_pct': h['retention'],
            'list': [{'code': x['code'], 'name': nm(x['code']), 'cn': x.get('cn'), 'chg': x['chg'], 'kind': x['kind'], 'cap_B': x['cap'], 'ind': x['ind'], 'ret5d': x['ret5'], 'rel_vol': x['rvol'],
                      'prev_max_close': x['prev_max'], 'prev_max_date': x['prev_max_date'], 'listed_lt_1y': x['young']} for x in h['list']],
            'lost': [f"{nm(x['code'])} {pct(x['chg'])}" for x in h['lost']], 'touch_only': [f"{nm(x['code'])} {pct(x['chg'])}" for x in h['touch']],
        }
        need |= {x['code'] for x in h['list'] + h['lost'] + h['touch']}
    for v in F['movers'].values():
        need |= {x[0] for x in v['up'][:8] + v['down'][:8]}
    need |= {x[0] for x in F['hstech']} | {x['h'] for x in F['ah'][:15]}
    for L in (S['hk'][:10], S['hk'][-10:], S['a'][:12], S['a'][-12:]):
        for x in L:
            need |= {c for c, _ in x['lead']}
    data['need_names'] = {c: (F['names'].get(c) or {}).get('cn') for c in sorted(need) if not ko.get(c)}
    data['names'] = {c: ko[c] for c in sorted(need) if ko.get(c)}
    if P and P.get('brief'):
        data['yesterday'] = {'date': P['date'], 'head': P['brief'].get('head'), 'thought': P['brief'].get('thought')}
    return data


def ask_claude(prompt, timeout=900):
    tok = config.key('CLAUDE_CODE_OAUTH_TOKEN')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CLAUDE', 'ANTHROPIC'))}
    env.update({'HOME': os.path.expanduser('~'), 'PATH': f"{os.path.expanduser('~/.local/bin')}:/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '/usr/bin:/bin')}"})
    if tok:
        env['CLAUDE_CODE_OAUTH_TOKEN'] = tok
    exe = os.path.expanduser('~/.local/bin/claude')
    import shutil
    cmd = [exe if os.path.exists(exe) else (shutil.which('claude') or 'claude'), '-p', '--model', os.environ.get('CLOSE_MODEL', 'opus'), '--output-format', 'text', '--tools', '',
           '--strict-mcp-config', '--no-session-persistence', '--system-prompt', STYLE]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, env=env, cwd='/tmp')
    out = (r.stdout or '').strip()
    if r.returncode != 0 or not out:
        raise RuntimeError(f'claude 실패({r.returncode}): {(out or r.stderr)[:200]}')
    m = re.search(r'\{.*\}', out, re.S)
    if not m:
        raise RuntimeError(f'JSON 없음: {out[:200]}')
    return json.loads(m.group(0))


def facts_numbers(F):
    s = json.dumps({k: v for k, v in F.items() if k not in ('series', 'idx_hist', 'heat', 'news')}, ensure_ascii=False)
    return {round(abs(float(x)), 2) for x in re.findall(r'-?\d+\.\d+', s)} | {round(abs(float(x)), 2) for x in re.findall(r'-?\d+\.\d+', json.dumps(F.get('news', {}), ensure_ascii=False))}


def check(B, F):
    known = facts_numbers(F)
    bad = []
    for k in ('head', 'arrows', 'hk_up', 'hk_down', 'hstech_note', 'sh_up', 'sh_down', 'thought'):
        v = B.get(k)
        txt = ' '.join(v) if isinstance(v, list) else (v or '')
        for x in re.findall(r'[+−\-]?(\d+\.\d{2})%', txt):
            if round(float(x), 2) not in known:
                bad.append(x)
    return bad


NOISE = re.compile(r'\s*\(?(개별\s*)?(계기|재료|이유|뉴스)\s*(는\s*)?(확인\s*안\s*됨|확인되지\s*않음|없음)\)?\s*[,·]?\s*')


def clean(B):
    """'개별 계기 확인 안 됨' 같은 말을 지운다 — 사용자 요청(2026-12-02): 의미 없음"""
    for k in ('head', 'thought', 'arrows', 'hk_up', 'hk_down', 'hstech_note', 'sh_up', 'sh_down', 'news'):
        v = B.get(k)
        if isinstance(v, list):
            B[k] = [x for x in (NOISE.sub(' ', t).strip(' ,·') for t in v) if x and x not in ('->',)]
        elif isinstance(v, str):
            B[k] = NOISE.sub(' ', v).strip(' ,·')
    return B


def assemble(F, B, ko):
    nm = lambda c: name_of(F, c, ko)
    d = date.fromisoformat(F['date'])
    I = {x['k']: x for x in F['idx']}
    out = [f'{d.month}/{d.day} 중화권 신고가', '']
    out.append('#결론')
    if B.get('head'):
        out += B['head']
        if B.get('thought') or B.get('arrows'):
            out += ['', '#단상']
            if B.get('thought'):
                out.append(re.sub(r'^\s*단상\s*[:：]\s*', '', B['thought']))      # '단상:' 머리는 섹션 제목으로 옮겼다
            out += B.get('arrows') or []
    else:
        hk, a = F['highs'].get('hk'), F['highs'].get('a')
        out.append(f"HSI {pct(I['hsi']['chg'])}, HSTECH {pct(I['hstech']['chg'])}, 상하이 {pct(I['sh']['chg'])}, 창업판 {pct(I['cyb']['chg'])}")
        if a:
            out.append(f"A주 신고가 {a['prev_n']}종 → {len(a['list'])}종" + (f", 유지율 {a['retention']:.0f}%" if a['retention'] is not None else ''))
        out.append('(글 쓰기 단계 실패 — 숫자만)')
    out += ['', '#지수']
    order = [x for x in F['idx'] if x['chg'] is not None and x['k'] != 'taiex']
    order.sort(key=lambda x: -x['chg'])
    out += [f"{x['name']} {pct(x['chg'])}" + (f" ({abs(x['streak'])}거래일 연속 {'상승' if x['streak'] > 0 else '하락'})" if x['streak'] and abs(x['streak']) >= 4 else '') for x in order]

    br = F['breadth']
    out += ['', f"#홍콩 {pct(I['hsi']['chg'])}"]
    if B.get('hk_up'):
        out += [B['hk_up'], B.get('hk_down', '')]
    else:
        out += [f"상승: {', '.join(x['ind'] for x in F['sectors']['hk'][:5])}", f"하락: {', '.join(x['ind'] for x in F['sectors']['hk'][-5:][::-1])}"]
    extra = []
    if br.get('hk_amt'):
        extra.append(f"거래대금 {num(br['hk_amt'])}억 HKD")
    if F.get('south') and F['south'].get('net') is not None:
        extra.append(f"남향자금 순{'매수' if F['south']['net'] >= 0 else '매도'} {num(abs(F['south']['net']), 1)}억위안")
    if extra:
        out.append(', '.join(extra))

    ht = F['hstech']
    out += ['', f"#HSTECH {pct(I['hstech']['chg'])}"]
    if B.get('hstech_note'):
        out.append(B['hstech_note'])
    ups = [nm(x[0]) for x in ht if (x[1] or 0) > 0][:4]
    downs = [nm(x[0]) for x in ht[::-1] if (x[1] or 0) < 0][:4]
    out.append('상승: ' + (', '.join(ups) or '없음'))
    out.append('하락: ' + (', '.join(downs) or '없음'))
    out.append(f"연초 대비 HSTECH {pct(I['hstech']['ytd'])}, 과창50 {pct(I['star50']['ytd'])}, TAIEX {pct(I['taiex']['ytd'])}")

    out += ['', f"#상하이 {pct(I['sh']['chg'])}"]
    if B.get('sh_up'):
        out += [B['sh_up'], B.get('sh_down', '')]
    else:
        out += [f"상승: {', '.join(x['ind'] for x in F['sectors']['a'][:5])}", f"하락: {', '.join(x['ind'] for x in F['sectors']['a'][-5:][::-1])}"]
    P = prev_day(F['date'])
    line = f"상승 {num(br['up'])}종, 하락 {num(br['down'])}종, +9.9% 이상 {num(br['lu'])}종"
    if br.get('amt'):
        pa = (P or {}).get('breadth', {}).get('amt')
        line += f". 거래대금 {jo(br['amt'])}위안" + (f"({'+' if br['amt'] - pa >= 0 else MINUS}{num(abs(br['amt'] - pa))}억)" if pa else '')
    out.append(line)

    try:                                       # 한국 연계 ETF (close_kretf.py, 숫자는 코드가)
        import close_kretf
        L = close_kretf.lines(F.get('kretf'))
        if L:
            out += [''] + L
    except Exception:
        pass

    if B.get('news'):
        out += ['', '#핵심뉴스']
        out += B['news']

    tags = B.get('tags') or {}
    for side, title, cur in (('hk', '#홍콩52주신고가', 'HKD'), ('a', '#중국52주신고가', 'CNY')):
        h = F['highs'].get(side)
        if not h:
            continue
        head = f"{title} {len(h['list'])}종"
        if h['prev_n']:
            head += f" (전일 {h['prev_n']}종 중 {h['kept']}종 유지)"
        out += ['', head]
        # 대표성 기준으로 고른 것만(글 단계 pick_*), 없으면 시총 큰 순 — 나머지는 '외 N종' (hk-market-close-brief: 7~15종만 싣는다)
        lim = 5 if side == 'hk' else 8
        pick = [c for c in (B.get(f'pick_{side}') or []) if any(x['code'] == c for x in h['list'])][:lim]
        show = [x for x in h['list'] if x['code'] in pick] if pick else sorted(h['list'], key=lambda x: -(x['cap'] or 0))[:lim]
        show.sort(key=lambda x: -(x['chg'] or 0))
        for x in show:
            t = tags.get(x['code']) or x['ind']
            out.append(f"{nm(x['code'])} ({x['code']}) {pct(x['chg'])} {t}" + (f" · {x['streak']}일 연속" if x['streak'] >= 3 else ''))
        rest = [x for x in h['list'] if x not in show]
        if rest:
            out.append(f"외 {len(rest)}종: " + ', '.join(nm(x['code']) for x in sorted(rest, key=lambda x: -(x['chg'] or 0))[:6]) + (' 등' if len(rest) > 6 else ''))
        if h['touch']:
            out.append('장중 신고가 후 미달: ' + ', '.join(f"{nm(x['code'])}({x['code']})" for x in h['touch']))

    cm, fr = F.get('cm') or {}, F.get('fr') or {}
    if cm or fr:
        out += ['', '#원자재·운임']
        md = lambda x: '' if x['date'] == F['date'] else f" ({x['date'][5:].replace('-', '/')})"      # 오늘 값이 아니면 날짜를 붙인다
        x = cm.get('lc')
        if x:
            out.append(f"탄산리튬 {num(x['last'])}위안/t {pct(x['d1'])} (1개월 {pct(x['m1'], 1)}, 연초 {pct(x['ytd'], 1)}){md(x)}")
        short = {'ps': '폴리실리콘', 'si': '실리콘', 'cu': '구리', 'i': '철광석'}
        L = [f"{short[k]} {pct(cm[k]['d1'])}{md(cm[k])}" for k in short if cm.get(k)]
        if L:
            out.append(' · '.join(L))
        L = [f"{nm_} {num(fr[k]['last'])} {pct(fr[k]['d1'])}" for k, nm_ in (('scfi', 'SCFI'), ('ccfi', 'CCFI')) if fr.get(k)]
        if fr.get('bdi'):
            L.append(f"BDI {num(fr['bdi']['last'])} (1개월 {pct(fr['bdi']['m1'], 1)})")
        if L:
            out.append(' · '.join(L) + (f" — SCFI·CCFI는 {fr['scfi']['date'][5:].replace('-', '/')} 주간" if fr.get('scfi') else ''))
    return '\n'.join(out).replace('\n\n\n', '\n\n').strip()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    day = args[0] if args else datetime.now(KST).date().isoformat()
    p = DAYS / f'{day}.json'
    F = json.loads(p.read_text(encoding='utf-8'))
    ko = KO.names()
    B = {}
    if '--no-llm' not in sys.argv:
        data = llm_input(F, prev_day(day), ko)
        prompt = '아래 자료로 오늘 정리의 글 부분을 JSON 으로 써라.\n\n' + json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        if '--dump' in sys.argv:                # 넘길 자료만 보고 싶을 때
            (DAYS / f'{day}.prompt.txt').write_text(prompt, encoding='utf-8')
            print('write: 프롬프트', len(prompt), '자')
            return 0
        try:
            t0 = datetime.now()
            fake = os.environ.get('CLOSE_FAKE_JSON')      # 시험: 미리 써 둔 결과로 조립만
            B = json.loads(Path(fake).read_text(encoding='utf-8')) if fake else ask_claude(prompt)
            print(f'write: claude {int((datetime.now() - t0).total_seconds())}초, 이름 {len(B.get("names") or {})}개')
            if B.get('names'):
                KO.add_names({k: v for k, v in B['names'].items() if isinstance(v, str)})
                ko = KO.names()
            bad = check(B, F)
            if bad:
                print('write: 자료에서 못 찾은 % 숫자 —', ', '.join(bad[:20]))
            B['unverified'] = bad
        except Exception as e:
            print('write: 글 단계 실패 —', type(e).__name__, str(e)[:300])
            B = {'error': str(e)[:300]}
    B = clean(B)
    text = assemble(F, B, ko)
    F['brief'] = {k: B.get(k) for k in ('head', 'thought', 'arrows', 'hk_up', 'hk_down', 'hstech_note', 'sh_up', 'sh_down', 'news', 'tags', 'unverified', 'error') if B.get(k) is not None}
    F['brief']['text'] = text
    # 한글 이름을 사실 파일에도 반영(화면 히트맵·표가 쓴다)
    for c, v in F['names'].items():
        if ko.get(c):
            v['ko'] = ko[c]
    for side in ('hk', 'a'):
        h = F['highs'].get(side)
        if h:
            for x in h['list'] + h['touch'] + h['lost']:
                x['name'] = ko.get(x['code']) or x.get('cn') or x['name']
                if (B.get('tags') or {}).get(x['code']):
                    x['tag'] = B['tags'][x['code']]
    p.write_text(json.dumps(F, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (DAYS / f'{day}.txt').write_text(text, encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
