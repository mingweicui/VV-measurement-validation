#!/usr/bin/env python3
"""Dual-bound paired TOST: clinical-tolerance margin as a supporting sensitivity check.

The primary cross-condition equivalence analysis (analyze_vv_sph.py -> paired_tost.csv)
evaluates each paired trueness difference against the pre-specified VOXEL-SCALE margin
delta (the primary confirmatory criterion). This script re-runs the SAME twelve paired
TOSTs against an externally anchored CLINICAL tolerance (2.0 mm for length primitives,
2.0 deg for angle) as a supporting sensitivity check, so the equivalence verdict can be
shown not to depend on the voxel-scale margin defining its own pass criterion.

A TOST p-value depends only on the paired summary (mean difference, SD, n) and the margin
(Schuirmann's two one-sided t-tests). Those summaries are already published per row in
paired_tost.csv, so this script reads that file and adds the clinical columns plus the
90% TOST confidence interval -- it introduces no new data and reproduces the voxel columns
verbatim from their source.

Two clinical variants are reported:
  * clin_direct  -- the flat 2.0 mm / 2.0 deg tolerance applied to every primitive, i.e. the
                    clinical bound taken as-is, without geometric propagation.
  * clin_scaled  -- the same clinical base propagated through each cumulative primitive's
                    sqrt-segment factor (path x sqrt(N-1), perimeter x sqrt(N); distance and
                    angle unscaled), reported for completeness alongside the direct bound.

NOTE ON NESTING: the two margins are NOT nested. Because the voxel margin delta is recomputed
from each subset's own acquisition geometry, the propagated voxel margin EXCEEDS the flat 2.0
clinical bound for the anisotropic subset (C2) and the cumulative path/perimeter, so for those
rows the clinical bound is the STRICTER of the two and neither pass follows from the other.

Input:  MCVV-SPH/analysis/paired_tost.csv   (comparison,type,mean_diff,sd,n,margin,p,equiv)
Output: MCVV-SPH/analysis/paired_tost_clinical.csv

Run: python tost_clinical_margin.py
"""
from __future__ import annotations
import csv
import os
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))

CLIN_DIRECT = {"distance": 2.0, "angle": 2.0, "path": 2.0, "perimeter": 2.0}   # mm / deg
# isotropic / anisotropic voxel-space diagonal delta, by subset variant (matches analyze_vv_sph)
DELTA = {"C2": float(np.sqrt(0.5**2 + 0.5**2 + 1.0**2)),   # ANI
         "C3": float(np.sqrt(0.5**2 + 0.5**2 + 0.5**2)),   # ISO
         "C4": float(np.sqrt(0.5**2 + 0.5**2 + 0.5**2))}   # ISO


def tost_p(mean, sd, n, margin, alpha=0.05):
    """Schuirmann two one-sided t-tests from the paired summary; p = max(p_lo, p_hi)."""
    se = sd / np.sqrt(n)
    df = n - 1
    p_lo = 1 - stats.t.cdf((mean + margin) / se, df)
    p_hi = stats.t.cdf((mean - margin) / se, df)
    p = float(max(p_lo, p_hi))
    return p, bool(p < alpha)


def ci90(mean, sd, n):
    """90% TOST confidence interval: mean +/- t_{0.95, n-1} * se."""
    se = sd / np.sqrt(n)
    h = float(stats.t.ppf(0.95, n - 1)) * se
    return mean - h, mean + h


def main():
    src = os.path.join(ANA, "paired_tost.csv")
    rows = list(csv.DictReader(open(src)))
    out = []
    for r in rows:
        comp, typ = r["comparison"], r["type"]
        mean, sd, n = float(r["mean_diff"]), float(r["sd"]), int(r["n"])
        margin_vox, p_vox, equiv_vox = float(r["margin"]), float(r["p"]), r["equiv"] == "True"
        lo, hi = ci90(mean, sd, n)
        # clin_direct: flat clinical bound, no geometric propagation
        md = CLIN_DIRECT[typ]
        p_md, eq_md = tost_p(mean, sd, n, md)
        # clin_scaled: clinical base propagated through the same sqrt-segment factor as the
        # voxel margin (factor = margin_vox / delta for the cumulative primitives; 1 otherwise)
        subset = comp.split("_vs_")[1]
        factor = (margin_vox / DELTA[subset]) if typ in ("path", "perimeter") else 1.0
        ms = md * factor
        p_ms, eq_ms = tost_p(mean, sd, n, ms)
        out.append(dict(
            comparison=comp, type=typ, mean_diff=round(mean, 4), sd=round(sd, 4), n=n,
            margin_voxel=round(margin_vox, 4), p_voxel=round(p_vox, 4), equiv_voxel=equiv_vox,
            ci90_lo=round(lo, 4), ci90_hi=round(hi, 4),
            margin_clin_direct=round(md, 4), p_clin_direct=round(p_md, 4), equiv_clin_direct=eq_md,
            margin_clin_scaled=round(ms, 4), p_clin_scaled=round(p_ms, 4), equiv_clin_scaled=eq_ms))
    dst = os.path.join(ANA, "paired_tost_clinical.csv")
    with open(dst, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    n_eq = sum(r["equiv_clin_direct"] for r in out)
    print(f"[tost_clinical] {len(out)} paired tests | clinical-direct (2.0 mm / 2.0 deg) "
          f"equivalent: {n_eq}/{len(out)} -> analysis/paired_tost_clinical.csv")


if __name__ == "__main__":
    main()
