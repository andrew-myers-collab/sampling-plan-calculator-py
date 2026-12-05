# Sampling plan calculator (Python)

[![ci](https://github.com/andrew-myers-collab/sampling-plan-calculator-py/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/sampling-plan-calculator-py/actions/workflows/ci.yml)

Quality engineers often pick an attribute sampling plan from a printed table without seeing what protection the plan gives at the quality levels that matter. This tool calculates single sampling plans from binomial, Poisson, and hypergeometric math. It gives the sample size for an accept-on-zero (c=0) plan, a two-point plan design, the operating characteristic (OC) curve, and the AQL, indifference, and LTPD points of any plan. This is a Python port of `sampling-plan-calculator` (JavaScript). It uses the standard library only.

## Quick start

```
python -m samplingplan demo
python -m unittest discover -s tests -t .
python -m samplingplan design --p1 0.01 --p2 0.05
```

Commands (same names and options as the original):

```
python -m samplingplan c0 --p 0.05 --confidence 0.95 [--model binomial|poisson|hypergeometric] [--lot N]
python -m samplingplan design --p1 0.01 --p2 0.05 [--alpha 0.05] [--beta 0.10] [--model ...] [--lot N]
python -m samplingplan oc --n 50 --c 1 [--model ...] [--lot N] [--steps 50] [--csv]
python -m samplingplan points --n 50 --c 1 [--alpha 0.05] [--beta 0.10] [--model ...] [--lot N]
python -m samplingplan demo
```

Add `--json` to print JSON. Exit codes: 0 success, 1 `design` found no plan within `nMax` (10000) and `cMax` (50), 2 bad or missing argument. `demo` exits 0. Python 3.12 or later.

## Sample output

`python -m samplingplan demo` (first lines and the plan points):

```
c=0 sample size n (binomial)
   p \ C     0.9    0.95    0.99
    0.01     230     299     459
   0.025      91     119     182
    0.05      45      59      90
     0.1      22      29      44

Designed plan for p1 0.01, p2 0.05, alpha 0.05, beta 0.10
n = 132, c = 3
Pa at p1 = 0.955747
Pa at p2 = 0.099228
...
AQL point (Pa 0.95)    0.010416
Indifference (Pa 0.50) 0.027748
LTPD point (Pa 0.10)   0.049910
```

`python -m samplingplan points --n 50 --c 1 --json`:

```
{"plan":{"n":50,"c":1,"model":"binomial","lotSize":null},"alpha":0.05,"beta":0.1,"aql":0.007154,"indifference":0.03334,"ltpd":0.075581}
```

## Formulas

The formulas are the same as in the original. Values are rounded to 6 decimals only at print time.

1. `log_choose(n, k)` is the sum of `ln((n - k + i) / i)` for i = 1..k, with `k = min(k, n - k)`.
2. Binomial Pa is the sum of `exp(log_choose(n,i) + i ln p + (n-i) ln(1-p))` for i = 0..c. p = 0 gives 1. p = 1 gives 0.
3. Poisson Pa uses `m = n p` and terms built by `t_i = t_(i-1) m / i`.
4. Hypergeometric Pa sums over i from `max(0, n-(N-D))` to `min(c, D)`. For a fraction p, `D = round(p N)`, with halves rounded up. In design, `D2 = max(1, floor(p2 N))` and `D1 = ceil(p1 N)`.
5. c=0 size, binomial: `ceil(ln(1 - confidence) / ln(1 - p))`, then a step of one if float error breaks the boundary. Hypergeometric: the smallest n with the running product at or below `1 - confidence`.
6. Two-point design: for c = 0..cMax, the smallest n in (c, nMax] with `Pa(p2) <= beta`. The plan is accepted when `Pa(p1) >= 1 - alpha`. If no c works, there is no plan (exit 1).
7. Quality at a given Pa: bisection on p, 100 steps. The hypergeometric model uses the smallest integer D.
8. OC curve: `pMax` is 2 x the LTPD point, rounded up to 0.01, at most 1.
9. AOQ and AOQL: `AOQ(p) = Pa(p) p (N - n) / N`. AOQL is the maximum on a 1000-step grid.

## Design notes

- `samplingplan/core.py` holds the math as plain functions. Argument errors raise `RangeError` (a `ValueError`). `samplingplan/cli.py` holds argument parsing, text and JSON output, and the demo.
- The port must print the same text as the original. Two helpers make this exact. `jsnum` formats numbers like JavaScript (`1` not `1.0`, `1e-7` not `1e-07`). `_round_half_up` replaces Python `round`, which rounds halves to even.
- Output uses LF line ends on every platform.
- The original has no rule IDs, so this port has none. Validation messages use the same text as the original.
- Golden files in `golden/` come from running the original CLI on synthetic arguments. See `golden/README.md`.
- Tests: 93 tests in `tests/` (one golden test per case, formula and validation tests, exit-code tests, a demo test).

## Differences from the original

- Not ported: `index.html` (offline page), `src/page.js` (page wiring), `src/svg.js` and the SVG chart that the demo writes to `out/oc.svg`. The demo prints the same text lines and does not write a file.
- `demo` is a command of the CLI (`python -m samplingplan demo`). The original has a separate `demo.js` file.
- The usage line for an unknown command names this program, not `node cli.js`, and also lists `demo`.
- The numeric options accept decimal and exponent notation. The original also accepts hexadecimal, octal, and binary text such as `0x10`. This port rejects these with exit 2.
- The Python module functions take keyword arguments, not an options object. `aoql` and `aoq_curve` exist in the module but, as in the original, have no CLI command (`oc` prints AOQ when `--lot` is given).

## Limits

- Out of scope, as in the original: any standard table, double, multiple, and sequential plans, variables plans, average total inspection (ATI), skip-lot, Bayesian methods, and any network call.
- The hypergeometric curve uses whole defective counts, so the curve is a step function of p.
- The Poisson model is an approximation.
- A `design` search that finds no plan within `nMax` and `cMax` can take minutes in Python (the JavaScript original is faster).
- Results can differ from the original in the last binary digit of a float. Printed values at 6 decimals matched in all golden cases.

## Why there are no standard tables

This tool does not contain tables, code letters, AQL-indexed plans, or switching rules from ISO 2859-1, ANSI/ASQ Z1.4, or any other standard. It calculates each number from the formulas above, so you can see the protection a plan gives. Standard tables are the work of their publishers. The tool does not say a plan is compliant or approved. It shows risk numbers only.

## References

- ISO 2859-1:2026, Sampling procedures for inspection by attributes, Part 1. Terms only. No tables used.
- ANSI/ASQ Z1.4-2003 (R2018). Named only to say this tool does not reproduce it.
- ISO 3534-2:2006, Statistics, Vocabulary and symbols, Part 2: Applied statistics.
- NIST/SEMATECH e-Handbook of Statistical Methods, section 6.2 (lot acceptance sampling).

All data is synthetic. This tool calculates numbers; a qualified person selects and justifies a sampling plan.

## License

MIT. See `LICENSE`.
