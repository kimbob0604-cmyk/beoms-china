"""collect_hog 가 실패 하위 작업을 종료 직전에 다시 찍는지, 종료 코드 기준(3개 이상 실패 시 1)이 그대로인지 시험. akshare 와 store 는 가짜.
python3 -m unittest discover -s tests -v"""
import io
import sys
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import collect_hog  # noqa: E402


class FakeConn:
    def execute(self, *a, **k):
        return self

    def commit(self):
        pass


def run_hog(failing):
    """failing: 실패시킬 akshare 함수 이름 집합. 나머지는 빈 표를 돌려준다."""
    import pandas as pd

    def ok(*a, **k):
        return pd.DataFrame({'date': [], 'value': [], '日期': [], '成交均价': [], '周期': [], '能繁母猪存栏': []})

    def boom(*a, **k):
        raise ConnectionError('blocked')

    ak = types.ModuleType('akshare')
    for n in ('futures_hog_core', 'futures_hog_cost', 'futures_hog_supply', 'futures_hog_spot_price'):
        setattr(ak, n, boom if n in failing else ok)
    logged = []
    fake_store = types.SimpleNamespace(connect=lambda: FakeConn(), put=lambda *a, **k: 0, log=lambda c, job, okf, msg='': logged.append((job, okf, msg)))
    buf = io.StringIO()
    with mock.patch.dict(sys.modules, {'akshare': ak}), mock.patch.object(collect_hog, 'store', fake_store), \
            mock.patch.object(collect_hog, 'sina', lambda s: []), mock.patch.object(sys, 'argv', ['collect_hog.py']), redirect_stdout(buf):
        rc = collect_hog.main()
    return rc, buf.getvalue(), logged


class CollectHog(unittest.TestCase):
    def test_no_failure_prints_no_recap(self):
        rc, out, logged = run_hog(set())
        self.assertEqual(rc, 0)
        self.assertNotIn('실패 하위 작업', out)

    def test_many_failures_exit_1_and_recap_at_end(self):
        rc, out, logged = run_hog({'futures_hog_core', 'futures_hog_cost', 'futures_hog_supply', 'futures_hog_spot_price'})
        self.assertEqual(rc, 1)
        tail = out.strip().splitlines()
        recap = next(i for i, s in enumerate(tail) if '실패 하위 작업' in s)
        self.assertGreater(recap, len(tail) - 20)
        self.assertTrue(all(s.startswith('hog:   - ') for s in tail[recap + 1:]))
        self.assertIn('ConnectionError', tail[-1])
        self.assertFalse(logged[0][1])         # store.log 는 실패로 남는다

    def test_two_failures_still_exit_0(self):
        rc, out, logged = run_hog({'futures_hog_core'})      # 외삼원 하나만 실패
        self.assertEqual(rc, 0)
        self.assertIn('실패 하위 작업 1개 (종료 코드 0)', out)


if __name__ == '__main__':
    unittest.main()
