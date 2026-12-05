"""Input tests and demo test. These run the command as a separate process."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, "-m", "samplingplan", *args],
                          capture_output=True, text=True, cwd=ROOT, encoding="utf-8")


class ExitCodeTests(unittest.TestCase):
    def test_c0_exit_0(self):
        r = run("c0", "--p", "0.05", "--confidence", "0.95")
        self.assertEqual(r.returncode, 0)
        self.assertIn("59", r.stdout)

    def test_design_no_plan_exit_1(self):
        r = run("design", "--p1", "0.01", "--p2", "0.02", "--model", "hypergeometric", "--lot", "20")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no plan found", r.stderr)

    def test_missing_option_exit_2(self):
        self.assertEqual(run("c0", "--p", "0.05").returncode, 2)

    def test_c_not_below_n_exit_2(self):
        self.assertEqual(run("oc", "--n", "5", "--c", "9").returncode, 2)

    def test_not_a_number_exit_2(self):
        self.assertEqual(run("c0", "--p", "abc", "--confidence", "0.9").returncode, 2)

    def test_unknown_command_exit_2(self):
        r = run("bogus")
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr)

    def test_no_command_exit_2(self):
        self.assertEqual(run().returncode, 2)

    def test_wrong_option_exit_2(self):
        self.assertEqual(run("c0", "--p", "0.05", "--confidence", "0.9", "--lots", "5").returncode, 2)

    def test_csv_flag_only_for_oc(self):
        self.assertEqual(run("points", "--n", "5", "--c", "1", "--csv").returncode, 2)

    def test_inf_value_exit_2(self):
        self.assertEqual(run("c0", "--p", "inf", "--confidence", "0.9").returncode, 2)

    def test_underscore_value_exit_2(self):
        self.assertEqual(run("points", "--n", "5_0", "--c", "1").returncode, 2)

    def test_json_parses(self):
        import json
        j = json.loads(run("points", "--n", "50", "--c", "1", "--json").stdout)
        self.assertEqual(j["plan"]["n"], 50)
        self.assertAlmostEqual(j["aql"], 0.007154, places=6)

    def test_csv_header(self):
        r = run("oc", "--n", "50", "--c", "1", "--steps", "4", "--csv")
        self.assertEqual(r.stdout.split("\n")[0], "p,pa")

    def test_lf_line_ends(self):
        self.assertNotIn(b"\r", subprocess.run([sys.executable, "-m", "samplingplan", "demo"],
                                               capture_output=True, cwd=ROOT).stdout)


class DemoTests(unittest.TestCase):
    def test_demo_exit_0_and_summary(self):
        r = run("demo")
        self.assertEqual(r.returncode, 0)
        self.assertIn("n = 132, c = 3", r.stdout)
        self.assertIn("LTPD point (Pa 0.10)", r.stdout)


if __name__ == "__main__":
    unittest.main()
