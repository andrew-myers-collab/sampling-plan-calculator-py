"""Attribute sampling math. Pure functions. Values are never rounded here."""
import math
from decimal import Decimal

MODELS = ("binomial", "poisson", "hypergeometric")


class RangeError(ValueError):
    """An argument is outside its allowed range."""


def jsnum(x):
    """Format a number like JavaScript does, so messages and JSON match the original."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if x != x:
        return "NaN"
    if x in (math.inf, -math.inf):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    d = Decimal(repr(abs(x)))
    digits = "".join(str(i) for i in d.as_tuple().digits).rstrip("0")
    exp = d.as_tuple().exponent + (len("".join(str(i) for i in d.as_tuple().digits)) - len(digits))
    k = len(digits)
    n = k + exp
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        body = digits[0] + ("." + digits[1:] if k > 1 else "")
        body += "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + body


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_int(x):
    return _is_num(x) and float(x).is_integer()


def _need_int(name, x, minimum):
    if not _is_int(x) or x < minimum:
        raise RangeError(f"{name} must be an integer >= {minimum}, got {_show(x)}")


def _show(x):
    return jsnum(x) if _is_num(x) else str(x)


def _need_open01(name, x):
    if not (_is_num(x) and 0 < x < 1):
        raise RangeError(f"{name} must be in (0, 1), got {_show(x)}")


def _need_closed01(name, x):
    if not (_is_num(x) and 0 <= x <= 1):
        raise RangeError(f"{name} must be in [0, 1], got {_show(x)}")


def _need_risk(name, x):
    if not (_is_num(x) and 0 < x <= 0.5):
        raise RangeError(f"{name} must be in (0, 0.5], got {_show(x)}")


def _need_model(model):
    if model not in MODELS:
        raise RangeError(f"model must be one of {', '.join(MODELS)}, got {model}")


def _need_lot(model, lot_size):
    if lot_size is None:
        if model == "hypergeometric":
            raise RangeError("lotSize is required for the hypergeometric model")
        return
    _need_int("lotSize", lot_size, 2)


def _check_plan(plan):
    if not isinstance(plan, dict):
        raise RangeError("plan must be an object")
    model = plan.get("model", "binomial")
    _need_model(model)
    _need_int("n", plan.get("n"), 1)
    _need_int("c", plan.get("c"), 0)
    if plan["c"] >= plan["n"]:
        raise RangeError(f"c must be less than n, got c={_show(plan['c'])}, n={_show(plan['n'])}")
    lot = plan.get("lotSize")
    _need_lot(model, lot)
    if lot is not None and plan["n"] > lot:
        raise RangeError(f"n must not exceed lotSize, got n={_show(plan['n'])}, lotSize={_show(lot)}")
    return model


def _round_half_up(x):
    # JavaScript Math.round rounds halves up. Python round() does not.
    return math.floor(x + 0.5)


# ---- probability of acceptance ----
def log_choose(n, k):
    _need_int("n", n, 0)
    _need_int("k", k, 0)
    if k > n:
        raise RangeError(f"k must not exceed n, got k={_show(k)}, n={_show(n)}")
    n, k = int(n), int(k)
    k = min(k, n - k)
    return sum(math.log((n - k + i) / i) for i in range(1, k + 1))


def _need_nc(n, c):
    _need_int("n", n, 1)
    _need_int("c", c, 0)
    if c >= n:
        raise RangeError(f"c must be less than n, got c={_show(c)}, n={_show(n)}")


def binomial_pa(n, c, p):
    _need_nc(n, c)
    _need_closed01("p", p)
    if p == 0:
        return 1
    if p == 1:
        return 0
    lp, lq = math.log(p), math.log1p(-p)
    s = sum(math.exp(log_choose(n, i) + i * lp + (n - i) * lq) for i in range(int(c) + 1))
    return min(1, s)


def poisson_pa(n, c, p):
    _need_nc(n, c)
    _need_closed01("p", p)
    m = n * p
    t = math.exp(-m)
    s = t
    for i in range(1, int(c) + 1):
        t = t * m / i
        s += t
    return min(1, s)


def hypergeometric_pa(lot, d, n, c):
    _need_int("N", lot, 2)
    _need_int("D", d, 0)
    if d > lot:
        raise RangeError(f"D must not exceed N, got D={_show(d)}, N={_show(lot)}")
    _need_int("n", n, 1)
    if n > lot:
        raise RangeError(f"n must not exceed N, got n={_show(n)}, N={_show(lot)}")
    _need_int("c", c, 0)
    if c >= n:
        raise RangeError(f"c must be less than n, got c={_show(c)}, n={_show(n)}")
    lo = max(0, n - (lot - d))
    hi = min(c, d)
    l_tot = log_choose(lot, n)
    s = sum(math.exp(log_choose(d, i) + log_choose(lot - d, n - i) - l_tot)
            for i in range(int(lo), int(hi) + 1))
    return min(1, s)


def pa(plan, p):
    model = _check_plan(plan)
    _need_closed01("p", p)
    if model == "binomial":
        return binomial_pa(plan["n"], plan["c"], p)
    if model == "poisson":
        return poisson_pa(plan["n"], plan["c"], p)
    lot = plan["lotSize"]
    return hypergeometric_pa(lot, _round_half_up(p * lot), plan["n"], plan["c"])


# ---- c = 0 sample size ----
def zero_acceptance_n(p, confidence, model="binomial", lot_size=None):
    _need_model(model)
    _need_open01("p", p)
    _need_open01("confidence", confidence)
    _need_lot(model, lot_size)
    target = 1 - confidence

    if model == "hypergeometric":
        lot = int(lot_size)
        d = max(1, math.floor(p * lot))
        prod = 1.0
        for n in range(1, lot + 1):
            prod *= (lot - d - (n - 1)) / (lot - (n - 1))
            if prod <= target:
                return n
        return lot

    # Binomial and Poisson both have a closed form for c = 0.
    if model == "binomial":
        def pa_zero(n):
            return math.exp(n * math.log1p(-p))
        n = math.ceil(math.log(target) / math.log1p(-p))
    else:
        def pa_zero(n):
            return math.exp(-n * p)
        n = math.ceil(-math.log(target) / p)
    n = max(1, n)
    # Fix float error at the boundary.
    while n > 1 and pa_zero(n - 1) <= target:
        n -= 1
    while pa_zero(n) > target:
        n += 1
    return n


# ---- quality level at a given Pa ----
def quality_at_pa(plan, target):
    model = _check_plan(plan)
    _need_open01("target", target)
    if model == "hypergeometric":
        lot = int(plan["lotSize"])
        lo, hi = 0, lot
        # Smallest D with Pa <= target. Pa(D = N) is 0 because c < n.
        while lo < hi:
            mid = (lo + hi) // 2
            if hypergeometric_pa(lot, mid, plan["n"], plan["c"]) <= target:
                hi = mid
            else:
                lo = mid + 1
        return lo / lot
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if pa(plan, mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def plan_points(plan, alpha=0.05, beta=0.10):
    _need_risk("alpha", alpha)
    _need_risk("beta", beta)
    return {
        "aql": quality_at_pa(plan, 1 - alpha),
        "indifference": quality_at_pa(plan, 0.5),
        "ltpd": quality_at_pa(plan, beta),
    }


# ---- two-point design ----
def design_plan(p1, p2, alpha, beta, model="binomial", lot_size=None, n_max=10000, c_max=50):
    _need_model(model)
    _need_open01("p1", p1)
    _need_open01("p2", p2)
    if not p1 < p2:
        raise RangeError(f"p1 must be less than p2, got p1={_show(p1)}, p2={_show(p2)}")
    _need_risk("alpha", alpha)
    _need_risk("beta", beta)
    _need_lot(model, lot_size)
    _need_int("nMax", n_max, 1)
    _need_int("cMax", c_max, 0)

    if model == "hypergeometric":
        lot = int(lot_size)
        d2 = max(1, math.floor(p2 * lot))
        d1 = min(lot, math.ceil(p1 * lot))

        def pa_at(n, c, which):
            return hypergeometric_pa(lot, d1 if which == 1 else d2, n, c)
    else:
        fn = binomial_pa if model == "binomial" else poisson_pa

        def pa_at(n, c, which):
            return fn(n, c, p1 if which == 1 else p2)

    top = int(n_max) if lot_size is None else min(int(n_max), int(lot_size))
    for c in range(int(c_max) + 1):
        for n in range(c + 1, top + 1):
            pa2 = pa_at(n, c, 2)
            if pa2 <= beta:
                pa1 = pa_at(n, c, 1)
                if pa1 >= 1 - alpha:
                    return {"n": n, "c": c, "paAtP1": pa1, "paAtP2": pa2}
                break  # Larger n only lowers Pa(p1). Try the next c.
    return None


# ---- curves ----
def oc_curve(plan, steps=50, p_max=None):
    model = _check_plan(plan)
    _need_int("steps", steps, 1)
    steps = int(steps)
    if p_max is None:
        ltpd = quality_at_pa(plan, 0.10)
        p_max = min(1, math.ceil(2 * ltpd * 100 - 1e-9) / 100)
    if not (_is_num(p_max) and 0 < p_max <= 1):
        raise RangeError(f"pMax must be in (0, 1], got {_show(p_max)}")
    out = []
    for i in range(steps + 1):
        p = p_max * i / steps
        if model == "hypergeometric":
            lot = int(plan["lotSize"])
            d = _round_half_up(p * lot)
            p = d / lot
            out.append({"p": p, "pa": hypergeometric_pa(lot, d, plan["n"], plan["c"])})
        else:
            out.append({"p": p, "pa": pa(plan, p)})
    return out


def _need_lot_for_aoq(plan):
    if plan.get("lotSize") is None:
        raise RangeError("lotSize is required for AOQ")


def aoq_curve(plan, steps=50, p_max=None):
    _check_plan(plan)
    _need_lot_for_aoq(plan)
    lot = plan["lotSize"]
    return [{"p": pt["p"], "aoq": pt["pa"] * pt["p"] * (lot - plan["n"]) / lot}
            for pt in oc_curve(plan, steps, p_max)]


def aoql(plan):
    _check_plan(plan)
    _need_lot_for_aoq(plan)
    lot = plan["lotSize"]
    p_max = min(1, 3 * quality_at_pa(plan, 0.10))
    best, at_p = -1, 0
    for i in range(1, 1001):
        p = p_max * i / 1000
        v = pa(plan, p) * p * (lot - plan["n"]) / lot
        if v > best:
            best, at_p = v, p
    return {"aoql": best, "atP": at_p}


# ---- CSV ----
def to_csv(points):
    key = "aoq" if points and "aoq" in points[0] else "pa"
    return f"p,{key}\n" + "".join(f"{pt['p']:.6f},{pt[key]:.6f}\n" for pt in points)
