#!/usr/bin/env python3
"""Measurement error against its permissible limit.

PURPOSE
    The characterization declares a permissible limit Delta for each measured object: one voxel-scale
    parameter propagated through the object's geometry (distance = delta; path = delta*sqrt(N-1);
    perimeter = delta*sqrt(N); angle = sqrt(2)*delta/L_min), frozen before acquisition. This script
    verifies containment: it refers every error to the limit computed for its own target, so E/Delta
    is dimensionless, and reports the two-sided statistical tolerance limit L covering a proportion
    p of measurements with confidence gamma. L/Delta below 1 means the declared limit contains that
    proportion of measurements at that confidence.

WHY E/Delta AND NOT E
    Delta varies per target for the cumulative primitives (it carries the segment count N), so a
    single absolute limit is not comparable across a primitive's targets. Normalizing by each
    target's own Delta makes one number per primitive, and matches the single-parameter propagation
    the limit is built from. Where Delta is single-valued (distance 0.866 mm, angle 1.754 deg) the
    absolute limit is recovered as L/Delta * Delta.

NON-INDEPENDENCE
    The three repetitions of one target are not independent. sigma is therefore the total standard
    deviation of a one-way random-effects decomposition, sigma^2 = sigma_b^2 + sigma_w^2, estimated
    from the between- and within-target mean squares, and its degrees of freedom follow the
    Welch-Satterthwaite combination of those mean squares. The tolerance factor consequently widens
    as the number of targets falls, which is what carries the smaller cumulative-primitive samples.

TOLERANCE FACTOR
    Two-sided normal tolerance limits of the form mean +/- k*sigma, with k computable from the normal
    and chi-square quantiles alone (Howe 1969, JASA 64:610-620):
        k = z_((1+p)/2) * sqrt( (1 + 1/n) * nu / chi2_(1-gamma, nu) )
    check_tolerance_factor() below is a self-test, not a reported result: it asserts that this
    implementation reproduces the published two-sided 95/95 factor at n = 30 and attains its nominal
    coverage-confidence by simulation. Implementation correctness belongs in the code; the reported
    quantities are the containment statistics.

NORMALITY
    The tolerance limit assumes E/Delta is normal. Shapiro-Wilk is run per primitive and reported;
    a non-parametric two-sided 95/95 interval would need n >= 93, which only the distance primitive
    reaches, so the parametric route is the available one and its premise is tested rather than
    assumed.

OUTPUT
    analysis/permissible_limit.csv   one row per primitive
    stdout                          the same, plus the self-test result

Run: python permissible_limit.py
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

PRIMITIVES = ["distance", "angle", "path", "perimeter"]
CONDITION = "C1"          # the primary condition; the limit is declared for every condition
P_COVER = 0.95
GAMMA_CONF = 0.95


def howe_factor(n: int, nu: float, p: float = P_COVER, gamma: float = GAMMA_CONF) -> float:
    """Two-sided normal tolerance factor from normal and chi-square quantiles alone."""
    z = stats.norm.ppf((1.0 + p) / 2.0)
    return float(z * np.sqrt((1.0 + 1.0 / n) * nu / stats.chi2.ppf(1.0 - gamma, nu)))


def check_tolerance_factor(seed: int = 20260730, trials: int = 40000) -> None:
    """Self-test of the factor. Raises AssertionError if the implementation is wrong."""
    # (a) published two-sided 95/95 benchmark at n = 30 (exact 2.5549; the approximation 2.549)
    k30 = howe_factor(30, 29)
    assert abs(k30 - 2.549) < 2e-3, f"n=30 factor {k30:.4f} departs from the published 2.549"
    # (b) nominal coverage-confidence under the iid normal model the factor is derived for
    rng = np.random.default_rng(seed)
    for n in (45, 120):
        x = rng.standard_normal((trials, n))
        k = howe_factor(n, n - 1)
        m, s = x.mean(1), x.std(1, ddof=1)
        covered = stats.norm.cdf(m + k * s) - stats.norm.cdf(m - k * s)
        attained = float((covered >= P_COVER).mean())
        assert abs(attained - GAMMA_CONF) < 0.01, f"n={n}: attained {attained:.3f} vs {GAMMA_CONF}"
    print(f"[self-test] factor reproduces the published n=30 value ({k30:.4f}) "
          f"and attains nominal coverage-confidence")


def containment(df: pd.DataFrame, primitive: str) -> dict:
    s = df[(df["type"] == primitive) & (df["condition"] == CONDITION)].copy()
    s["z"] = s["error"] / s["tost_margin"]                 # error referred to its own limit
    grp = s.groupby(["dataset_id", "variant"])["z"]
    ni = grp.count()
    a, n = len(ni), len(s)
    grand = s["z"].mean()
    n0 = ni.mean()
    ms_between = (ni * (grp.mean() - grand) ** 2).sum() / (a - 1)
    ms_within = ((ni - 1) * grp.var(ddof=1)).sum() / (n - a)
    var_b = max(0.0, (ms_between - ms_within) / n0)
    sigma = float(np.sqrt(var_b + ms_within))
    c_b, c_w = 1.0 / n0, 1.0 - 1.0 / n0                    # Welch-Satterthwaite on the two MS
    nu = float((c_b * ms_between + c_w * ms_within) ** 2 /
               ((c_b * ms_between) ** 2 / (a - 1) + (c_w * ms_within) ** 2 / (n - a)))
    k = howe_factor(n, nu)
    limit = abs(grand) + k * sigma
    shapiro_w, shapiro_p = stats.shapiro(s["z"])
    # every formal measurement of this primitive, all conditions, against its own limit
    allc = df[df["type"] == primitive]
    outside = int((allc["error"].abs() > allc["tost_margin"]).sum())
    return dict(primitive=primitive, n=n, targets=a, nu=round(nu, 1),
                mean_E_over_delta=round(float(grand), 4), sigma_E_over_delta=round(sigma, 4),
                k=round(k, 3), L_over_delta=round(limit, 4),
                shapiro_W=round(float(shapiro_w), 4), shapiro_p=round(float(shapiro_p), 4),
                outside_delta=outside, measurements_all_conditions=len(allc))


def main() -> None:
    check_tolerance_factor()
    df = pd.read_csv(os.path.join(SPH, "analysis/consistency_results.csv"))
    rows = [containment(df, t) for t in PRIMITIVES]
    out = os.path.join(SPH, "analysis/permissible_limit.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    hdr = f"{'primitive':<11}{'n':>4}{'targets':>8}{'nu':>7}{'mean':>8}{'sigma':>8}{'k':>7}{'L/D':>8}{'W':>8}{'p':>7}{'outside':>10}"
    print(hdr)
    for r in rows:
        print(f"{r['primitive']:<11}{r['n']:>4}{r['targets']:>8}{r['nu']:>7.1f}"
              f"{r['mean_E_over_delta']:>+8.3f}{r['sigma_E_over_delta']:>8.3f}{r['k']:>7.2f}"
              f"{r['L_over_delta']:>8.3f}{r['shapiro_W']:>8.3f}{r['shapiro_p']:>7.3f}"
              f"{str(r['outside_delta']) + '/' + str(r['measurements_all_conditions']):>10}")
    print(f"wrote {os.path.relpath(out, SPH)}")


if __name__ == "__main__":
    sys.exit(main())
