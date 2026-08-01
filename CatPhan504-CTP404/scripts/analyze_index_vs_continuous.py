#!/usr/bin/env python3
"""Continuous stored coordinate versus exported voxel index, against an off-lattice reference.

PURPOSE
    The measurement paradigm carries a committed anchor as a continuous coordinate and labels it
    in the export by the voxel index containing it. Both are present in the record: the Distance
    row carries the value formed from the continuous coordinates (written at the 0.1 mm recording
    step), and the Marker rows carry the integer voxel indices. Recomputing each distance from
    those indices therefore yields the value a lattice-valued measurement chain would have
    produced on the same acquisitions, and the two can be compared against the same reference.

WHY ONLY THE EXTERNAL LEVELS
    At the synthetic level the reference scalar is itself the lattice distance: MCVV-SPH_points.csv
    gives each target's endpoints as integer voxel indices, and the reference is their separation
    times the voxel spacing. A lattice-valued record can therefore match that reference exactly,
    while a continuous coordinate can only approach it, so the comparison there is decided by the
    construction of the reference and not by the chains. verify_synthetic_reference_is_lattice()
    checks this rather than assuming it, and the synthetic level is excluded on its result.

    The two external levels carry references that do not lie on the sampling lattice:
      * ideal cue      50.00 mm nominal on-center node spacing, in-plane pixel 0.48828125 mm
                       (50 / 0.48828125 = 102.4, not an integer), diagonal 50*sqrt(2)
      * anatomy-like   vernier-caliper distances 54.06 / 47.65 / 73.75 mm, in-plane 0.703125 mm

CSV format note
    Marker rows:   Type=Marker,   Markers='<label>: (i, j, k)',  Value='<HU> HU'
    Distance rows: Type=Distance, Markers='<label>, <label>',    Value='<v>mm'

OUTPUT
    analysis/index_vs_continuous.csv   one row per measurement, both errors
    stdout summary                     per level and pair type

Run: python analyze_index_vs_continuous.py
"""
from __future__ import annotations
import csv
import glob
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CTP = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(CTP, ".."))

# ---- level definitions ------------------------------------------------------------------
CTP_SPACING = np.array([0.48828125, 0.48828125, 2.5])       # CTP404_data_provenance.md
CTP_ADJACENT = 50.0                                          # on-center nominal
CTP_DIAGONAL = 50.0 * np.sqrt(2.0)                           # geometric derivation from the square

RPH_INPLANE = 0.703125                                       # NIfTI pixdim, both thicknesses
RPH_SLICE = {"T0625": 0.625, "T1250": 1.25}
RPH_REF = {"L1": 54.06, "L2": 47.65, "L3": 73.75}            # physical_caliper_reference.csv

MARKER_RE = re.compile(r"\s*(\d+):\s*\((\d+),\s*(\d+),\s*(\d+)\)")


def read_distances(path, spacing):
    """Yield (recorded_mm, index_derived_mm) for every Distance row whose markers resolve."""
    markers = {}
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            if row["Type"] == "Marker":
                m = MARKER_RE.match(row["Markers"])
                if m:
                    markers[m.group(1)] = np.array([int(m.group(2)), int(m.group(3)), int(m.group(4))])
            elif row["Type"] == "Distance":
                a, b = (x.strip() for x in row["Markers"].split(","))
                if a in markers and b in markers:
                    recorded = float(row["Value"].replace("mm", "").strip())
                    derived = float(np.linalg.norm((markers[a] - markers[b]) * spacing))
                    out.append((recorded, derived))
    return out


def verify_synthetic_reference_is_lattice():
    """Return (n_targets, max_abs_deviation) between the synthetic reference and the lattice distance."""
    import collections
    pts = collections.defaultdict(dict)
    with open(os.path.join(ROOT, "MCVV-SPH/data/MCVV-SPH_points.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            pts[r["dataset_id"]][r["point_label"]] = np.array(
                [float(r["vv_i"]), float(r["vv_j"]), float(r["vv_k"])])
    spacing = {}
    with open(os.path.join(ROOT, "MCVV-SPH/data/MCVV-SPH_metadata.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["measurement_type"] == "distance":
                spacing[(r["dataset_id"], r["spacing_variant"])] = np.array(
                    [float(x) for x in r["spacing_mm"].split("x")])
    truth = {}
    with open(os.path.join(ROOT, "MCVV-SPH/analysis/consistency_results.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["type"] == "distance":
                truth[(r["dataset_id"], r["variant"])] = float(r["truth"])
    devs = []
    for key, sp in spacing.items():
        p = pts.get(key[0], {})
        if "P1" not in p or "P2" not in p or key not in truth:
            continue
        devs.append(abs(float(np.linalg.norm((p["P1"] - p["P2"]) * sp)) - truth[key]))
    return len(devs), (max(devs) if devs else float("nan"))


def stats(pairs, reference_of):
    """pairs: list of (recorded, derived). reference_of: callable(recorded) -> reference value."""
    rec_err, idx_err, delta = [], [], []
    for recorded, derived in pairs:
        ref = reference_of(recorded)
        rec_err.append(recorded - ref)
        idx_err.append(derived - ref)
        delta.append(recorded - derived)
    rec_err, idx_err, delta = map(np.asarray, (rec_err, idx_err, delta))
    return dict(
        n=len(pairs),
        rec_bias=rec_err.mean(), rec_mae=np.abs(rec_err).mean(),
        rec_rmse=float(np.sqrt((rec_err ** 2).mean())),
        idx_bias=idx_err.mean(), idx_mae=np.abs(idx_err).mean(),
        idx_rmse=float(np.sqrt((idx_err ** 2).mean())),
        max_delta=float(np.abs(delta).max()), n_same=int((np.abs(delta) < 0.05).sum()),
    )


def main():
    n_targets, max_dev = verify_synthetic_reference_is_lattice()
    print(f"[synthetic] reference vs lattice distance over {n_targets} distance targets: "
          f"max |deviation| = {max_dev:.6f} mm")
    # 1e-3 mm is the tolerance of the stored truth column, six orders below the 0.5 mm voxel;
    # anything at or below it means the reference and the lattice distance are the same quantity.
    if max_dev < 1e-3:
        print("[synthetic] reference IS the lattice distance -> level excluded from this comparison")
    else:
        print("[synthetic] reference departs from the lattice -> re-examine the exclusion")

    rows = []

    # ---- ideal cue ----
    ctp = []
    for f in sorted(glob.glob(os.path.join(CTP, "measurements/*/*.csv"))):
        platform = "iOS" if "-ios" in f else "visionOS"
        for recorded, derived in read_distances(f, CTP_SPACING):
            pair = "adjacent" if recorded < 60.0 else "diagonal"
            ref = CTP_ADJACENT if pair == "adjacent" else CTP_DIAGONAL
            ctp.append((pair, recorded, derived))
            rows.append(dict(level="ideal-cue", platform=platform, group=pair, reference=round(ref, 5),
                             recorded=recorded, index_derived=round(derived, 4),
                             recorded_error=round(recorded - ref, 4),
                             index_error=round(derived - ref, 4)))
    for pair in ("adjacent", "diagonal"):
        sel = [(r, d) for p, r, d in ctp if p == pair]
        ref = CTP_ADJACENT if pair == "adjacent" else CTP_DIAGONAL
        s = stats(sel, lambda _r, ref=ref: ref)
        print(f"[ideal-cue {pair:8s}] n={s['n']:2d}  recorded MAE {s['rec_mae']:.4f} RMSE {s['rec_rmse']:.4f}"
              f" | index MAE {s['idx_mae']:.4f} RMSE {s['idx_rmse']:.4f}"
              f" | max|rec-idx| {s['max_delta']:.4f}  agree(<0.05) {s['n_same']}/{s['n']}")
    s = stats([(r, d) for _p, r, d in ctp],
              lambda r: CTP_ADJACENT if r < 60.0 else CTP_DIAGONAL)
    print(f"[ideal-cue pooled  ] n={s['n']:2d}  recorded MAE {s['rec_mae']:.4f} RMSE {s['rec_rmse']:.4f}"
          f" | index MAE {s['idx_mae']:.4f} RMSE {s['idx_rmse']:.4f}")

    # ---- anatomy-like (negative control: the center-definition residual dominates) ----
    rph = []
    for f in sorted(glob.glob(os.path.join(ROOT, "MCVV-RPH/measurements/*/*.csv"))):
        thickness = "T0625" if "T0625" in f else "T1250"
        spacing = np.array([RPH_INPLANE, RPH_INPLANE, RPH_SLICE[thickness]])
        platform = "iOS" if "-ios" in f else "visionOS"
        for recorded, derived in read_distances(f, spacing):
            label = min(RPH_REF, key=lambda k: abs(recorded - RPH_REF[k]))
            ref = RPH_REF[label]
            rph.append((recorded, derived, ref))
            rows.append(dict(level="anatomy-like", platform=platform, group=f"{thickness}/{label}",
                             reference=ref, recorded=recorded, index_derived=round(derived, 4),
                             recorded_error=round(recorded - ref, 4),
                             index_error=round(derived - ref, 4)))
    if rph:
        refs = {r: ref for r, _d, ref in rph}
        s = stats([(r, d) for r, d, _ in rph], lambda r: refs[r])
        print(f"[anatomy-like      ] n={s['n']:2d}  recorded MAE {s['rec_mae']:.4f} RMSE {s['rec_rmse']:.4f}"
              f" | index MAE {s['idx_mae']:.4f} RMSE {s['idx_rmse']:.4f}"
              f"  (center-definition residual dominates; not chain-discriminating)")

    out = os.path.join(CTP, "analysis/index_vs_continuous.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {os.path.relpath(out, ROOT)}  ({len(rows)} rows)")


if __name__ == "__main__":
    sys.exit(main())
