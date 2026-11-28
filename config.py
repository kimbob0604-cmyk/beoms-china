"""경로와 열쇠. 열쇠는 환경변수(클라우드 비밀값) → 이 폴더 .env 순서로 이름으로만 찾아 읽는다."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'db' / 'china.db'
PUBLIC = ROOT / 'public'
DATA = PUBLIC / 'data'
INPUTS = ROOT / 'inputs'          # 손으로 넣는 값(모돈 수 등, 무료 출처가 늦을 때)


def key(name: str) -> str:
    if os.environ.get(name):
        return os.environ[name]
    p = ROOT / '.env'
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            k, _, v = line.strip().partition('=')
            if k.strip() == name and v.strip():
                return v.strip().strip('"\'')
    return ''


# 중국 출처가 미국 서버에서 가끔 답을 안 해 akshare 요청이 끝없이 기다린다(2026-11-28) → 모든 requests 요청에 기본 30초 제한
import requests as _rq

_orig = _rq.sessions.Session.request


def _with_timeout(self, method, url, **kw):
    if kw.get('timeout') is None:
        kw['timeout'] = 30
    return _orig(self, method, url, **kw)


_rq.sessions.Session.request = _with_timeout
