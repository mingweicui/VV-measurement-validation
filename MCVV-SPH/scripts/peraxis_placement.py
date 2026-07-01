#!/usr/bin/env python3
"""Per-axis placement-error structure: depth vs in-plane (manuscript Figure 9 / Section III-C).

Resolves each single-marker placement deviation along the three volume axes to expose the
STRUCTURE of the sub-millimeter residual: depth aiming (device fore-and-aft) vs in-plane cursor
refinement (gesture drag on the oblique slice). Axis map (NIfTI affine, zero rotation): vv_j =
+y Anterior = DEPTH axis; vv_i (+x R) and vv_k (+z S) = the two in-plane axes.

ISO-ONLY: the anisotropic C2/ANI condition is excluded because its vv_k voxel is 1.0 mm (coarse)
and would contaminate three-axis comparability; the ISO conditions (C1/C3/C4) are 0.5 mm isotropic
on all three axes. Marker<->truth correspondence is the optimal (minimum-total-distance) assignment.
Per-marker error = (measured - truth) voxels x 0.5 mm spacing.

Reported quantities (all sub-millimeter, within one voxel diagonal 0.866 mm):
  * per-axis RMS deviation -> the depth/in-plane RMS RATIO (~1.47) and its consistency across
    primitives and both platforms (the dispersion-structure claim);
  * per-axis SIGNED MEAN (bias) -> uniformly small and positive on all axes, so depth is more
    DISPERSED, not displaced (a spread difference, not an offset).
p-values are not reported here: the markers are repeated-measures (not independent), so the
figure/text carry the RMS ratio as a descriptive structural statistic only.

Input:  MCVV-SPH/data/MCVV-SPH_points.csv          (truth vv_i/j/k)
        MCVV-SPH/measurements/*/*.csv               (measured markers, ISO files only)
        MCVV-SPH/analysis/consistency_results.csv   (dataset_id -> primitive type)
Output: MCVV-SPH/analysis/peraxis_placement.csv     (per platform x axis: RMS, signed mean, n)

Run: python peraxis_placement.py
"""
from __future__ import annotations
import csv
import glob
import os
import re
import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
SPACING_ISO = 0.5                                   # mm, isotropic on all three axes (ISO conditions)
PRIM_ORDER = ["distance", "angle", "path", "perimeter"]
_MRK = re.compile(r'(\d+):\s*\((\-?\d+),\s*(\-?\d+),\s*(\-?\d+)\)')


def rms(a):
    return float(np.sqrt(np.mean(np.square(np.asarray(a, float)))))


def main():
    pts = {}
    for r in csv.DictReader(open(os.path.join(DATA, "MCVV-SPH_points.csv"))):
        pts.setdefault(r["dataset_id"], []).append(
            (r["point_label"], (float(r["vv_i"]), float(r["vv_j"]), float(r["vv_k"]))))
    truth = {d: np.array([c for _, c in sorted(v)], float) for d, v in pts.items()}
    id2type = {}
    for r in csv.DictReader(open(os.path.join(ANA, "consistency_results.csv"))):
        id2type.setdefault(r["dataset_id"], r["type"])

    rows = []
    for f in sorted(glob.glob(os.path.join(MEAS, "*", "*.csv"))):
        b = os.path.basename(f)
        dn = os.path.basename(os.path.dirname(f))
        m = re.search(r'(MCVV-SPH-\d+)-(ISO|ANI)', b)
        if not m or m.group(2) != "ISO" or m.group(1) not in truth:        # ISO ONLY
            continue
        did = m.group(1)
        plat = "visionOS" if dn.split("-")[1][0] == "v" else "iPhone"
        M = np.array([[int(x.group(2)), int(x.group(3)), int(x.group(4))]
                      for ln in open(f, encoding="utf-8-sig").read().splitlines()
                      if ln.startswith("Marker") for x in [_MRK.search(ln)] if x], float)
        T = truth[did]
        if len(M) != len(T):
            continue
        ri, ci = linear_sum_assignment(np.linalg.norm(M[:, None] - T[None], axis=2))
        for r_, t_ in zip(ri, ci):
            dv = (M[r_] - T[t_]) * SPACING_ISO
            rows.append(dict(primitive=id2type[did], platform=plat,
                             vv_i=dv[0], vv_j=dv[1], vv_k=dv[2]))

    depth = np.array([r["vv_j"] for r in rows])
    inpl = np.concatenate([[r["vv_i"] for r in rows], [r["vv_k"] for r in rows]])
    ratio_all = rms(depth) / rms(inpl)

    out = []
    AXES = [("depth", "vv_j"), ("in_plane", "vv_i"), ("in_plane", "vv_k")]
    for plat in ["visionOS", "iPhone"]:
        g = [r for r in rows if r["platform"] == plat]
        gj = [r["vv_j"] for r in g]; gi = [r["vv_i"] for r in g]; gk = [r["vv_k"] for r in g]
        ratio_p = rms(gj) / rms(np.concatenate([gi, gk]))
        for role, ax in AXES:
            vals = [r[ax] for r in g]
            out.append(dict(platform=plat, axis=ax, role=role, n_markers=len(g),
                            rms_mm=round(rms(vals), 4), signed_mean_mm=round(float(np.mean(vals)), 4),
                            depth_inplane_rms_ratio=round(ratio_p, 4)))
    with open(os.path.join(ANA, "peraxis_placement.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)

    print(f"[peraxis] ISO markers n={len(rows)} | RMS depth(vv_j)={rms(depth):.4f} "
          f"in-plane(vv_i,vv_k)={rms(inpl):.4f} ratio={ratio_all:.3f}")
    for plat in ["visionOS", "iPhone"]:
        g = [r for r in rows if r["platform"] == plat]
        gj = [r["vv_j"] for r in g]; gi = [r["vv_i"] for r in g]; gk = [r["vv_k"] for r in g]
        print(f"[peraxis] {plat}: n={len(g)} ratio={rms(gj)/rms(np.concatenate([gi,gk])):.3f} | "
              f"signed-mean vv_j={np.mean(gj):+.4f} vv_i={np.mean(gi):+.4f} vv_k={np.mean(gk):+.4f}")
    pr = {p: rms([r["vv_j"] for r in rows if r["primitive"] == p]) /
          rms(np.concatenate([[r["vv_i"] for r in rows if r["primitive"] == p],
                              [r["vv_k"] for r in rows if r["primitive"] == p]])) for p in PRIM_ORDER}
    print("[peraxis] per-primitive depth/in-plane ratio: " + " ".join(f"{p}={pr[p]:.2f}" for p in PRIM_ORDER)
          + " -> analysis/peraxis_placement.csv")


if __name__ == "__main__":
    main()
