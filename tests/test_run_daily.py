"""run_daily 종료 코드·실패 요약 시험. 실제 수집은 하지 않고 subprocess.run 과 store 를 가짜로 바꾼다.
python3 -m unittest discover -s tests -v"""
import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_daily  # noqa: E402


def run_with(codes, outputs=None, argv=('run_daily.py',), gha=''):
    """codes: 스크립트 이름 → 종료 코드(없으면 0). outputs: 스크립트 이름 → 로그에 쓸 출력"""
    outputs = outputs or {}
    calls = []
    logged = []

    def fake_run(cmd, cwd=None, stdout=None, stderr=None, timeout=None):
        script = Path(cmd[1]).name
        calls.append(script)
        if stdout is not None and script in outputs:
            stdout.write(outputs[script])
            stdout.flush()
        return types.SimpleNamespace(returncode=codes.get(script, 0))

    fake_store = types.ModuleType('store')
    fake_store.connect = lambda: 'conn'
    fake_store.log = lambda c, job, ok, msg='': logged.append((job, ok, msg))
    with tempfile.TemporaryDirectory() as d, mock.patch.object(run_daily, 'ROOT', Path(d)), \
            mock.patch.object(run_daily.subprocess, 'run', fake_run), \
            mock.patch.dict(sys.modules, {'store': fake_store}), \
            mock.patch.object(sys, 'argv', list(argv)), \
            mock.patch.dict('os.environ', {'GITHUB_ACTIONS': gha}):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = run_daily.main()
        logtext = next((Path(d) / 'logs').glob('*.log')).read_text(encoding='utf-8')
    return rc, buf.getvalue(), logtext, calls, logged


HOG_OUT = 'hog: 외삼원 실패 — ReadTimeout: x\nhog: 옥수수 실패 — ReadTimeout: y\nhog: 자돈 실패 — ReadTimeout: z\nhog: 6행 · 실패 [...]\n'


class RunDailyExit(unittest.TestCase):
    def test_all_ok(self):
        rc, out, log, calls, logged = run_with({})
        self.assertEqual(rc, 0)
        self.assertIn('전부 정상', out)
        self.assertEqual(logged, [])
        self.assertEqual(calls, ['collect_hog.py', 'collect_moa.py', 'collect_macro.py', 'collect_activity.py', 'collect_mkt.py', 'build.py', 'pairs.py', 'alert.py'])

    def test_collector_fail_is_partial_success(self):
        rc, out, log, calls, logged = run_with({'collect_hog.py': 1}, {'collect_hog.py': HOG_OUT})
        self.assertEqual(rc, 0)
        self.assertIn('build.py', calls)
        self.assertIn('pairs.py', calls)
        self.assertIn('hog: 실패(1)', out)

    def test_collector_fail_recorded_not_swallowed(self):
        rc, out, log, calls, logged = run_with({'collect_hog.py': 1}, {'collect_hog.py': HOG_OUT})
        self.assertEqual(len(logged), 1)
        job, ok, msg = logged[0]
        self.assertEqual((job, ok), ('hog', False))
        self.assertIn('종료 코드 1', msg)
        self.assertIn('자돈 실패', msg)          # 사유가 store.log 로 들어간다(status.json 으로 이어짐)

    def test_summary_is_last_in_log_and_stdout(self):
        rc, out, log, calls, logged = run_with({'collect_hog.py': 1, 'collect_moa.py': 2}, {'collect_hog.py': HOG_OUT, 'alert.py': 'alert: 끝\n'})
        for text in (out, log):
            summ = text[text.rindex('== 실행 요약'):]
            self.assertIn('수집기 실패 2개', summ)
            self.assertIn('- hog 종료 코드 1', summ)
            self.assertIn('자돈 실패', summ)                 # 사유가 요약에 있다
            self.assertTrue(summ.rstrip().splitlines()[-1].startswith('  - moa'))
        self.assertGreater(log.index('== 실행 요약'), log.index('alert: 끝'))      # 알림 출력 뒤, 맨 끝에 요약

    def test_build_fail_is_fatal(self):
        rc, out, log, calls, logged = run_with({'build.py': 1})
        self.assertEqual(rc, 1)
        self.assertIn('치명 실패', out)
        self.assertIn('build(1)', out)

    def test_pairs_fail_is_fatal(self):
        rc, out, log, calls, logged = run_with({'pairs.py': 1})
        self.assertEqual(rc, 1)
        self.assertIn('pairs(1)', out)

    def test_collector_and_build_fail_is_fatal(self):
        rc, out, log, calls, logged = run_with({'collect_hog.py': 1, 'build.py': 1})
        self.assertEqual(rc, 1)
        self.assertIn('치명 실패', out)
        self.assertIn('수집기 실패 1개', out)

    def test_build_only_mode(self):
        rc, out, log, calls, logged = run_with({}, argv=('run_daily.py', '--build'))
        self.assertEqual((rc, calls), (0, ['build.py']))
        rc, *_ = run_with({'build.py': 1}, argv=('run_daily.py', '--build'))
        self.assertEqual(rc, 1)

    def test_github_warning_annotation(self):
        _, out, *_ = run_with({'collect_hog.py': 1}, {'collect_hog.py': HOG_OUT}, gha='true')
        self.assertIn('::warning title=수집기 실패 hog::종료 코드 1', out)
        _, out, *_ = run_with({'collect_hog.py': 1}, {'collect_hog.py': HOG_OUT}, gha='')
        self.assertNotIn('::warning', out)

    def test_reason_of(self):
        self.assertIn('ReadTimeout', run_daily.reason_of(HOG_OUT))
        self.assertEqual(run_daily.reason_of(''), '출력 없음')
        self.assertEqual(run_daily.reason_of('a\nb\n'), 'b')


if __name__ == '__main__':
    unittest.main()
