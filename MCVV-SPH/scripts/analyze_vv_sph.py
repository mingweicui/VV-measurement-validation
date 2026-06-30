#!/usr/bin/env python3
"""FORMAL MCVV-SPH analysis script (prototype validated as analyze_pilot.py).

BLINDING TIMELINE: the truth scalar exists in no formal file during acquisition (the
metadata has no truth_value); this script runs after measurement, computing truth on the
fly from the sphere-center vv geometry coordinates in the metadata + the corresponding
spacing (distance/angle/path/perimeter), reading no pre-stored truth scalar. Acquisition
and analysis are temporally separated, so the analysis does not retroactively contaminate
acquisition; truth is regenerated from "geometry + script", so a third party can recompute
it independently (open and reproducible).

Inputs (after measurement is complete):
  - MCVV-SPH/data/MCVV-SPH_metadata.csv  (one row per file, no truth scalar)
  - MCVV-SPH/data/MCVV-SPH_points.csv    (per-point sphere-center vv coordinates, geometry)
  - MCVV-SPH/execution_list.json         (570 formal + sentinels; condition/round/rep/point order)
  - MCVV-SPH/measurements/*.csv          (VV export: Type/Markers/Value/Created)
Matching (per-file timestamp -> seq alignment): for each (dataset_id, variant) file, the
measurement CSVs are sorted by Created ascending and aligned position by position to that
file's formal execution_list entries sorted by seq -- for the same iso file, earliest =
first pass (C1), next-earliest = the second pass after leaving and re-entering the file
(C4 = same-file re-entry, order/familiarity effect; C1/C4 are both tracked, the fixed mode
was never run). Sentinels are removed; this method is robust to other files' re-measures /
omissions (the old global-position zip would shift everything). Each measurement gets its
condition/round/rep from its aligned entry + truth computed on the fly from dataset_id.

Outputs to MCVV-SPH/analysis/: consistency_results.csv, stephenson_by_type.csv,
paired_tost.csv, marker_placement.csv, analysis_report.md. Statistics aligned with
Stephenson 2022.
Dependencies: numpy, scipy (standalone, no phantom toolchain dependency). Deterministic.
"""
from __future__ import annotations
import os, sys, csv, re, glob, json, math
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
EXE = os.path.abspath(os.path.join(HERE, "..", "execution_list.json"))
MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)
L_MIN_MM = 40.0
SPACING = {"ISO": (0.5, 0.5, 0.5), "ANI": (0.5, 0.5, 1.0)}
# Monte-Carlo tightening factor band for the angle bound (spec §5.1; 0.61–0.98x of the
# conservative closed form). Reserved double-bound reporting (internal-review item).
ANGLE_MC_BAND = (0.61, 0.98)


# ---- truth ON-THE-FLY from geometry (vv coords; distances are flip-invariant) ----
def truth_distance(P, sp): w = P * sp; return float(np.linalg.norm(w[1] - w[0]))
def truth_angle(P, sp):
    w = P * sp; a, b = w[1] - w[0], w[2] - w[0]
    c = np.clip(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1)
    return float(np.degrees(np.arccos(c)))
def truth_path(P, sp): w = P * sp; return float(np.sum(np.linalg.norm(np.diff(w, axis=0), axis=1)))
def truth_perimeter(P, sp):
    w = P * sp; c = np.vstack([w, w[0]]); return float(np.sum(np.linalg.norm(np.diff(c, axis=0), axis=1)))
TF = {"distance": truth_distance, "angle": truth_angle, "path": truth_path, "perimeter": truth_perimeter}


def tost_margin(typ, sp, n_points):
    """Unified parametric TOST (spec §5.1): delta = voxel-space diagonal."""
    delta = float(np.sqrt(sum(s * s for s in sp)))
    if typ == "distance": return delta
    if typ == "path": return delta * np.sqrt(n_points - 1)
    if typ == "perimeter": return delta * np.sqrt(n_points)
    if typ == "angle": return np.sqrt(2.0) * delta / L_MIN_MM * 180.0 / np.pi
    raise ValueError(typ)


def load_geometry():
    pts = {}
    for r in csv.DictReader(open(os.path.join(DATA, "MCVV-SPH_points.csv"))):
        pts.setdefault(r["dataset_id"], []).append(
            (int(r["point_label"][1:]), (int(r["vv_i"]), int(r["vv_j"]), int(r["vv_k"]))))
    return {d: np.array([c for _, c in sorted(v)], float) for d, v in pts.items()}   # canonical P-order


def parse_meas(path):
    rows = list(csv.reader(open(path, encoding="utf-8-sig")))
    markers, mtype, mval, created, anom = [], None, None, None, []
    TYPES = {"Distance": "distance", "Angle": "angle", "Path": "path", "Perimeter": "perimeter"}
    for r in rows[1:]:
        if len(r) < 4: continue
        if r[0] == "Marker":
            m = re.match(r"\s*(\d+)\s*:\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", r[1])
            if m: markers.append((int(m.group(1)), (int(m.group(2)), int(m.group(3)), int(m.group(4)))))
            else: anom.append(f"bad marker {r[1]!r}")
        elif r[0] in TYPES:
            mtype = TYPES[r[0]]; created = r[3]
            vm = re.match(r"\s*(-?\d+\.?\d*)", r[2])
            if vm: mval = float(vm.group(1))
            else: anom.append(f"bad value {r[2]!r}")
    if mtype is None: anom.append("no measurement row")
    return dict(type=mtype, value=mval, markers=markers, created=created, anomalies=anom)


# ---- Stephenson statistics ----
def bland_altman(truth, meas):
    d = np.array(meas) - np.array(truth); bias = d.mean(); sd = d.std(ddof=1) if len(d) > 1 else 0.0
    return bias, bias - 1.96 * sd, bias + 1.96 * sd, sd
def mape(truth, meas):
    t = np.array(truth); return float(np.mean(np.abs((np.array(meas) - t) / t)) * 100)
def rmse(truth, meas): return float(np.sqrt(np.mean((np.array(meas) - np.array(truth)) ** 2)))
def cv_pct(meas_by_target):
    cvs = [np.std(v, ddof=1) / np.mean(v) * 100 for v in meas_by_target if len(v) > 1 and np.mean(v)]
    return float(np.mean(cvs)) if cvs else float("nan")
def icc_1_1(rows):
    """ICC(1,1) one-way random, single measures: rows = list of [rep1,rep2,rep3] per target."""
    M = np.array([r for r in rows if len(set(map(type, r))) and len(r) >= 2], float)
    if M.shape[0] < 2: return float("nan")
    n, k = M.shape; gm = M.mean()
    msb = k * ((M.mean(1) - gm) ** 2).sum() / (n - 1)
    msw = ((M - M.mean(1, keepdims=True)) ** 2).sum() / (n * (k - 1))
    return float((msb - msw) / (msb + (k - 1) * msw)) if (msb + (k - 1) * msw) else float("nan")
def tost_paired(diffs, margin, alpha=0.05):
    d = np.array(diffs); n = len(d)
    if n < 2: return None
    mean, sd = d.mean(), d.std(ddof=1); se = sd / np.sqrt(n); df = n - 1
    p_lo = 1 - stats.t.cdf((mean + margin) / se, df); p_hi = stats.t.cdf((mean - margin) / se, df)
    return dict(mean_diff=mean, sd=sd, n=n, margin=margin, p=max(p_lo, p_hi),
                equiv=bool(max(p_lo, p_hi) < alpha))


def main():
    geo = load_geometry()
    exe_all = json.load(open(EXE))                       # full list incl. sentinels (is_sentinel flag)
    exe = [e for e in exe_all if not e["is_sentinel"]]   # 570 formal (for the readiness count only)
    # Recursive read of MEAS/R?-?B?/*.csv (batch subdirs preserved). round/batch are anchored
    # to the SUBDIR name, NOT inferred from timestamps or execution_list (isolates 6/22 re-measures).
    files = sorted(glob.glob(os.path.join(MEAS, "R?-?B?", "*.csv")))
    print(f"[ready] formal execution entries: {len(exe)} (of {len(exe_all)} incl. sentinels) | "
          f"targets w/ geometry: {len(geo)} | measurement CSVs found: {len(files)}")
    if not files:
        print("[ready] measurements/ is EMPTY — script is READY; run after VV real-machine measurement.\n"
              "        It will: match CSVs (by Created order) to execution entries (sentinels excluded),\n"
              "        compute truth on-the-fly from geometry, apply unified TOST, and emit Stephenson\n"
              "        stats + paired TOST + double angle bound to analysis/.")
        return

    # ---- per (round, batch, id, variant) seq-alignment (replaces the global per-file matching) ----
    # round/batch are ANCHORED to the subdir name. For each (round,batch,id,variant) group: sort its
    # CSVs by Created ascending and align positionally to that group's execution entries sorted by seq
    # -> i-th earliest CSV == i-th seq entry, defining condition (C1/C4/C2/C3), rep, type. Scoping the
    # alignment to a SINGLE batch folder isolates the 6/22 re-measurements (077/013/032/090): their
    # late timestamps no longer shift other rounds/batches, since cross-batch CSVs are never pooled.
    # C1 = earliest in-batch pass; C4 = the 2nd in-batch tracked pass (same-file re-entry); both tracked.
    NAME_RE = re.compile(r"MCVV-SPH-(\d+)-(ISO|ANI)")
    DIR_RE = re.compile(r"^R(\d+)-")
    anomalies = []; sentinels = []
    parsed = []
    for p in files:
        d = parse_meas(p); d["file"] = os.path.basename(p)
        batch = os.path.basename(os.path.dirname(p))         # subdir name anchors round/batch, e.g. "R1-vB3"
        dm = DIR_RE.match(batch)
        d["batch"] = batch
        d["round"] = int(dm.group(1)) if dm else None
        nm = NAME_RE.search(d["file"])
        d["dataset_id"] = ("MCVV-SPH-%s" % nm.group(1)) if nm else None
        d["variant"] = nm.group(2) if nm else None
        parsed.append(d)
    # expected side: group ALL exe entries (formal + sentinel) by (round,batch,id,variant), seq order
    exe_by_group = {}
    for e in exe_all:
        var = "ANI" if e["file"].endswith("ANI.nii.gz") else "ISO"
        exe_by_group.setdefault((e["round"], e["batch"], e["id"], var), []).append(e)
    for k in exe_by_group: exe_by_group[k].sort(key=lambda e: e["seq"])
    # measured side: group by (round,batch,id,variant), Created order
    meas_by_group = {}
    for d in parsed:
        if d["dataset_id"] is None or d["round"] is None:
            anomalies.append((d["file"], "unparseable filename or non-'R?-?B?' folder")); continue
        meas_by_group.setdefault((d["round"], d["batch"], d["dataset_id"], d["variant"]), []).append(d)
    for k in meas_by_group: meas_by_group[k].sort(key=lambda x: (x["created"] or ""))
    # within-group positional alignment; flag extra/retest (drop latest surplus) and missing
    pairs = []
    for key, mlist in sorted(meas_by_group.items()):
        elist = exe_by_group.get(key, [])
        if not elist:
            for d in mlist: anomalies.append((d["file"], f"no execution entry for group {key}"))
            continue
        for d in mlist[len(elist):]:        # surplus = latest by Created -> flagged & dropped
            anomalies.append((d["file"], f"extra/retest beyond {len(elist)} expected for {key} (dropped)"))
        for i in range(min(len(mlist), len(elist))):
            pairs.append((mlist[i], elist[i]))
    for key, elist in sorted(exe_by_group.items()):
        miss = len(elist) - len(meas_by_group.get(key, []))
        if miss > 0:
            anomalies.append((str(key), f"missing {miss} measurement(s) (expected {len(elist)})"))
    crows, placement = [], []
    by_type = {t: {"truth": [], "meas": []} for t in TF}
    reps = {}                       # (id,cond) -> [rep values] for ICC/CV
    err_acc = {}                    # (id,cond) -> [errors] for paired trueness comparison
    cond_err = {}                   # (id,cond) -> mean error (trueness) for paired TOST
    for d, e in pairs:              # Per (round,batch,id,variant) seq-aligned
        for a in d["anomalies"]: anomalies.append((d["file"], a))
        if e.get("is_sentinel"):    # sentinel identified within group -> excluded from formal stats
            sentinels.append((d["file"], e["id"], e["condition"], e["seq"])); continue
        if d["type"] is None or d["value"] is None: continue
        did, typ, cond, variant = e["id"], e["type"], e["condition"], d["variant"]
        if e["round"] != d["round"]:   # round/batch are INPUT (folder); flag any exe disagreement
            anomalies.append((d["file"], f"round folder={d['round']} != exe round={e['round']} (seq={e['seq']})"))
        if d["type"] != typ: anomalies.append((d["file"], f"type {d['type']} != expected {typ} ({did})"))
        sp = np.array(SPACING[variant]); P = geo[did]
        truth = TF[typ](P, sp); err = d["value"] - truth
        margin = tost_margin(typ, sp, len(P))
        crows.append(dict(seq=e["seq"], dataset_id=did, type=typ, condition=cond, variant=variant,
                          round=d["round"], batch=d["batch"], rep=e["rep"], truth=round(truth, 4),
                          measured=round(d["value"], 4), error=round(err, 4),
                          abs_error=round(abs(err), 4), rel_error_pct=round(100*err/truth, 3),
                          tost_margin=round(float(margin), 4), within_TOST=int(abs(err) <= margin)))
        by_type[typ]["truth"].append(truth); by_type[typ]["meas"].append(d["value"])
        reps.setdefault((did, cond), []).append(d["value"])
        err_acc.setdefault((did, cond), []).append(err)   # per-condition TRUENESS (measured-truth)
        # marker placement (NN match measured vv -> target vv centers)
        from numpy.linalg import norm
        for (nn, xyz) in d["markers"]:
            dmm = norm((P - np.array(xyz)) * sp, axis=1)
            placement.append(dict(dataset_id=did, condition=cond, marker=nn,
                                  placement_error_mm=round(float(dmm.min()), 4)))
    for k, v in err_acc.items(): cond_err[k] = float(np.mean(v))   # mean trueness per condition

    # write consistency + placement
    with open(os.path.join(ANA, "consistency_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(crows[0].keys())); w.writeheader(); w.writerows(crows)
    with open(os.path.join(ANA, "marker_placement.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["dataset_id", "condition", "marker", "placement_error_mm"])
        w.writeheader(); w.writerows(placement)

    # Stephenson per type (main study = C1)
    srows = []
    for typ in TF:
        c1 = [r for r in crows if r["type"] == typ and r["condition"] == "C1"]
        if not c1: continue
        t = [r["truth"] for r in c1]; m = [r["measured"] for r in c1]
        bias, lo, hi, sd = bland_altman(t, m)
        rep_rows = [reps[(d, "C1")] for d in {r["dataset_id"] for r in c1} if len((reps.get((d, "C1")) or [])) >= 2]
        srows.append(dict(type=typ, n=len(c1), bias=round(bias, 4), loa_lo=round(lo, 4), loa_hi=round(hi, 4),
                          mape_pct=round(mape(t, m), 3), rmse=round(rmse(t, m), 4),
                          cv_pct=round(cv_pct(rep_rows), 3), icc=round(icc_1_1(rep_rows), 4),
                          within_TOST=f"{sum(r['within_TOST'] for r in c1)}/{len(c1)}"))
    with open(os.path.join(ANA, "stephenson_by_type.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(srows[0].keys())); w.writeheader(); w.writerows(srows)

    # paired subset TOST: C1 vs C2/C3/C4. PAIR ON TRUENESS (measured-truth) per condition,
    # NOT raw values: C1(iso) and C2(aniso) measure DIFFERENT physical truths (z-scaled), so
    # the truth gap must cancel -> diff = trueness_comp - trueness_C1 (accuracy equivalence).
    # C1_vs_C4 = SEQUENCE/FAMILIARITY effect: same iso file, 1st measurement (C1) vs the 2nd
    # measurement after leaving and re-entering the SAME file (C4) — both tracked (fixed mode never
    # executed). Identical TOST machinery; the equivalence question is reinterpreted as "does
    # re-entering the same file shift accuracy (order/familiarity)?", NOT "tracked vs fixed".
    did_type = {r["dataset_id"]: r["type"] for r in crows}
    prows = []
    for comp in ("C2", "C3", "C4"):
        for typ in TF:
            ids = [d for (d, c) in cond_err if c == comp and (d, "C1") in cond_err and did_type.get(d) == typ]
            diffs = [cond_err[(d, comp)] - cond_err[(d, "C1")] for d in ids]
            if len(diffs) < 2:
                continue
            variant = "ANI" if comp == "C2" else "ISO"
            margin = tost_margin(typ, SPACING[variant], len(geo[ids[0]]))
            r = tost_paired(diffs, margin)
            if r:
                prows.append(dict(comparison=f"C1_vs_{comp}", type=typ,
                                  **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}))
    with open(os.path.join(ANA, "paired_tost.csv"), "w", newline="") as f:
        if prows:
            w = csv.DictWriter(f, fieldnames=list(prows[0].keys())); w.writeheader(); w.writerows(prows)

    # double angle bound (reserved): conservative vs MC-tightened
    ang = [r for r in crows if r["type"] == "angle"]
    if ang:
        cons = tost_margin("angle", SPACING["ISO"], 3)
        within_cons = sum(abs(r["error"]) <= cons for r in ang)
        within_mc_lo = sum(abs(r["error"]) <= cons * ANGLE_MC_BAND[0] for r in ang)
        within_mc_hi = sum(abs(r["error"]) <= cons * ANGLE_MC_BAND[1] for r in ang)
        print(f"[angle double-bound] conservative ±{cons:.3f}°: {within_cons}/{len(ang)} | "
              f"MC band ±[{cons*ANGLE_MC_BAND[0]:.3f},{cons*ANGLE_MC_BAND[1]:.3f}]°: "
              f"[{within_mc_lo},{within_mc_hi}]/{len(ang)}")

    print(f"[done] {len(crows)} formal measurements analyzed | {len(sentinels)} sentinels identified & excluded "
          f"-> analysis/ (consistency / stephenson_by_type / paired_tost / marker_placement)")
    if anomalies:
        print("!! ANOMALIES:"); [print("  ", a) for a in anomalies]


if __name__ == "__main__":
    main()
