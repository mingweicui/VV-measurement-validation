#!/usr/bin/env python3
"""Achieved power of every equivalence test, against the bound that test was run at.

PURPOSE
    A passed equivalence test carries no information unless it could have failed. This script
    computes the achieved power of each test in the characterization against its own pre-specified
    bound, so that every reported equivalence verdict is accompanied by the capability behind it.

    Two families of test are covered:
      * paired TOST, twelve tests (analysis/paired_tost.csv) — C1 against the spacing, platform and
        re-entry subsets, per primitive, each differenced against that target's own C1 baseline;
      * two-independent-sample Welch TOST, one test (analysis/obliquity_tost_summary.csv) — the
        axis-aligned versus strongly oblique partition of the distance targets.

WHAT POWER MEANS HERE
    TOST rejects H01: mu <= -Delta and H02: mu >= +Delta, each at alpha. Under a true difference of
    zero the two rejections hold together exactly when the observed difference falls inside
    (-Delta + t_crit*SE, Delta - t_crit*SE), so

        power = T_nu(Delta/SE - t_crit) - T_nu(-Delta/SE + t_crit)

    with T_nu the central t distribution function. Power is therefore governed by the ratio of the
    bound to the standard error, not by the sample size on its own: a small sample measured tightly
    can be well powered, and a large one measured loosely need not be.

TWO ROUTES, AND WHY THE AGREEMENT IS ASSERTED AND NOT REPORTED
    The closed form above treats SE as known. simulate_power() re-derives the same quantity by
    simulation, drawing samples under a true difference of zero with the observed dispersion and
    running the test as it was actually run, so the standard deviation is re-estimated each draw.
    The two routes are cross-checked by assertion below. That agreement is a property of this code,
    not a property of the measurement, so it is asserted here rather than emitted as a result; the
    reported quantity is the power itself.

OUTPUT
    analysis/achieved_power.csv   one row per test
    stdout                       the same, plus the cross-route check

Run: python achieved_power.py
"""
from __future__ import annotations
import csv
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
SPH = os.path.abspath(os.path.join(HERE, ".."))
ALPHA = 0.05
TRIALS = 200_000
SEED = 20260730


# ----------------------------------------------------------------- analytic route
def power_paired(sd: float, n: int, delta: float, alpha: float = ALPHA) -> float:
    """Achieved power of a paired TOST at a true difference of zero."""
    se = sd / np.sqrt(n)
    nu = n - 1
    t_crit = stats.t.ppf(1 - alpha, nu)
    r = delta / se
    return float(stats.t.cdf(r - t_crit, nu) - stats.t.cdf(-r + t_crit, nu))


def welch_se_df(s1: float, n1: int, s2: float, n2: int) -> tuple[float, float]:
    v1, v2 = s1 ** 2 / n1, s2 ** 2 / n2
    se = np.sqrt(v1 + v2)
    nu = (v1 + v2) ** 2 / (v1 ** 2 / (n1 - 1) + v2 ** 2 / (n2 - 1))
    return float(se), float(nu)


def power_welch(s1: float, n1: int, s2: float, n2: int, delta: float,
                alpha: float = ALPHA) -> float:
    se, nu = welch_se_df(s1, n1, s2, n2)
    t_crit = stats.t.ppf(1 - alpha, nu)
    r = delta / se
    return float(stats.t.cdf(r - t_crit, nu) - stats.t.cdf(-r + t_crit, nu))


# ----------------------------------------------------------------- simulation route
def simulate_power_paired(sd: float, n: int, delta: float, rng, alpha: float = ALPHA,
                          trials: int = TRIALS) -> float:
    """Draw paired differences under a true difference of zero and run the TOST as run."""
    x = rng.normal(0.0, sd, size=(trials, n))
    d = x.mean(1)
    s = x.std(1, ddof=1)
    se = s / np.sqrt(n)
    t_crit = stats.t.ppf(1 - alpha, n - 1)
    reject = ((d + delta) / se > t_crit) & ((d - delta) / se < -t_crit)
    return float(reject.mean())


def simulate_power_welch(s1: float, n1: int, s2: float, n2: int, delta: float, rng,
                         alpha: float = ALPHA, trials: int = TRIALS) -> float:
    a = rng.normal(0.0, s1, size=(trials, n1))
    b = rng.normal(0.0, s2, size=(trials, n2))
    d = a.mean(1) - b.mean(1)
    va, vb = a.var(1, ddof=1) / n1, b.var(1, ddof=1) / n2
    se = np.sqrt(va + vb)
    nu = (va + vb) ** 2 / (va ** 2 / (n1 - 1) + vb ** 2 / (n2 - 1))
    t_crit = stats.t.ppf(1 - alpha, nu)
    reject = ((d + delta) / se > t_crit) & ((d - delta) / se < -t_crit)
    return float(reject.mean())


def main() -> None:
    rng = np.random.default_rng(SEED)
    rows = []

    paired = pd.read_csv(os.path.join(SPH, "analysis/paired_tost.csv"))
    for _, r in paired.iterrows():
        sd, n, delta = float(r["sd"]), int(r["n"]), float(r["margin"])
        se = sd / np.sqrt(n)
        rows.append(dict(
            test=f"paired {r['comparison']}", primitive=r["type"], form="paired TOST",
            n=n, sd=round(sd, 4), se=round(se, 4), bound=round(delta, 4),
            bound_over_se=round(delta / se, 2), df=n - 1,
            power_analytic=round(power_paired(sd, n, delta), 4),
            power_simulated=round(simulate_power_paired(sd, n, delta, rng), 4)))

    ob = pd.read_csv(os.path.join(SPH, "analysis/obliquity_tost_summary.csv")).iloc[0]
    s1, n1 = float(ob["sd_axis_aligned"]), int(ob["n_axis_aligned"])
    s2, n2 = float(ob["sd_strongly_oblique"]), int(ob["n_strongly_oblique"])
    delta = float(ob["margin_voxel"])
    se, nu = welch_se_df(s1, n1, s2, n2)
    rows.append(dict(
        test="obliquity axis-aligned vs strongly oblique", primitive="distance",
        form="two-sample Welch TOST", n=n1 + n2, sd=round(np.sqrt((s1 ** 2 + s2 ** 2) / 2), 4),
        se=round(se, 4), bound=round(delta, 4), bound_over_se=round(delta / se, 2),
        df=round(nu, 1),
        power_analytic=round(power_welch(s1, n1, s2, n2, delta), 4),
        power_simulated=round(simulate_power_welch(s1, n1, s2, n2, delta, rng), 4)))

    # cross-route check: a property of this code, asserted rather than emitted as a result
    worst = max(abs(r["power_analytic"] - r["power_simulated"]) for r in rows)
    assert worst < 0.05, f"analytic and simulated power disagree by {worst:.3f}"
    print(f"[cross-route check] analytic vs simulated power agree to {worst:.4f} over {len(rows)} tests")

    out = os.path.join(SPH, "analysis/achieved_power.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"{'test':<44}{'prim':<11}{'n':>4}{'SE':>8}{'bound':>8}{'b/SE':>7}{'df':>6}{'analytic':>10}{'sim':>8}")
    for r in rows:
        print(f"{r['test'][:43]:<44}{r['primitive']:<11}{r['n']:>4}{r['se']:>8.4f}{r['bound']:>8.3f}"
              f"{r['bound_over_se']:>7.1f}{float(r['df']):>6.1f}{r['power_analytic']:>10.4f}"
              f"{r['power_simulated']:>8.4f}")
    lo = min(r["power_analytic"] for r in rows)
    print(f"lowest achieved power across all tests: {lo:.4f}")
    print(f"wrote {os.path.relpath(out, SPH)}")


if __name__ == "__main__":
    sys.exit(main())
