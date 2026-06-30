#!/usr/bin/env python3
"""Pilot-run truth computation + consistency analysis (post-measurement, on-the-fly).

BLINDING TIMELINE (design, documented for open release + formal reuse):
  Scalar truth (mm/deg) is COMPUTED HERE, for the first time, AFTER all measurement CSVs
  were saved. It is never read from any pre-stored scalar — it is derived on-the-fly from
  the pilot-run sphere-center geometry (gen_pilot.TARGETS). During acquisition no readable
  truth scalar exists (the paginator carries none; pilot_sequence.json has none), so the
  analysis cannot retro-contaminate acquisition. This is the prototype of the formal
  MCVV-SPH analysis script (same logic reused after full generation).

Reads (read-only) all measurement CSVs in ../measurements/, computes truth from geometry,
compares measured-vs-truth, computes marker placement accuracy, flags TOST equivalence,
and writes results to ../analysis/. Self-contained under MCVV-SPH-pilot/ (imports only the
shared toolchain via gen_pilot; does not reference MCVV-SPH formal scripts/data). No git.
Deterministic.
"""
from __future__ import annotations
import os, sys, csv, re, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                       # for gen_pilot (which adds the toolchain)
import gen_pilot as G                         # shared pilot-run defs (TARGETS, TRUTHFN), toolchain
import phantom_lib as pl

MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)

# TOST equivalence margins — UNIFIED PARAMETRIC FORMULA (spec §5.1):
#   delta = sqrt(sx^2+sy^2+sz^2)  (single-point localization = voxel-space diagonal)
#   distance:  delta
#   path  (N pts, N-1 segs):  delta*sqrt(N-1)   (independent errors -> sqrt accumulation)
#   perimeter (N pts, N segs): delta*sqrt(N)
#   angle: (sqrt(2)*delta/L_min)*(180/pi),  L_min = 40 mm
# Computed per target from its spacing + point count (NOT a fixed lookup).
L_MIN_MM = 40.0
def tost_margin(typ, spacing, n_points):
    delta = float(np.sqrt(sum(s * s for s in spacing)))
    if typ == "distance":
        return delta
    if typ == "path":
        return delta * np.sqrt(n_points - 1)
    if typ == "perimeter":
        return delta * np.sqrt(n_points)
    if typ == "angle":
        return np.sqrt(2.0) * delta / L_MIN_MM * 180.0 / np.pi
    raise ValueError(typ)
TYPE_ROW = {"Distance": "distance", "Angle": "angle", "Path": "path", "Perimeter": "perimeter"}
EXPECT_N = {"distance": 2, "angle": 3}          # path/perimeter: >=3


def parse_csv(path):
    """Return dict: type, measured_value, unit, markers[(n,(x,y,z))], created, anomalies[]."""
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    anomalies = []
    hdr = rows[0] if rows else []
    if hdr[:4] != ["Type", "Markers", "Value", "Created"]:
        anomalies.append(f"unexpected header {hdr}")
    markers, mtype, mval, munit, created = [], None, None, None, None
    for r in rows[1:]:
        if not r or len(r) < 4:
            continue
        typ, mk, val, ts = r[0], r[1], r[2], r[3]
        if typ == "Marker":
            m = re.match(r"\s*(\d+)\s*:\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", mk)
            if not m:
                anomalies.append(f"unparseable marker row: {mk!r}")
                continue
            markers.append((int(m.group(1)), (int(m.group(2)), int(m.group(3)), int(m.group(4)))))
        elif typ in TYPE_ROW:
            mtype = TYPE_ROW[typ]; created = ts
            vm = re.match(r"\s*(-?\d+\.?\d*)\s*(mm|°|deg)?", val)
            if not vm:
                anomalies.append(f"unparseable value: {val!r}")
            else:
                mval = float(vm.group(1)); munit = "deg" if (vm.group(2) in ("°", "deg")) else "mm"
    if mtype is None:
        anomalies.append("no measurement (Distance/Angle/Path/Perimeter) row found")
    else:
        need = EXPECT_N.get(mtype, 3)
        if mtype in EXPECT_N and len(markers) != need:
            anomalies.append(f"{mtype} expects {need} markers, got {len(markers)}")
        elif mtype in ("path", "perimeter") and len(markers) < 3:
            anomalies.append(f"{mtype} expects >=3 markers, got {len(markers)}")
    return dict(type=mtype, value=mval, unit=munit, markers=markers,
                created=created, anomalies=anomalies)


def target_of(fname):
    """Extract PILOT-NN id + variant from a measurement filename."""
    m = re.search(r"(PILOT-\d+)-(ISO|ANI)", fname)
    return (m.group(1), m.group(2)) if m else (None, None)


def vv_centers(tid):
    """Target sphere centers in VV voxel coords: (255-i, 255-j, k)."""
    return [(255 - i, 255 - j, k) for (i, j, k) in G.TARGETS[tid]["pts"]]


def main():
    files = sorted(glob.glob(os.path.join(MEAS, "*.csv")))
    if not files:
        print("NO measurement CSVs in", MEAS); return
    crows, prows, anomalies = [], [], []
    for path in files:
        base = os.path.basename(path)
        tid, variant = target_of(base)
        if tid is None or tid not in G.TARGETS:
            anomalies.append((base, "cannot map to a PILOT target")); continue
        p = parse_csv(path)
        for a in p["anomalies"]:
            anomalies.append((base, a))
        if p["type"] is None or p["value"] is None:
            continue
        spec = G.TARGETS[tid]; typ = spec["type"]
        spacing = pl.SPACING_ISO if variant == "ISO" else pl.SPACING_ANISO
        sp_tag = "iso" if variant == "ISO" else "aniso"
        if p["type"] != typ:
            anomalies.append((base, f"CSV type {p['type']} != target type {typ}"))
        # --- truth ON-THE-FLY from geometry (never pre-stored) ---
        centers = np.array(spec["pts"], float)
        truth = float(G.TRUTHFN[typ](centers, spacing))
        unit = "deg" if typ == "angle" else "mm"
        measured = p["value"]
        err = measured - truth
        rel = 100.0 * err / truth if truth else float("nan")
        margin = round(float(tost_margin(typ, spacing, len(centers))), 4)
        within = abs(err) <= margin
        cond = spec["cond"] if variant == spec["variant"] else "iso-pair(C1/C3/C4)"
        crows.append(dict(target_id=tid, type=typ, condition=cond, variant=variant,
                          spacing=sp_tag, truth=round(truth, 4), measured=round(measured, 4),
                          unit=unit, error=round(err, 4), abs_error=round(abs(err), 4),
                          rel_error_pct=round(rel, 3), tost_margin=margin,
                          within_TOST=int(within), created=p["created"]))
        # --- marker placement accuracy: NN-match measured VV markers to target VV centers ---
        cvv = np.array(vv_centers(tid), float); sp = np.array(spacing)
        used = set()
        for (n, xyz) in p["markers"]:
            mv = np.array(xyz, float)
            d_mm = np.linalg.norm((cvv - mv) * sp, axis=1)
            order = np.argsort(d_mm)
            j = next((k for k in order if k not in used), int(order[0]))
            used.add(j)
            prows.append(dict(target_id=tid, variant=variant, marker_n=n,
                              measured_vv=f"({xyz[0]},{xyz[1]},{xyz[2]})",
                              matched_center_vv=f"({int(cvv[j][0])},{int(cvv[j][1])},{int(cvv[j][2])})",
                              placement_error_mm=round(float(d_mm[j]), 4)))

    # write consistency results (English, open)
    ccols = ["target_id", "type", "condition", "variant", "spacing", "truth", "measured",
             "unit", "error", "abs_error", "rel_error_pct", "tost_margin", "within_TOST", "created"]
    with open(os.path.join(ANA, "consistency_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ccols); w.writeheader(); w.writerows(crows)
    pcols = ["target_id", "variant", "marker_n", "measured_vv", "matched_center_vv", "placement_error_mm"]
    with open(os.path.join(ANA, "marker_placement.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=pcols); w.writeheader(); w.writerows(prows)

    # console report
    print("=== pilot-run consistency (truth computed on-the-fly, post-measurement) ===")
    print(f"{'id':14s}{'var':4s}{'type':10s}{'truth':9s}{'meas':9s}{'err':8s}{'rel%':8s}{'TOST':6s}within")
    for r in crows:
        print(f"{r['target_id']:14s}{r['variant']:4s}{r['type']:10s}"
              f"{r['truth']:<9}{r['measured']:<9}{r['error']:<8}{r['rel_error_pct']:<8}"
              f"±{r['tost_margin']:<5}{'YES' if r['within_TOST'] else 'NO'}")
    pe = [r["placement_error_mm"] for r in prows]
    print(f"\nmarker placement error (mm): n={len(pe)} min={min(pe):.3f} "
          f"median={np.median(pe):.3f} max={max(pe):.3f}")
    print(f"within TOST: {sum(r['within_TOST'] for r in crows)}/{len(crows)}")
    if anomalies:
        print("\n!! PARSE/CONSISTENCY ANOMALIES:")
        for b, a in anomalies: print(f"   {b}: {a}")
    else:
        print("\nno parse anomalies.")
    return crows, prows, anomalies


if __name__ == "__main__":
    main()
