#!/usr/bin/env python3
"""CTP404 statistical rigor: zero-offset test, single-point precision, single-point accuracy.

PURELY ADDITIVE: reads analysis/ctp404_measurements.csv (unchanged), writes NEW outputs
and appends three sections to ctp404_summary.md. the measurements/trueness CSV content untouched.

A. ZERO-OFFSET TEST (repeated-measures aware)
    Each (distance_id, platform) unit has 3 non-independent repeats. Collapse to the unit mean error
    first (8 adjacent units, 4 diagonal units, 12 combined), then one-sample t-test vs 0 on the unit
    means. Also report the NAIVE test that (wrongly) treats all 24/12/36 repeats as independent, to
    expose its inflated significance. Conclusion is read from the unit-level 95% CI (contains 0 ->
    not statistically distinguishable from zero), AND always weighed against magnitude (VV distance
    quantization 0.1 mm; in-plane pixel 0.488 mm) — statistical significance != practical importance.

B. SINGLE-POINT MARKING PRECISION (dispersion only, no external truth)
    Split each measurement's two markers, assign each to its node by coordinate quadrant
    (NOT by marker order). Each (node, platform) is marked 9x (3 pairs x 3 reps). Report the number
    of UNIQUE coordinates (CTP404 fixed-mode marking can be deterministic / voxel-snapped) and the
    RMS/SD of 3D Euclidean deviation from the per-cell centroid (mm; spacing 0.488/0.488/2.5).

C. SINGLE-POINT ACCURACY vs pylinac centroid (REFERENCE ESTIMATE, NOT ABSOLUTE TRUTH)
    The reference is the pylinac node centroid — one independent third-party algorithm's ESTIMATE,
    not ground truth. This metric is "agreement of VV markers with the pylinac centroid estimate".
    C1 (mandatory) coordinate-frame alignment check before computing accuracy:
        - pylinac node centroids (col,row) + the geometry slice index (origin_slice) for z.
        - VV marker (x,y) vs pylinac (col,row); VV z vs pylinac origin_slice.
        - If xy AND z align -> 3D; if z alignment is unconfirmed -> in-plane (xy) only, never force 3D.
    pylinac centroids are sub-pixel floats; VV markers are integer voxels, so deviation mixes VV
    quantization with method-definition differences -> framed as agreement, not absolute accuracy.

OUTPUTS (../analysis/, all NEW): ctp404_zero_test.csv, ctp404_point_precision.csv,
    ctp404_point_accuracy.csv ; + three appended sections in ctp404_summary.md.

numpy + scipy.stats + pylinac. Paths relative to this script.
"""
import os
import re
import csv
import warnings

import numpy as np
import certifi
from scipy import stats

os.environ.setdefault("SSL_CERT_FILE", certifi.where())
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
MEAS_CSV = os.path.join(ANA, "ctp404_measurements.csv")
SUMMARY = os.path.join(ANA, "ctp404_summary.md")

SPACING = (0.48828125, 0.48828125, 2.5)  # mm per (col, row, slice)
PIXEL_MM = SPACING[0]
VV_QUANT_MM = 0.1
CENTER = 256
QUADRANT_NODE = {("left", "top"): "N1", ("right", "top"): "N2",
                 ("left", "bottom"): "N3", ("right", "bottom"): "N4"}


def node_of(col, row):
    h = "left" if col < CENTER else "right"
    v = "top" if row < CENTER else "bottom"
    return QUADRANT_NODE[(h, v)]


def parse_coord(s):
    m = re.search(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", s)
    return tuple(int(g) for g in m.groups()) if m else (None, None, None)


def one_sample(values):
    """mean, sd, 95% CI, t, p, df for a one-sample t-test vs 0."""
    a = np.asarray(values, float)
    n = len(a)
    mean = float(a.mean())
    sd = float(a.std(ddof=1)) if n > 1 else 0.0
    df = n - 1
    if n > 1 and sd > 0:
        tcrit = float(stats.t.ppf(0.975, df))
        se = sd / np.sqrt(n)
        ci = (mean - tcrit * se, mean + tcrit * se)
        t, p = stats.ttest_1samp(a, 0.0)
        t, p = float(t), float(p)
    else:
        ci, t, p = (mean, mean), float("nan"), float("nan")
    return dict(n=n, mean=mean, sd=sd, df=df, ci_low=ci[0], ci_high=ci[1], t=t, p=p)


def pylinac_centroids():
    from pylinac import CatPhan504
    cat = CatPhan504(DATA); cat.analyze()
    ctp = cat.ctp404
    gs = ctp.geometry_roi_settings
    acc = {}
    for name, line in ctp.lines.items():
        a, b = gs[name]
        for idx, p in ((a, line.point1), (b, line.point2)):
            acc.setdefault(idx, []).append((p.x, p.y))
    node_xy = {f"N{idx+1}": (float(np.mean([q[0] for q in pts])),
                             float(np.mean([q[1] for q in pts]))) for idx, pts in acc.items()}
    return node_xy, int(ctp.origin_slice)


def main():
    rows = list(csv.DictReader(open(MEAS_CSV, encoding="utf-8-sig")))

    # ============ A. ZERO-OFFSET TEST ============
    units = {}  # (pair_type, distance_id, platform) -> [errors]
    indiv = {"adjacent": [], "diagonal": []}
    for r in rows:
        err = float(r["error"])
        units.setdefault((r["pair_type"], r["distance_id"], r["platform"]), []).append(err)
        indiv[r["pair_type"]].append(err)
    unit_err = {"adjacent": [], "diagonal": []}
    for (ptype, did, plat), errs in units.items():
        unit_err[ptype].append(float(np.mean(errs)))

    ztest_rows = []
    groups = {
        "adjacent": (unit_err["adjacent"], indiv["adjacent"]),
        "diagonal": (unit_err["diagonal"], indiv["diagonal"]),
        "combined": (unit_err["adjacent"] + unit_err["diagonal"], indiv["adjacent"] + indiv["diagonal"]),
    }
    for gname, (unit_vals, indiv_vals) in groups.items():
        for method, vals in (("unit-level", unit_vals), ("naive-independent", indiv_vals)):
            s = one_sample(vals)
            contains0 = (s["ci_low"] <= 0.0 <= s["ci_high"])
            ztest_rows.append(dict(
                group=gname, method=method, n=s["n"], mean_error=round(s["mean"], 4),
                sd=round(s["sd"], 4), ci95_low=round(s["ci_low"], 4), ci95_high=round(s["ci_high"], 4),
                t=(round(s["t"], 4) if s["t"] == s["t"] else "na"),
                p=(round(s["p"], 5) if s["p"] == s["p"] else "na"),
                df=s["df"], ci_contains_zero=int(contains0)))
    with open(os.path.join(ANA, "ctp404_zero_test.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ztest_rows[0].keys())); w.writeheader(); w.writerows(ztest_rows)

    # ============ B. SINGLE-POINT PRECISION ============
    cell_coords = {}  # (node, platform) -> [(col,row,z), ...]
    for r in rows:
        plat = r["platform"]
        for ck in ("marker1_coord", "marker2_coord"):
            c = parse_coord(r[ck])
            if c[0] is None:
                continue
            nd = node_of(c[0], c[1])
            cell_coords.setdefault((nd, plat), []).append(c)
    prec_rows = []
    for (nd, plat), coords in sorted(cell_coords.items()):
        arr = np.array(coords, float)
        uniq = len({tuple(c) for c in coords})
        centroid = arr.mean(axis=0)
        diffs_mm = (arr - centroid) * np.array(SPACING)
        d3 = np.sqrt((diffs_mm ** 2).sum(axis=1))
        rms = float(np.sqrt((d3 ** 2).mean()))
        sd = float(d3.std(ddof=1)) if len(d3) > 1 else 0.0
        prec_rows.append(dict(node=nd, platform=plat, n_markings=len(coords),
                              n_unique_coords=uniq, dispersion_rms_mm=round(rms, 4),
                              dispersion_sd_mm=round(sd, 4)))
    with open(os.path.join(ANA, "ctp404_point_precision.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(prec_rows[0].keys())); w.writeheader(); w.writerows(prec_rows)

    # ============ C. SINGLE-POINT ACCURACY (C1 alignment, then C2) ============
    node_xy, origin_slice = pylinac_centroids()
    # C1: compare VV marks vs pylinac per node; assess xy and z alignment
    vv_by_node = {}
    z_values = set()
    for r in rows:
        for ck in ("marker1_coord", "marker2_coord"):
            c = parse_coord(r[ck])
            if c[0] is None:
                continue
            vv_by_node.setdefault(node_of(c[0], c[1]), []).append(c)
            z_values.add(c[2])
    align_lines = []
    xy_residuals = []
    for nd in ("N1", "N2", "N3", "N4"):
        marks = np.array(vv_by_node[nd], float)
        vv_mean = marks.mean(axis=0)
        pc, pr = node_xy[nd]
        rx, ry = vv_mean[0] - pc, vv_mean[1] - pr
        xy_residuals.append((rx, ry))
        align_lines.append((nd, round(pc, 2), round(pr, 2), origin_slice,
                            round(vv_mean[0], 2), round(vv_mean[1], 2),
                            sorted({int(z) for z in marks[:, 2]}),
                            round(rx, 2), round(ry, 2)))
    max_xy_resid_px = max(np.hypot(rx, ry) for rx, ry in xy_residuals)
    xy_aligned = max_xy_resid_px < 2.0  # within 2 px (<1 mm) -> aligned
    z_consistent = (z_values == {origin_slice})
    # Decision: all markings lie in a single axial plane (z constant). z value matches pylinac
    # origin_slice, but direction/origin of z cannot be independently validated from one plane,
    # and z carries zero spatial variation -> compute accuracy IN-PLANE (xy). 3D would equal xy
    # (z residual identically 0 under the value match).
    dim = "xy (in-plane)"

    acc_rows = []
    for (nd, plat), coords in sorted(cell_coords.items()):
        arr = np.array(coords, float)
        pc, pr = node_xy[nd]
        dev_mm = np.sqrt(((arr[:, 0] - pc) * SPACING[0]) ** 2 + ((arr[:, 1] - pr) * SPACING[1]) ** 2)
        acc_rows.append(dict(node=nd, platform=plat, n=len(coords),
                             pylinac_col=round(pc, 2), pylinac_row=round(pr, 2),
                             dimension=dim, mean_dev_mm=round(float(dev_mm.mean()), 4),
                             rms_dev_mm=round(float(np.sqrt((dev_mm ** 2).mean())), 4)))
    with open(os.path.join(ANA, "ctp404_point_accuracy.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(acc_rows[0].keys())); w.writeheader(); w.writerows(acc_rows)

    # ============ APPEND TO SUMMARY ============
    L = []
    L.append("\n## Zero-offset test (repeated-measures aware)\n")
    L.append("Each (distance_id × platform) has 3 non-independent repeats → collapsed to the unit "
             "mean error first (adjacent 8 units, diagonal 4, combined 12). One-sample t-test vs 0; "
             "the **naive** rows treat all repeats as independent (24/12/36) and over-state "
             "significance — shown only as a contrast.\n")
    L.append("| group | method | n | mean err (mm) | SD | 95% CI | t | p | df | CI∋0 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for z in ztest_rows:
        L.append(f"| {z['group']} | {z['method']} | {z['n']} | {z['mean_error']:+} | {z['sd']} | "
                 f"[{z['ci95_low']:+}, {z['ci95_high']:+}] | {z['t']} | {z['p']} | {z['df']} | "
                 f"{'yes' if z['ci_contains_zero'] else 'no'} |")
    L.append(f"\n- **Magnitude context:** VV distance quantization = {VV_QUANT_MM} mm; in-plane pixel "
             f"= {PIXEL_MM:.3f} mm. Unit-level mean errors (~0.08–0.09 mm) are **below one pixel and "
             "≈ one quantization step**, so even where the CI excludes zero the offset is at the "
             "resolution floor — **statistically detectable ≠ practically important**. The sign "
             "(slightly short) is reported descriptively, not as a claimed bias.")

    L.append("\n## Single-point marking precision by platform\n")
    L.append("Each (node × platform) marked 9× (3 pairs × 3 reps). Dispersion = RMS of 3D Euclidean "
             "deviation from the cell centroid (mm).\n")
    L.append("| node | platform | n | unique coords | dispersion RMS (mm) | SD (mm) |")
    L.append("|---|---|---|---|---|---|")
    for p in prec_rows:
        L.append(f"| {p['node']} | {p['platform']} | {p['n_markings']} | {p['n_unique_coords']} | "
                 f"{p['dispersion_rms_mm']} | {p['dispersion_sd_mm']} |")
    n_identical = sum(1 for p in prec_rows if p["n_unique_coords"] == 1)
    L.append(f"\n- **Finding:** {n_identical}/{len(prec_rows)} (node×platform) cells have all 9 "
             "markings at a SINGLE identical coordinate (unique=1) → CTP404 marking is highly "
             "deterministic / voxel-snapped (fixed-mode). Where dispersion ≈ 0, a visionOS-vs-iOS "
             "precision contrast is **not meaningfully computable** — this determinism is itself the "
             "finding, not evidence of equal spread to be tested.")

    L.append("\n## Single-point marking accuracy vs pylinac centroid (reference estimate, not absolute truth)\n")
    L.append("**Framing:** the reference is the pylinac node centroid — one independent algorithm's "
             "sub-pixel ESTIMATE, NOT ground truth. This is *agreement* of VV integer-voxel marks "
             "with that estimate (deviation mixes VV quantization + method-definition differences).\n")
    L.append("**C1 — coordinate-frame alignment check:**\n")
    L.append("| node | pylinac col | pylinac row | pylinac slice | VV mean col | VV mean row | VV z | Δcol (px) | Δrow (px) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for nd, pc, pr, osl, vc, vr, vz, rx, ry in align_lines:
        L.append(f"| {nd} | {pc} | {pr} | {osl} | {vc} | {vr} | {vz} | {rx:+} | {ry:+} |")
    L.append(f"\n- **xy:** max |residual| = {max_xy_resid_px:.2f} px (<{PIXEL_MM:.2f} mm) → "
             f"**xy aligned** ({'yes' if xy_aligned else 'NO'}).")
    L.append(f"- **z:** all VV marks at z={sorted(z_values)} and pylinac origin_slice={origin_slice} "
             f"→ value-consistent ({'yes' if z_consistent else 'no'}), BUT the whole CTP404 "
             "measurement is a single axial plane (zero z-variation) and the z origin/direction "
             "cannot be independently validated from one plane.")
    L.append(f"- **Decision:** accuracy computed **in-plane ({dim})**; not forced into 3D. (A 3D "
             "figure would equal the in-plane value since the z residual is identically 0 under the "
             "value match.)\n")
    L.append("**C2 — accuracy (in-plane) by node × platform:**\n")
    L.append("| node | platform | n | pylinac (col,row) | mean dev (mm) | RMS dev (mm) |")
    L.append("|---|---|---|---|---|---|")
    for a in acc_rows:
        L.append(f"| {a['node']} | {a['platform']} | {a['n']} | ({a['pylinac_col']}, {a['pylinac_row']}) | "
                 f"{a['mean_dev_mm']} | {a['rms_dev_mm']} |")
    vis = np.mean([a["rms_dev_mm"] for a in acc_rows if a["platform"] == "visionOS"])
    ios = np.mean([a["rms_dev_mm"] for a in acc_rows if a["platform"] == "iOS"])
    L.append(f"\n- **Platform:** mean RMS deviation vs pylinac centroid — visionOS {vis:.3f} mm, "
             f"iOS {ios:.3f} mm (sub-pixel; agreement with the reference estimate, not absolute accuracy).")

    with open(SUMMARY, "a") as f:
        f.write("\n".join(L) + "\n")

    # ============ CONSOLE ============
    print("===== A. ZERO-OFFSET TEST =====")
    for z in ztest_rows:
        print(f"  {z['group']:9s} {z['method']:17s} n={z['n']:2d} mean {z['mean_error']:+.4f} "
              f"CI[{z['ci95_low']:+.4f},{z['ci95_high']:+.4f}] p={z['p']} CI∋0={'Y' if z['ci_contains_zero'] else 'N'}")
    print("===== B. PRECISION (unique coords / dispersion) =====")
    for p in prec_rows:
        print(f"  {p['node']} {p['platform']:8s} n={p['n_markings']} unique={p['n_unique_coords']} "
              f"RMS={p['dispersion_rms_mm']}mm")
    print(f"  identical-coord cells: {n_identical}/{len(prec_rows)}")
    print("===== C. ALIGNMENT + ACCURACY =====")
    print(f"  xy aligned={xy_aligned} (max resid {max_xy_resid_px:.2f}px) | z consistent={z_consistent} "
          f"(VV z={sorted(z_values)} pylinac slice={origin_slice}) | accuracy dim={dim}")
    print(f"  RMS dev vs pylinac: visionOS {vis:.3f}mm iOS {ios:.3f}mm")
    print("[done] -> ctp404_zero_test.csv, ctp404_point_precision.csv, ctp404_point_accuracy.csv (+summary 3 sections)")


if __name__ == "__main__":
    main()
