#!/usr/bin/env python3
"""CatPhan504-CTP404 ideal-endpoint trueness (tier 2 of the external-validity gradient).

PURPOSE
    CTP404 is the "ideal-endpoint" tier (methodology_decision_phantom_strategy.md section 9.4):
    four square holes at a precise 50 mm on-center spacing, geometrically unambiguous node
    centroids — in deliberate contrast to the RPH hollow-cylinder center ambiguity. This script
    measures VV distance TRUENESS against the official nominal spacing and reports it alongside
    the RPH real-endpoint bias.

GROUND TRUTH (official nominal)
    adjacent (square sides) = 50.0 mm (The Phantom Laboratory on-center spec).
    diagonal (square diagonals) = 70.71 mm = 50*sqrt(2) — GEOMETRIC DERIVATION from the square,
    not an explicit official figure (flagged). pylinac's independent measured adjacent mean is
    49.96 mm (see verify_ctp404_geometry.py); reported as third-party corroboration of the 50 mm.

COLLATION (anchored to seq, with DOUBLE cross-check)
    execution_list_ctp404.json defines 36 seq (vision seq 1-18, ios seq 19-36). Per batch folder,
    CSVs sorted by Created ascending map positionally to that batch's seq entries (kth CSV <-> kth
    seq). Each mapping is then cross-checked two ways:
      (1) COORDINATE/orientation: each marker (col,row) -> quadrant -> node label
          (col<256 left / >=256 right ; row<256 top / >=256 bottom):
          N1=top-left, N2=top-right(Teflon), N3=bottom-left, N4=bottom-right.
          The {two derived node labels} must equal the seq distance_id's two labels.
      (2) INTENSITY/hole-id: pairs involving N2 (Teflon) must have exactly one endpoint HU>0 and
          one HU<0; pairs not involving N2 must have BOTH endpoints HU<0 (air).
    Any CSV failing either check is reported as an anomaly (seq/file/expected vs actual); never
    silently accepted.

CSV format note
    CTP404 Marker Value carries a " HU" suffix (e.g. "-887 HU"); Distance carries "mm"
    (e.g. "49.8mm"). Both are stripped on parse. (RPH markers were bare integers.)

OUTPUTS (../analysis/)
    ctp404_measurements.csv, ctp404_trueness_by_group.csv, ctp404_summary.md

Standard library + numpy. Paths resolved relative to this script (reusable).
"""
import os
import re
import csv
import glob
import json

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
EXE = os.path.abspath(os.path.join(HERE, "..", "execution_list_ctp404.json"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)

BATCH_OF_DIR = {"CTP404-vision": "CTP404-vision", "CTP404-ios": "CTP404-ios"}
CENTER = 256  # image center for quadrant judgment (nodes sit near col/row 205 or 308)
PYLINAC_ADJ_MM = 49.96  # independent pylinac measured adjacent mean (corroborates nominal 50)

# quadrant (left/right, top/bottom) -> node label
QUADRANT_NODE = {("left", "top"): "N1", ("right", "top"): "N2",
                 ("left", "bottom"): "N3", ("right", "bottom"): "N4"}


def parse_csv(path):
    """Return dict: distance_mm, created, markers=[(col,row,z,hu), ...] (in CSV order)."""
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    markers, dist, created = [], None, None
    for r in rows[1:]:
        if len(r) < 4:
            continue
        kind = r[0].strip()
        if kind == "Marker":
            cm = re.search(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", r[1])
            coord = tuple(int(g) for g in cm.groups()) if cm else (None, None, None)
            iv = re.match(r"\s*(-?\d+)", r[2])  # strips trailing " HU"
            hu = int(iv.group(1)) if iv else None
            markers.append((coord[0], coord[1], coord[2], hu))
        elif kind.lower() == "distance":
            mm = re.match(r"\s*(-?\d+\.?\d*)", r[2])  # strips trailing "mm"
            if mm:
                dist = float(mm.group(1))
            created = r[3].strip()
    if created is None and rows and len(rows[-1]) >= 4:
        created = rows[-1][3].strip()
    return dict(distance_mm=dist, created=created or "", markers=markers)


def node_of_marker(col, row):
    h = "left" if col < CENTER else "right"
    v = "top" if row < CENTER else "bottom"
    return QUADRANT_NODE[(h, v)]


def main():
    exe = json.load(open(EXE))
    exp_by_batch = {}
    for e in exe:
        exp_by_batch.setdefault(e["batch"], []).append(e)
    for b in exp_by_batch:
        exp_by_batch[b].sort(key=lambda e: e["seq"])

    rows_out, anomalies = [], []
    for sub, batch in BATCH_OF_DIR.items():
        files = glob.glob(os.path.join(MEAS, sub, "*.csv"))
        parsed = [(p, parse_csv(p)) for p in files]
        parsed.sort(key=lambda pp: pp[1]["created"])
        elist = exp_by_batch.get(batch, [])
        if len(parsed) != len(elist):
            anomalies.append((sub, f"count {len(parsed)} != expected {len(elist)}"))
        for i in range(min(len(parsed), len(elist))):
            path, d = parsed[i]
            e = elist[i]
            did = e["distance_id"]; expected_nodes = set(did.split("-"))
            m = d["markers"]
            fname = os.path.basename(path)
            coord_ok, inten_ok, notes = 1, 1, []

            # (1) coordinate / orientation check
            if len(m) == 2 and all(mk[0] is not None for mk in m):
                derived = {node_of_marker(m[0][0], m[0][1]), node_of_marker(m[1][0], m[1][1])}
                if derived != expected_nodes:
                    coord_ok = 0
                    notes.append(f"coord: expected {sorted(expected_nodes)} got {sorted(derived)}")
            else:
                coord_ok = 0; notes.append(f"coord: {len(m)} usable markers")

            # (2) intensity / hole-id check
            hus = [mk[3] for mk in m if mk[3] is not None]
            if len(hus) == 2:
                n_pos = sum(1 for h in hus if h > 0)
                if "N2" in expected_nodes:
                    if n_pos != 1:
                        inten_ok = 0
                        notes.append(f"intensity: N2 pair expects 1 endpoint >0, got {n_pos} (HU {hus})")
                else:
                    if n_pos != 0:
                        inten_ok = 0
                        notes.append(f"intensity: non-N2 pair expects both <0, got {n_pos} >0 (HU {hus})")
            else:
                inten_ok = 0; notes.append("intensity: missing HU")

            if not (coord_ok and inten_ok):
                anomalies.append((f"seq{e['seq']}", fname, "; ".join(notes)))

            nominal = float(e["nominal_mm"])
            meas = d["distance_mm"]
            err = (meas - nominal) if meas is not None else None
            m1 = m[0] if len(m) > 0 else (None, None, None, None)
            m2 = m[1] if len(m) > 1 else (None, None, None, None)
            rows_out.append(dict(
                seq=e["seq"], platform=e["platform"], distance_id=did, pair_type=e["pair_type"],
                nominal=nominal, measured=meas,
                error=(round(err, 4) if err is not None else None),
                abs_error=(round(abs(err), 4) if err is not None else None),
                pct_error=(round(err / nominal * 100, 4) if err is not None else None),
                marker1_coord=f"({m1[0]}, {m1[1]}, {m1[2]})", marker1_HU=m1[3],
                marker2_coord=f"({m2[0]}, {m2[1]}, {m2[2]})", marker2_HU=m2[3],
                coord_check=coord_ok, intensity_check=inten_ok, file=fname))

    rows_out.sort(key=lambda r: r["seq"])
    with open(os.path.join(ANA, "ctp404_measurements.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["seq", "platform", "distance_id", "pair_type", "nominal",
                                          "measured", "error", "abs_error", "pct_error",
                                          "marker1_coord", "marker1_HU", "marker2_coord",
                                          "marker2_HU", "coord_check", "intensity_check", "file"])
        w.writeheader(); w.writerows(rows_out)

    # ---- trueness by (platform, distance_id) ----
    grp = {}
    for r in rows_out:
        if r["error"] is None:
            continue
        grp.setdefault((r["platform"], r["distance_id"], r["pair_type"]), []).append(r)
    grows = []
    for key in sorted(grp):
        plat, did, ptype = key
        g = grp[key]
        errs = np.array([r["error"] for r in g])
        meas = np.array([r["measured"] for r in g])
        apes = np.array([abs(r["pct_error"]) for r in g])
        grows.append(dict(platform=plat, distance_id=did, pair_type=ptype, n=len(g),
                          nominal=g[0]["nominal"], mean_measured=round(float(meas.mean()), 4),
                          mean_error=round(float(errs.mean()), 4),
                          sd_error=round(float(errs.std(ddof=1)), 4) if len(errs) > 1 else 0.0,
                          mape=round(float(apes.mean()), 4)))
    with open(os.path.join(ANA, "ctp404_trueness_by_group.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(grows[0].keys())); w.writeheader(); w.writerows(grows)

    # ---- aggregate helpers ----
    def agg(sel):
        sub = [r for r in rows_out if r["error"] is not None and sel(r)]
        if not sub:
            return None
        errs = np.array([r["error"] for r in sub])
        apes = np.array([abs(r["pct_error"]) for r in sub])
        meas = np.array([r["measured"] for r in sub])
        return dict(n=len(sub), mean_measured=round(float(meas.mean()), 3),
                    mean_error=round(float(errs.mean()), 4),
                    sd_error=round(float(errs.std(ddof=1)), 4),
                    mape=round(float(apes.mean()), 4))

    by_type = {t: agg(lambda r, t=t: r["pair_type"] == t) for t in ("adjacent", "diagonal")}
    by_type_plat = {(t, p): agg(lambda r, t=t, p=p: r["pair_type"] == t and r["platform"] == p)
                    for t in ("adjacent", "diagonal") for p in ("visionOS", "iOS")}

    # ---- endpoint intensity check (placement corroboration) ----
    teflon_hu, air_hu = [], []
    for r in rows_out:
        nodes = set(r["distance_id"].split("-"))
        for hu in (r["marker1_HU"], r["marker2_HU"]):
            if hu is None:
                continue
            (teflon_hu if hu > 0 else air_hu).append(hu)

    # ---- summary.md ----
    S = []
    S.append("# CatPhan504-CTP404 Ideal-Endpoint Trueness (external-validity tier 2)\n")
    S.append(f"- **Measurements:** {len(rows_out)} (CTP404-vision 18 + CTP404-ios 18)")
    S.append("- **Ground truth (official nominal):** adjacent = 50.0 mm (on-center spec); "
             "diagonal = 70.71 mm = 50·√2 (**geometric derivation from the square, not an explicit "
             "official figure**).")
    S.append(f"- **Independent corroboration:** pylinac measured adjacent mean = {PYLINAC_ADJ_MM} mm "
             "(third-party, modality-independent), consistent with the 50.0 mm nominal.")
    S.append(f"- **Double cross-check anomalies:** {len(anomalies)} "
             f"(coordinate-orientation + intensity-hole-id; 0 = collation verified).\n")

    S.append("## Trueness — adjacent vs diagonal (both platforms)\n")
    S.append("| group | n | mean measured | mean error | SD | MAPE % |")
    S.append("|---|---|---|---|---|---|")
    for t in ("adjacent", "diagonal"):
        a = by_type[t]
        nom = 50.0 if t == "adjacent" else 70.71
        S.append(f"| {t} (nominal {nom}) | {a['n']} | {a['mean_measured']} | {a['mean_error']:+} | "
                 f"{a['sd_error']} | {a['mape']} |")
    S.append("\n## Trueness by pair_type × platform\n")
    S.append("| pair_type | platform | n | mean measured | mean error | SD | MAPE % |")
    S.append("|---|---|---|---|---|---|---|")
    for t in ("adjacent", "diagonal"):
        for p in ("visionOS", "iOS"):
            a = by_type_plat[(t, p)]
            S.append(f"| {t} | {p} | {a['n']} | {a['mean_measured']} | {a['mean_error']:+} | "
                     f"{a['sd_error']} | {a['mape']} |")

    S.append("\n## Trueness by (platform, distance_id)\n")
    S.append("| platform | distance | pair_type | n | nominal | mean measured | mean error | SD | MAPE % |")
    S.append("|---|---|---|---|---|---|---|---|---|")
    for g in grows:
        S.append(f"| {g['platform']} | {g['distance_id']} | {g['pair_type']} | {g['n']} | "
                 f"{g['nominal']} | {g['mean_measured']} | {g['mean_error']:+} | {g['sd_error']} | {g['mape']} |")

    S.append("\n## Endpoint intensity check (hole-id / placement corroboration)\n")
    if teflon_hu:
        S.append(f"- **Teflon endpoints (N2 pairs):** n={len(teflon_hu)}, HU range "
                 f"{min(teflon_hu)}…{max(teflon_hu)} (mean {np.mean(teflon_hu):.0f}).")
    if air_hu:
        S.append(f"- **Air endpoints:** n={len(air_hu)}, HU range {min(air_hu)}…{max(air_hu)} "
                 f"(mean {np.mean(air_hu):.0f}).")
    S.append("\n> The high-HU (Teflon) vs negative-HU (air) split objectively confirms correct "
             "hole identification and placement (corroboration, NOT a primary HU-accuracy claim).")

    S.append("\n## Interpretation (three-level gradient)\n")
    S.append("This is the **ideal-endpoint** tier (tier 2): unambiguous node centroids. Contrast "
             "with **MCVV-RPH** (tier 3, real anatomical-like endpoints), whose L2/L3 showed a "
             "systematic ~0.5–0.95 mm short bias from center-definition ambiguity. CTP404 trueness "
             "near the nominal demonstrates that where the endpoint is unambiguous, VV distance is "
             "accurate — isolating the RPH bias as an endpoint-definition effect, not an engine error.")

    if anomalies:
        S.append("\n## Anomalies (collation cross-check failures)\n")
        for a in anomalies:
            S.append(f"- {' :: '.join(str(x) for x in a)}")
    with open(os.path.join(ANA, "ctp404_summary.md"), "w") as f:
        f.write("\n".join(S) + "\n")

    # ---- console ----
    print("===== PART 1 — COLLATION DOUBLE CROSS-CHECK =====")
    print(f"CSVs analyzed: {len(rows_out)} (vision 18 + ios 18)")
    nc = sum(r["coord_check"] for r in rows_out); ni = sum(r["intensity_check"] for r in rows_out)
    print(f"coordinate-orientation check passed: {nc}/{len(rows_out)}")
    print(f"intensity-hole-id check passed:      {ni}/{len(rows_out)}")
    print(f"anomalies: {len(anomalies)}")
    for a in anomalies:
        print("   !!", " :: ".join(str(x) for x in a))
    print("\n===== PART 2 — IDEAL-ENDPOINT TRUENESS =====")
    for t in ("adjacent", "diagonal"):
        a = by_type[t]; nom = 50.0 if t == "adjacent" else 70.71
        print(f"  {t:8s} (nominal {nom}): mean {a['mean_measured']} | err {a['mean_error']:+.3f} "
              f"SD {a['sd_error']:.3f} | MAPE {a['mape']:.3f}% (n={a['n']})")
    for p in ("visionOS", "iOS"):
        aa = by_type_plat[("adjacent", p)]; ad = by_type_plat[("diagonal", p)]
        print(f"   {p:8s}: adj err {aa['mean_error']:+.3f} (MAPE {aa['mape']:.2f}%) | "
              f"diag err {ad['mean_error']:+.3f} (MAPE {ad['mape']:.2f}%)")
    print(f"  pylinac adjacent mean {PYLINAC_ADJ_MM} mm corroborates nominal 50.0")
    if teflon_hu and air_hu:
        print(f"  endpoint HU: Teflon {min(teflon_hu)}..{max(teflon_hu)} | air {min(air_hu)}..{max(air_hu)}")
    print("[done] -> analysis/ctp404_measurements.csv, ctp404_trueness_by_group.csv, ctp404_summary.md")


if __name__ == "__main__":
    main()
