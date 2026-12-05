"""Golden tests: the port output equals the output of the original."""
import contextlib
import io
import json
import unittest
from pathlib import Path

from samplingplan import cli

GOLDEN = Path(__file__).resolve().parent.parent / "golden"


def run_cli(argv):
    """Run the command line in process. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class GoldenTests(unittest.TestCase):
    pass


def make_test(path):
    def test(self):
        rec = json.loads(path.read_text(encoding="utf-8"))
        code, out, err = run_cli(rec["argv"])
        self.assertEqual(code, rec["exit"])
        self.assertEqual(out, rec["stdout"])
        if rec["stderr"].startswith("usage:"):
            self.assertTrue(err.startswith("usage:"))
        else:
            self.assertEqual(err, rec["stderr"])
    return test


for _p in sorted(GOLDEN.glob("*.json")):
    setattr(GoldenTests, "test_" + _p.stem.replace("-", "_"), make_test(_p))


class DemoGoldenTest(unittest.TestCase):
    def test_demo_equals_original(self):
        expected = (GOLDEN / "demo.txt").read_text(encoding="utf-8")
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertEqual(out, expected)

    def test_golden_cases_exist(self):
        names = [p.stem for p in GOLDEN.glob("*.json")]
        for prefix in ("clean-", "defect-", "edge-"):
            self.assertTrue(any(n.startswith(prefix) for n in names), prefix)
        self.assertGreaterEqual(len(names), 3)


if __name__ == "__main__":
    unittest.main()
