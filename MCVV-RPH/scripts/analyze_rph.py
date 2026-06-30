#!/usr/bin/env python3
"""MCVV-RPH (Real PHantom) analysis: external caliper-anchored trueness.

PURPOSE
    RPH complements SPH. SPH (synthetic, internal geometric truth) establishes precision /
    cross-condition equivalence / engine fidelity on a large sample. RPH does the one thing SPH
    structurally cannot: anchor VoxelVision distance measurements to an EXTERNAL, independent
    physical standard (caliper). This script therefore does NOT repeat SPH's precision argument
    (no geometric-truth TOST, no ICC). It measures TRUENESS against caliper truth and judges
    agreement with the wording "consistent within combined uncertainty".

INPUTS (read-only)
    - measurements/RPH-vision/*.csv , measurements/RPH-iOS/*.csv   (18 each: T0625x9 + T1250x9)
        filenames: Name-MCVV-RPH-001-{T0625|T1250}_CT_VV_Measurements_{ts}.csv
    - ../execution_list_rph.json        (36 entries; L1/L2/L3 x 3 reps per platform x thickness)
    - ../data/physical_caliper_reference.csv  (caliper truth Ln + per-pair physical measurements)

L1/L2/L3 ASSIGNMENT
    platform <- subdir (RPH-vision -> visionOS, RPH-iOS -> iOS); thickness <- filename (T0625/T1250).
    Per (platform, thickness): CSVs sorted by Created ascending are aligned positionally to that
    group's execution_list_rph entries sorted by seq (L1x3 -> L2x3 -> L3x3) -> distance_id + rep.

CROSS-CHECK (order alignment x value magnitude)
    Each CSV's VV value must be magnitude-consistent with the caliper truth of its assigned distance
    (L1~54.06 / L2~47.65 / L3~73.75). If a measurement's nearest caliper Ln differs from its assigned
    Ln, it is flagged as an anomaly (NOT silently used) — exposing any order/value disagreement.

OUTPUTS (../analysis/)
    rph_measurements.csv, rph_trueness_by_group.csv, rph_summary.md

Standard library + numpy. Paths resolved relative to this script (reusable).
"""
import os, re, csv, glob, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
EXE = os.path.abspath(os.path.join(HERE, "..", "execution_list_rph.json"))
CAL = os.path.abspath(os.path.join(HERE, "..", "data", "physical_caliper_reference.csv"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)

PLATFORM_OF = {"RPH-vision": "visionOS", "RPH-iOS": "iOS"}
THICK_RE = re.compile(r"(T0625|T1250)")

# Endpoint-intensity check (additive; see parse_markers + the endpoint block in main()).
# Each VV Marker row carries the HU intensity at the placed endpoint. The support cylinders
# are HOLLOW, so an endpoint snapped onto the cavity geometric centre should read close to air
# (nominally ~-1000 HU). We flag an endpoint as "in air" when intensity <= AIR_THRESHOLD.
# -700 leaves headroom above -1000 for partial-volume pull-up (endpoint voxels near the cavity
# wall) and image noise, while staying far below soft-tissue/acrylic HU (>0). Adjustable.
AIR_THRESHOLD = -700


def parse_value(path):
    """Return (measured_mm, n_markers) from a VV distance CSV (value like '53.9mm')."""
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    val, nmark, created = None, 0, None
    for r in rows[1:]:
        if len(r) < 4:
            continue
        if r[0].strip() == "Marker":
            nmark += 1
        elif r[0].strip().lower() == "distance":
            mm = re.match(r"\s*(-?\d+\.?\d*)", r[2])
            if mm:
                val = float(mm.group(1))
            created = r[3].strip()
        if r[0].strip() == "Marker":
            created = created or r[3].strip()
    # created = timestamp of the distance row (measurement completion); fall back to last row
    created = rows[-1][3].strip() if rows and len(rows[-1]) >= 4 else created
    return val, nmark, created


def parse_markers(path):
    """Extract per-endpoint intensity (HU) and voxel coord (x,y,z) from the Marker rows.

    Additive to parse_value (which still returns distance value / n_markers / created unchanged).
    Marker row layout: Type='Marker', Markers='<idx>: (x, y, z)', Value=<intensity HU>, Created.
    Returns (intensities, coords) in CSV (marker) order: intensities list[int|None],
    coords list[(x, y, z) int tuples | (None, None, None)].
    """
    intensities, coords = [], []
    for r in csv.reader(open(path, encoding="utf-8-sig")):
        if len(r) < 4 or r[0].strip() != "Marker":
            continue
        cm = re.search(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", r[1])
        coords.append(tuple(int(g) for g in cm.groups()) if cm else (None, None, None))
        iv = re.match(r"\s*(-?\d+)", r[2])
        intensities.append(int(iv.group(1)) if iv else None)
    return intensities, coords


def load_caliper():
    """caliper truth Ln + per-Ln physical-measurement SD from physical_caliper_reference.csv."""
    truth, raw = {}, {}
    pair_to_L = {"1": "L1", "2": "L2", "3": "L3"}
    for r in csv.DictReader(open(CAL, encoding="utf-8-sig")):
        L = pair_to_L.get(r["point_pair"].strip())
        if not L:
            continue
        truth[L] = float(r["caliper_truth_Ln_mm"])
        raw.setdefault(L, []).append(float(r["caliper_mm"]))
    cal_sd = {L: float(np.std(v, ddof=1)) if len(v) > 1 else 0.0 for L, v in raw.items()}
    return truth, cal_sd


def main():
    truth, cal_sd = load_caliper()
    exe = json.load(open(EXE))
    # expected per (platform, thickness): ordered distance_id/rep by seq
    exp = {}
    for e in exe:
        exp.setdefault((e["platform"], e["thickness"]), []).append(e)
    for k in exp:
        exp[k].sort(key=lambda e: e["seq"])

    # gather measurements per (platform, thickness)
    files = sorted(glob.glob(os.path.join(MEAS, "RPH-*", "*.csv")))
    meas = {}
    anomalies = []
    for p in files:
        sub = os.path.basename(os.path.dirname(p))
        platform = PLATFORM_OF.get(sub)
        tm = THICK_RE.search(os.path.basename(p))
        if platform is None or not tm:
            anomalies.append((os.path.basename(p), "unmappable platform/thickness")); continue
        thickness = tm.group(1)
        val, nmark, created = parse_value(p)
        mints, mcoords = parse_markers(p)  # additive: per-endpoint intensity + coord
        meas.setdefault((platform, thickness), []).append(
            dict(file=os.path.basename(p), val=val, nmark=nmark, created=created or "",
                 marker_intensities=mints, marker_coords=mcoords))
    for k in meas:
        meas[k].sort(key=lambda d: d["created"])

    # ---- align + cross-check ----
    rows = []
    Ln_truth_items = sorted(truth.items(), key=lambda kv: kv[1])
    for key in sorted(exp):
        plat, thk = key
        elist = exp[key]; mlist = meas.get(key, [])
        if len(mlist) != len(elist):
            anomalies.append((str(key), f"count {len(mlist)} != expected {len(elist)}"))
        for i in range(min(len(mlist), len(elist))):
            d, e = mlist[i], elist[i]
            did = e["distance_id"]; tr = truth.get(did)
            cross_ok, note = True, ""
            if d["val"] is None:
                cross_ok = False; note = "no distance value"
            else:
                nearest = min(Ln_truth_items, key=lambda kv: abs(d["val"] - kv[1]))[0]
                if nearest != did:
                    cross_ok = False
                    note = f"magnitude mismatch: assigned {did}({tr}) but measured {d['val']} ~ {nearest}"
                    anomalies.append((d["file"], note))
            if d["nmark"] != 2:
                anomalies.append((d["file"], f"n_markers {d['nmark']} != 2"))
            rows.append(dict(platform=plat, thickness=thk, distance_id=did, rep=e["rep"], seq=e["seq"],
                             measured=d["val"], truth=tr,
                             error=(round(d["val"] - tr, 4) if d["val"] is not None else None),
                             n_markers=d["nmark"], cross_ok=int(cross_ok), file=d["file"]))

    with open(os.path.join(ANA, "rph_measurements.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["platform", "thickness", "distance_id", "rep", "seq",
                                          "measured", "truth", "error", "n_markers", "cross_ok", "file"])
        w.writeheader(); w.writerows(rows)

    # ---- trueness by (platform, thickness, distance) + combined uncertainty ----
    grp = {}
    for r in rows:
        if r["error"] is None:
            continue
        grp.setdefault((r["platform"], r["thickness"], r["distance_id"]), []).append(r["error"])
    grows = []
    for key in sorted(grp):
        plat, thk, did = key
        errs = np.array(grp[key]); me = float(errs.mean())
        sd = float(errs.std(ddof=1)) if len(errs) > 1 else 0.0
        csd = cal_sd.get(did, 0.0)
        comb = float(np.sqrt(sd ** 2 + csd ** 2))
        grows.append(dict(platform=plat, thickness=thk, distance=did, n=len(errs),
                          vv_mean=round(truth[did] + me, 3), vv_sd=round(sd, 4),
                          caliper_truth=truth[did], caliper_sd=round(csd, 4),
                          mean_error=round(me, 4), combined_uncertainty=round(comb, 4),
                          consistent_1sigma=int(abs(me) <= comb) if comb > 0 else int(me == 0),
                          consistent_2sigma=int(abs(me) <= 2 * comb) if comb > 0 else int(me == 0)))
    with open(os.path.join(ANA, "rph_trueness_by_group.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(grows[0].keys())); w.writeheader(); w.writerows(grows)

    # ---- thickness & platform contrasts (trueness only) ----
    def agg(sel):
        e = np.array([r["error"] for r in rows if r["error"] is not None and sel(r)])
        return (round(float(e.mean()), 4), round(float(e.std(ddof=1)), 4), len(e)) if len(e) else (None, None, 0)
    thick_c = {t: agg(lambda r, t=t: r["thickness"] == t) for t in ("T0625", "T1250")}
    plat_c = {p: agg(lambda r, p=p: r["platform"] == p) for p in ("visionOS", "iOS")}

    # ---- summary.md ----
    n_all = len(rows); n1 = sum(g["consistent_1sigma"] for g in grows); n2 = sum(g["consistent_2sigma"] for g in grows)
    S = []
    S.append("# MCVV-RPH Real-Phantom Trueness Summary (external caliper anchor)\n")
    S.append(f"- **Measurements analyzed:** {n_all} (RPH-vision + RPH-iOS, T0625+T1250)")
    S.append(f"- **Caliper truth:** " + ", ".join(f"{k}={v}mm(SD {cal_sd[k]:.3f})" for k, v in sorted(truth.items())))
    S.append(f"- **Anomalies:** {len(anomalies)}")
    S.append(f"- **Groups consistent within combined uncertainty:** 1sigma {n1}/{len(grows)}, 2sigma {n2}/{len(grows)}\n")
    S.append("## Trueness by (platform, thickness, distance)\n")
    S.append("| platform | thick | dist | n | VV mean | VV SD | caliper | cal SD | mean err | comb unc | <=1s | <=2s |")
    S.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in grows:
        S.append(f"| {g['platform']} | {g['thickness']} | {g['distance']} | {g['n']} | {g['vv_mean']} | "
                 f"{g['vv_sd']} | {g['caliper_truth']} | {g['caliper_sd']} | {g['mean_error']} | "
                 f"{g['combined_uncertainty']} | {'Y' if g['consistent_1sigma'] else 'n'} | {'Y' if g['consistent_2sigma'] else 'n'} |")
    S.append("\n## Thickness contrast (real-imaging slice-thickness robustness)\n")
    for t, (m, s, n) in thick_c.items():
        S.append(f"- {t}: mean error {m} mm (SD {s}, n={n})")
    S.append("\n## Platform contrast (external backing for platform equivalence)\n")
    for p, (m, s, n) in plat_c.items():
        S.append(f"- {p}: mean error {m} mm (SD {s}, n={n})")
    S.append("\n> Wording: VV vs caliper agreement is reported as *consistent within combined uncertainty* "
             "(sqrt(VV_SD^2 + caliper_SD^2)); RPH does not repeat SPH's precision/ICC argument.")
    if anomalies:
        S.append("\n## Anomalies\n")
        for fn, why in anomalies:
            S.append(f"- {why} :: {fn}")
    with open(os.path.join(ANA, "rph_summary.md"), "w") as f:
        f.write("\n".join(S) + "\n")

    # ---- ADDITIVE: endpoint-intensity check (center-definition evidence) ----
    # Independent of the trueness/cross-check logic above. Re-aligns exp+meas exactly as the
    # trueness block does (sorted exp by seq, meas already sorted by created) so each endpoint is
    # tagged with the same (platform, thickness, distance_id, rep) assignment, then records the
    # placed endpoint's HU and whether it falls in air (hollow-cavity geometric centre).
    erows = []
    for key in sorted(exp):
        plat, thk = key
        elist = exp[key]; mlist = meas.get(key, [])
        for i in range(min(len(mlist), len(elist))):
            d, e = mlist[i], elist[i]
            ints = d.get("marker_intensities", []) or []
            crds = d.get("marker_coords", []) or []
            for j in range(len(ints)):
                inten = ints[j]
                cx, cy, cz = (crds[j] if j < len(crds) else (None, None, None))
                in_air = int(inten is not None and inten <= AIR_THRESHOLD)
                erows.append(dict(platform=plat, thickness=thk, distance_id=e["distance_id"],
                                  rep=e["rep"], marker_idx=j + 1, intensity=inten,
                                  coord_x=cx, coord_y=cy, coord_z=cz, in_air=in_air,
                                  file=d["file"]))
    with open(os.path.join(ANA, "rph_endpoint_intensity.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["platform", "thickness", "distance_id", "rep",
                                          "marker_idx", "intensity", "coord_x", "coord_y",
                                          "coord_z", "in_air", "file"])
        w.writeheader(); w.writerows(erows)

    valid = [r for r in erows if r["intensity"] is not None]
    n_air = sum(r["in_air"] for r in valid)
    air_frac = (n_air / len(valid)) if valid else 0.0
    by_dist = {}
    for r in valid:
        by_dist.setdefault(r["distance_id"], []).append(r)
    ep = ["\n## Endpoint intensity check (center-definition evidence)\n"]
    ep.append(f"- **Endpoints extracted:** {len(valid)} (expected 36x2=72); "
              f"AIR_THRESHOLD = {AIR_THRESHOLD} HU (intensity <= threshold => placed in air).")
    ep.append(f"- **Endpoints in air overall:** {n_air}/{len(valid)} ({air_frac*100:.1f}%)\n")
    ep.append("| distance | n endpoints | mean HU | min HU | max HU | in air |")
    ep.append("|---|---|---|---|---|---|")
    for did in sorted(by_dist):
        vals = [r["intensity"] for r in by_dist[did]]
        na = sum(r["in_air"] for r in by_dist[did])
        ep.append(f"| {did} | {len(vals)} | {float(np.mean(vals)):.1f} | {min(vals)} | "
                  f"{max(vals)} | {na}/{len(vals)} ({na/len(vals)*100:.0f}%) |")
    ep.append("\n> Purpose: endpoint HU near air (~-1000) is objective evidence that VV anchors "
              "the hollow-cylinder **geometric centre** (cavity), supporting the center-definition "
              "interpretation of the L2/L3 systematic bias (VV geometric centre vs caliper sticker "
              "midpoint). This is objective corroboration of placement correctness, NOT a primary "
              "HU-accuracy conclusion.")
    with open(os.path.join(ANA, "rph_summary.md"), "a") as f:
        f.write("\n".join(ep) + "\n")

    # ---- console: Part 1 (sanity) then Part 2 (results) ----
    print("===== PART 1 — SANITY =====")
    print(f"CSVs read: {len(files)} | groups (platform,thickness): {len(meas)}")
    from collections import Counter
    cells = Counter((r["platform"], r["thickness"], r["distance_id"]) for r in rows)
    print(f"(platform,thickness,distance) cells: {len(cells)} | each has 3 reps: {all(v==3 for v in cells.values())}")
    print(f"all CSVs have 2 markers: {all(r['n_markers']==2 for r in rows)}")
    print(f"endpoint intensities extracted: {len(valid)}/72 | endpoints in air: {n_air}/{len(valid)} ({air_frac*100:.1f}%)")
    bad = [r for r in rows if not r['cross_ok']]
    print(f"cross-check magnitude mismatches: {len(bad)}")
    for r in bad:
        print(f"   !! {r['file']}: assigned {r['distance_id']}(truth {r['truth']}) measured {r['measured']}")
    print(f"anomalies total: {len(anomalies)}")
    if anomalies:
        for a in anomalies: print("   --", a)
    if anomalies:
        print("\n!! PART 1 has anomalies — results below are provisional; inspect before use.")
    print("\n===== PART 2 — RESULTS (trueness vs external caliper) =====")
    for g in grows:
        print(f"  {g['platform']:8s} {g['thickness']} {g['distance']}: VV {g['vv_mean']:.3f}+/-{g['vv_sd']:.3f} "
              f"vs caliper {g['caliper_truth']}+/-{g['caliper_sd']:.3f} | err {g['mean_error']:+.3f} "
              f"comb {g['combined_uncertainty']:.3f} | consistent {'Y' if g['consistent_1sigma'] else 'n'}(1s)/"
              f"{'Y' if g['consistent_2sigma'] else 'n'}(2s)")
    print(f"  consistency: 1sigma {n1}/{len(grows)}, 2sigma {n2}/{len(grows)}")
    print("  thickness:", {t: thick_c[t][:2] for t in thick_c})
    print("  platform :", {p: plat_c[p][:2] for p in plat_c})
    print(f"[done] -> analysis/rph_measurements.csv, rph_trueness_by_group.csv, rph_summary.md")


if __name__ == "__main__":
    main()
