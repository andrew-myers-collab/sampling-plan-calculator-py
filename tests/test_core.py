"""Rule and formula tests for the math module."""
import json
import math
import unittest
from pathlib import Path

from samplingplan import core
from samplingplan.core import RangeError

FIX = json.loads((Path(__file__).resolve().parent / "fixtures.json").read_text(encoding="utf-8"))


class MathTests(unittest.TestCase):
    def test_log_choose(self):
        self.assertEqual(core.log_choose(10, 0), 0)
        self.assertAlmostEqual(math.exp(core.log_choose(10, 3)), math.comb(10, 3), places=6)
        self.assertAlmostEqual(core.log_choose(10, 3), core.log_choose(10, 7))

    def test_log_choose_k_above_n(self):
        with self.assertRaises(RangeError):
            core.log_choose(3, 5)

    def test_binomial_fixtures(self):
        for f in FIX["binomialPa"]:
            self.assertAlmostEqual(core.binomial_pa(f["n"], f["c"], f["p"]), f["pa"], places=6)

    def test_poisson_fixtures(self):
        for f in FIX["poissonPa"]:
            self.assertAlmostEqual(core.poisson_pa(f["n"], f["c"], f["p"]), f["pa"], places=6)

    def test_hypergeometric_fixtures(self):
        for f in FIX["hypergeometricPa"]:
            self.assertAlmostEqual(core.hypergeometric_pa(f["N"], f["D"], f["n"], f["c"]), f["pa"], places=6)

    def test_binomial_ends(self):
        self.assertEqual(core.binomial_pa(10, 1, 0), 1)
        self.assertEqual(core.binomial_pa(10, 1, 1), 0)

    def test_pa_never_above_one(self):
        self.assertLessEqual(core.poisson_pa(5, 4, 0.0), 1)

    def test_pa_dispatch(self):
        plan = {"n": 50, "c": 1, "model": "binomial", "lotSize": None}
        self.assertAlmostEqual(core.pa(plan, 0.02), 0.735771, places=6)
        plan["model"] = "poisson"
        self.assertAlmostEqual(core.pa(plan, 0.02), 0.735759, places=6)
        plan = {"n": 50, "c": 1, "model": "hypergeometric", "lotSize": 500}
        self.assertAlmostEqual(core.pa(plan, 0.02), 0.736503, places=6)

    def test_pa_rounds_half_up(self):
        # p*N = 2.5 gives D = 3 as in JavaScript Math.round, not 2.
        plan = {"n": 10, "c": 0, "model": "hypergeometric", "lotSize": 100}
        self.assertEqual(core.pa(plan, 0.025), core.hypergeometric_pa(100, 3, 10, 0))


class ZeroAcceptanceTests(unittest.TestCase):
    def test_fixtures(self):
        for f in FIX["zeroAcceptanceN"]:
            n = core.zero_acceptance_n(f["p"], f["confidence"], f["model"], f.get("lotSize"))
            self.assertEqual(n, f["n"])

    def test_poisson_size(self):
        self.assertEqual(core.zero_acceptance_n(0.02, 0.9, "poisson"), 116)

    def test_boundary_property(self):
        # n is the smallest size with Pa <= 1 - confidence.
        for p in (0.01, 0.03, 0.07):
            n = core.zero_acceptance_n(p, 0.95)
            self.assertLessEqual((1 - p) ** n, 0.05)
            self.assertGreater((1 - p) ** (n - 1), 0.05)

    def test_hyper_needs_lot(self):
        with self.assertRaises(RangeError):
            core.zero_acceptance_n(0.05, 0.95, "hypergeometric")

    def test_p_range(self):
        for bad in (0, 1, -0.1, 1.5):
            with self.assertRaises(RangeError):
                core.zero_acceptance_n(bad, 0.95)

    def test_confidence_range(self):
        with self.assertRaises(RangeError):
            core.zero_acceptance_n(0.05, 1)


class DesignTests(unittest.TestCase):
    def test_fixtures(self):
        for f in FIX["designPlan"]:
            d = core.design_plan(f["p1"], f["p2"], f["alpha"], f["beta"])
            self.assertEqual((d["n"], d["c"]), (f["n"], f["c"]))

    def test_plan_meets_risks(self):
        d = core.design_plan(0.01, 0.05, 0.05, 0.10)
        self.assertGreaterEqual(d["paAtP1"], 0.95)
        self.assertLessEqual(d["paAtP2"], 0.10)

    def test_none_when_no_plan(self):
        self.assertIsNone(core.design_plan(0.01, 0.02, 0.05, 0.10, "hypergeometric", 20))

    def test_p1_below_p2(self):
        with self.assertRaises(RangeError):
            core.design_plan(0.05, 0.05, 0.05, 0.10)

    def test_risk_range(self):
        with self.assertRaises(RangeError):
            core.design_plan(0.01, 0.05, 0.6, 0.10)
        with self.assertRaises(RangeError):
            core.design_plan(0.01, 0.05, 0.05, 0)


class PointsAndCurveTests(unittest.TestCase):
    plan = {"n": 50, "c": 1, "model": "binomial", "lotSize": None}

    def test_points_fixture(self):
        f = FIX["planPoints"]
        pts = core.plan_points(self.plan)
        for key in ("aql", "indifference", "ltpd"):
            self.assertAlmostEqual(pts[key], f[key], delta=f["tolerance"])

    def test_points_order(self):
        pts = core.plan_points(self.plan)
        self.assertLess(pts["aql"], pts["indifference"])
        self.assertLess(pts["indifference"], pts["ltpd"])

    def test_quality_target_range(self):
        with self.assertRaises(RangeError):
            core.quality_at_pa(self.plan, 1)

    def test_oc_curve_shape(self):
        pts = core.oc_curve(self.plan, steps=10)
        self.assertEqual(len(pts), 11)
        self.assertEqual(pts[0], {"p": 0.0, "pa": 1})
        pas = [pt["pa"] for pt in pts]
        self.assertEqual(pas, sorted(pas, reverse=True))

    def test_oc_p_max_range(self):
        with self.assertRaises(RangeError):
            core.oc_curve(self.plan, p_max=1.5)

    def test_oc_steps_range(self):
        with self.assertRaises(RangeError):
            core.oc_curve(self.plan, steps=0)

    def test_hypergeometric_curve_is_step(self):
        plan = {"n": 30, "c": 1, "model": "hypergeometric", "lotSize": 300}
        for pt in core.oc_curve(plan, steps=10):
            self.assertAlmostEqual(pt["p"] * 300, round(pt["p"] * 300), places=9)

    def test_aoq_needs_lot(self):
        with self.assertRaises(RangeError):
            core.aoq_curve(self.plan)

    def test_aoql_fixture(self):
        f = FIX["aoql"]
        r = core.aoql({"n": f["n"], "c": f["c"], "model": "binomial", "lotSize": f["lotSize"]})
        self.assertAlmostEqual(r["aoql"], f["aoql"], delta=f["tolerance"])
        self.assertAlmostEqual(r["atP"], f["atP"], delta=1e-3)

    def test_csv(self):
        csv = core.to_csv([{"p": 0.0, "pa": 1}, {"p": 0.5, "pa": 0.25}])
        self.assertEqual(csv, "p,pa\n0.000000,1.000000\n0.500000,0.250000\n")
        self.assertTrue(core.to_csv([{"p": 0.1, "aoq": 0.02}]).startswith("p,aoq\n"))


class PlanCheckTests(unittest.TestCase):
    def test_c_below_n(self):
        with self.assertRaises(RangeError):
            core.pa({"n": 5, "c": 5}, 0.1)

    def test_bad_model(self):
        with self.assertRaises(RangeError):
            core.pa({"n": 5, "c": 1, "model": "x"}, 0.1)

    def test_n_over_lot(self):
        with self.assertRaises(RangeError):
            core.pa({"n": 50, "c": 1, "lotSize": 40}, 0.1)

    def test_plan_is_object(self):
        with self.assertRaises(RangeError):
            core.pa(None, 0.1)

    def test_p_range(self):
        with self.assertRaises(RangeError):
            core.pa({"n": 5, "c": 1}, 1.1)


class JsNumberTests(unittest.TestCase):
    def test_format(self):
        cases = {0.1: "0.1", 1.0: "1", 0.000001: "0.000001", 1e-7: "1e-7", 1.5e-7: "1.5e-7",
                 1e21: "1e+21", 123456.789: "123456.789", -0.5: "-0.5", 0.0: "0", 5: "5"}
        for value, text in cases.items():
            self.assertEqual(core.jsnum(value), text)


if __name__ == "__main__":
    unittest.main()
