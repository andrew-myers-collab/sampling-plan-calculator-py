"""Command line interface. Exit 0 ok, 1 no plan found, 2 bad or missing argument."""
import json
import math
import sys

from . import core
from .core import RangeError, jsnum

SPECS = {
    "c0": {"req": ["p", "confidence"], "opt": ["model", "lot"], "flags": []},
    "design": {"req": ["p1", "p2"], "opt": ["alpha", "beta", "model", "lot"], "flags": []},
    "oc": {"req": ["n", "c"], "opt": ["model", "lot", "steps"], "flags": ["csv"]},
    "points": {"req": ["n", "c"], "opt": ["alpha", "beta", "model", "lot"], "flags": []},
}
INT_ARGS = ("n", "c", "lot", "steps")
USAGE = "usage: python -m samplingplan <c0|design|oc|points|demo> [options] [--json]"


class UsageError(Exception):
    pass


def r6(x):
    return float(f"{x:.6f}")


def dumps(obj):
    """Write JSON like JavaScript JSON.stringify: no spaces, JavaScript number format."""
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, (int, float)):
        return jsnum(obj)
    if isinstance(obj, str):
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, list):
        return "[" + ",".join(dumps(v) for v in obj) + "]"
    return "{" + ",".join(json.dumps(k) + ":" + dumps(v) for k, v in obj.items()) + "}"


def to_number(text):
    """Parse a number like JavaScript Number(); return None when it is not a finite number."""
    if text.strip() == "" or "_" in text:
        return None
    try:
        v = float(text)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def parse_args(command, argv):
    spec = SPECS[command]
    out = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if not a.startswith("--"):
            raise UsageError("unexpected argument: " + a)
        name = a[2:]
        if name == "json" or name in spec["flags"]:
            out[name] = True
            i += 1
            continue
        if name not in spec["req"] and name not in spec["opt"]:
            raise UsageError("unknown option: " + a)
        if i + 1 >= len(argv):
            raise UsageError("missing value for " + a)
        out[name] = argv[i + 1]
        i += 2
    for name in spec["req"]:
        if name not in out:
            raise UsageError("missing required option --" + name)
    for name in list(out):
        if name == "model" or out[name] is True:
            continue
        v = to_number(out[name])
        if v is None:
            raise UsageError(f"--{name} must be a number, got {out[name]}")
        if name in INT_ARGS and not v.is_integer():
            raise UsageError(f"--{name} must be an integer, got {out[name]}")
        # Keep whole numbers as int so output matches the JavaScript original.
        out[name] = int(v) if v.is_integer() else v
    return out


def table(rows):
    widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(str(v).rjust(widths[i]) for i, v in enumerate(r)) for r in rows)


def run(command, a, log):
    model = a.get("model", "binomial") or "binomial"
    lot = a.get("lot")
    if command == "c0":
        n = core.zero_acceptance_n(a["p"], a["confidence"], model, lot)
        if a.get("json"):
            log(dumps({"p": a["p"], "confidence": a["confidence"], "model": model, "lotSize": lot, "n": n}))
        else:
            log(f"c=0 sample size n = {n} (p {jsnum(a['p'])}, confidence {jsnum(a['confidence'])}, {model})")
        return 0
    if command == "design":
        alpha = a.get("alpha", 0.05)
        beta = a.get("beta", 0.10)
        d = core.design_plan(a["p1"], a["p2"], alpha, beta, model, lot)
        if d is None:
            sys.stderr.write("no plan found within nMax and cMax\n")
            return 1
        if a.get("json"):
            log(dumps({
                "plan": {"n": d["n"], "c": d["c"], "model": model, "lotSize": lot},
                "p1": a["p1"], "p2": a["p2"], "alpha": alpha, "beta": beta,
                "paAtP1": r6(d["paAtP1"]), "paAtP2": r6(d["paAtP2"]),
            }))
        else:
            log(f"plan n = {d['n']}, c = {d['c']} ({model})")
            log(f"Pa at p1 {jsnum(a['p1'])} = {d['paAtP1']:.6f} (needs >= {jsnum(1 - alpha)})")
            log(f"Pa at p2 {jsnum(a['p2'])} = {d['paAtP2']:.6f} (needs <= {jsnum(beta)})")
        return 0
    plan = {"n": a["n"], "c": a["c"], "model": model, "lotSize": lot}
    if command == "oc":
        kw = {"steps": a["steps"]} if "steps" in a else {}
        pts = core.oc_curve(plan, **kw)
        if a.get("csv"):
            sys.stdout.write(core.to_csv(pts))
            return 0
        aoq = None if lot is None else core.aoq_curve(plan, **kw)
        if a.get("json"):
            rows = []
            for i, pt in enumerate(pts):
                row = {"p": r6(pt["p"]), "pa": r6(pt["pa"])}
                if aoq:
                    row["aoq"] = r6(aoq[i]["aoq"])
                rows.append(row)
            log(dumps({"plan": plan, "points": rows}))
        else:
            rows = [["p", "pa", "aoq"] if aoq else ["p", "pa"]]
            for i, pt in enumerate(pts):
                row = [f"{pt['p']:.6f}", f"{pt['pa']:.6f}"]
                if aoq:
                    row.append(f"{aoq[i]['aoq']:.6f}")
                rows.append(row)
            log(table(rows))
        return 0
    # points
    alpha = a.get("alpha", 0.05)
    beta = a.get("beta", 0.10)
    pt = core.plan_points(plan, alpha, beta)
    if a.get("json"):
        log(dumps({"plan": plan, "alpha": alpha, "beta": beta, "aql": r6(pt["aql"]),
                   "indifference": r6(pt["indifference"]), "ltpd": r6(pt["ltpd"])}))
    else:
        log(f"AQL point (Pa {jsnum(1 - alpha)})   {pt['aql']:.6f}")
        log("Indifference (Pa 0.5)   " + f"{pt['indifference']:.6f}")
        log(f"LTPD point (Pa {jsnum(beta)})  {pt['ltpd']:.6f}")
    return 0


def demo(log):
    """Print example tables. Same lines as the demo of the original, without the SVG file."""
    log("c=0 sample size n (binomial)")
    confs = [0.90, 0.95, 0.99]
    log("".join(str(s).rjust(8) for s in ["p \\ C"] + [jsnum(c) for c in confs]))
    for p in (0.01, 0.025, 0.05, 0.10):
        row = [jsnum(p)] + [core.zero_acceptance_n(p, c) for c in confs]
        log("".join(str(s).rjust(8) for s in row))

    d = core.design_plan(0.01, 0.05, 0.05, 0.10, "binomial")
    log("\nDesigned plan for p1 0.01, p2 0.05, alpha 0.05, beta 0.10")
    log(f"n = {d['n']}, c = {d['c']}")
    log(f"Pa at p1 = {d['paAtP1']:.6f}")
    log(f"Pa at p2 = {d['paAtP2']:.6f}")

    plan = {"n": d["n"], "c": d["c"], "model": "binomial", "lotSize": None}
    log("\nOC curve (11 points)")
    log("       p        Pa")
    for pt in core.oc_curve(plan, steps=10):
        log(f"{pt['p']:.6f}  {pt['pa']:.6f}")

    pts = core.plan_points(plan)
    log("\nPlan points")
    log(f"AQL point (Pa 0.95)    {pts['aql']:.6f}")
    log(f"Indifference (Pa 0.50) {pts['indifference']:.6f}")
    log(f"LTPD point (Pa 0.10)   {pts['ltpd']:.6f}")
    return 0


def main(argv):
    # Write LF on every platform so output equals the original.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(newline="\n")
    command = argv[0] if argv else None
    log = lambda s: sys.stdout.write(s + "\n")  # noqa: E731
    if command == "demo":
        return demo(log)
    if command not in SPECS:
        sys.stderr.write(USAGE + "\n")
        return 2
    try:
        return run(command, parse_args(command, argv[1:]), log)
    except (UsageError, RangeError) as e:
        sys.stderr.write(f"error: {e}\n")
        return 2
