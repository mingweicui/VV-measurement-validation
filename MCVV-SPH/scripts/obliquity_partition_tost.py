#!/usr/bin/env python3
"""Obliquity partition + two-group equivalence (manuscript Figure 6 / Section III-B).

Tests whether per-target distance trueness is equivalent between axis-aligned and strongly
oblique target geometry under the primary condition C1 -- i.e. whether geometric fidelity is
preserved under arbitrary double-oblique reslicing, not only in orthogonal planes.

Obliquity (locked definition): distance targets only. For each target's two sphere centers
P1, P2 (voxel coordinates; ISO voxels are isotropic so voxel direction == physical direction),
v = P2 - P1 and theta = arccos( max(|vx|,|vy|,|vz|) / |v| ) in degrees. The phantom design is
bimodal: the 5-40 deg band is empty by construction, so axis-aligned (theta < 5 deg) vs strongly
oblique (theta > 40 deg) is a clean two-group comparison, NOT a continuous regression, and any
cut inside the empty band yields the identical two groups.

Statistic: two-independent-sample TOST (Welch, for unequal group sizes) on the group mean
|error| difference against the pre-specified VOXEL-SCALE margin delta = 0.866 mm (the primary
equivalence criterion). Cohen's d and a two-sided Mann-Whitney U p-value are reported as
reference-only supporting checks, NOT as the equivalence test.

Input:  MCVV-SPH/data/MCVV-SPH_points.csv          (dataset_id, point_label, vv_i/j/k)
        MCVV-SPH/analysis/consistency_results.csv  (condition==C1 & type==distance; abs_error)
Output: MCVV-SPH/analysis/obliquity_partition.csv      (per-target theta + group + mean |error|)
        MCVV-SPH/analysis/obliquity_tost_summary.csv   (group means, diff, 90% CI, TOST verdict)

Run: python obliquity_partition_tost.py
"""
from __future__ import annotations
import csv
import os
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
DELTA = float(np.sqrt(0.5**2 + 0.5**2 + 0.5**2))   # isotropic voxel diagonal = 0.866 mm
AXIS_LO, AXIS_HI = 5.0, 40.0                         # empty 5-40 deg band by phantom design


def load_points():
    pts = {}
    for r in csv.DictReader(open(os.path.join(DATA, "MCVV-SPH_points.csv"))):
        pts.setdefault(r["dataset_id"], []).append(
            (r["point_label"], (float(r["vv_i"]), float(r["vv_j"]), float(r["vv_k"]))))
    return {d: np.array([c for _, c in sorted(v)], float) for d, v in pts.items()}


def main():
    pts = load_points()
    # per-target mean absolute error under C1 distance
    err = {}
    for r in csv.DictReader(open(os.path.join(ANA, "consistency_results.csv"))):
        if r["condition"] == "C1" and r["type"] == "distance":
            err.setdefault(r["dataset_id"], []).append(float(r["abs_error"]))
    rec = []
    for did in sorted(err):
        if did not in pts:
            continue
        P = pts[did]
        v = P[1] - P[0]
        theta = float(np.degrees(np.arccos(min(1.0, np.abs(v).max() / np.linalg.norm(v)))))
        group = "axis_aligned" if theta < AXIS_LO else ("strongly_oblique" if theta > AXIS_HI else "mid")
        rec.append(dict(dataset_id=did, theta_deg=round(theta, 4),
                        mean_abs_error_mm=round(float(np.mean(err[did])), 6), group=group))
    with open(os.path.join(ANA, "obliquity_partition.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rec[0].keys())); w.writeheader(); w.writerows(rec)

    A = np.array([r["mean_abs_error_mm"] for r in rec if r["group"] == "axis_aligned"])
    B = np.array([r["mean_abs_error_mm"] for r in rec if r["group"] == "strongly_oblique"])
    nA, nB = len(A), len(B)
    mA, mB, sA, sB = A.mean(), B.mean(), A.std(ddof=1), B.std(ddof=1)
    diff = mB - mA
    se = np.sqrt(sA**2 / nA + sB**2 / nB)
    dfw = se**4 / ((sA**2/nA)**2/(nA-1) + (sB**2/nB)**2/(nB-1))     # Welch df
    tc = float(stats.t.ppf(0.95, dfw))                              # 90% CI uses t_{0.95}
    ci_lo, ci_hi = diff - tc*se, diff + tc*se
    equiv = bool(ci_lo > -DELTA and ci_hi < DELTA)
    # TOST equivalence p = max of the two one-sided t-tests (primary statistic)
    p_tost = float(max(stats.t.sf((diff + DELTA) / se, dfw), stats.t.cdf((diff - DELTA) / se, dfw)))
    pooled = np.sqrt(((nA-1)*sA**2 + (nB-1)*sB**2) / (nA+nB-2))
    cohen_d = diff / pooled
    mw_p = float(stats.mannwhitneyu(A, B, alternative="two-sided").pvalue)   # reference only

    summ = dict(n_axis_aligned=nA, n_strongly_oblique=nB,
                mean_axis_aligned=round(mA, 4), mean_strongly_oblique=round(mB, 4),
                sd_axis_aligned=round(sA, 4), sd_strongly_oblique=round(sB, 4),
                diff=round(diff, 4), ci90_lo=round(ci_lo, 4), ci90_hi=round(ci_hi, 4),
                margin_voxel=round(DELTA, 4), tost_p=p_tost, equivalent=equiv,
                cohen_d=round(cohen_d, 4), mannwhitney_p_refonly=round(mw_p, 4))
    with open(os.path.join(ANA, "obliquity_tost_summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ.keys())); w.writeheader(); w.writerow(summ)
    print(f"[obliquity] A(theta<{AXIS_LO}) n={nA} mean={mA:.4f} | B(theta>{AXIS_HI}) n={nB} mean={mB:.4f}")
    print(f"[obliquity] diff={diff:+.4f} 90%CI=[{ci_lo:+.4f},{ci_hi:+.4f}] delta={DELTA:.4f} "
          f"equivalent={equiv} TOST_p={p_tost:.3e}")
    print(f"[obliquity] Cohen_d={cohen_d:.3f} MannWhitney_p={mw_p:.4f} (reference only) "
          f"-> analysis/obliquity_partition.csv + obliquity_tost_summary.csv")


if __name__ == "__main__":
    main()
