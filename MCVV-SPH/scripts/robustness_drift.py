#!/usr/bin/env python3
"""Measurement robustness monitoring (drift) — PURE-INCREMENT add-on to analyze_vv_sph.py.

WHY: longitudinal 3-round cross-day acquisition; systematic fatigue / drift is the threat a
robustness claim most needs to falsify. Sentinel re-tests were ACQUIRED (first 2 targets of each
batch re-measured at batch END, long in-batch span e.g. R1-iB1 ~14h) but analyze_vv_sph.py only
identifies & excludes sentinels — it never analysed the drift. This script closes that "acquired
but un-tested" gap. It does NOT modify analyze_vv_sph.py nor its 5 existing outputs; it reuses that
script's parsing / geometry / truth / seq-alignment logic (import) and emits NEW files only.

TWO LEGS (distinct drift dimensions, kept honest & separate):
  LEG A — sentinel WITHIN-BATCH drift (supports "within-batch fatigue" ONLY):
    sentinel = batch-start formal vs batch-end re-test of the SAME (round,batch,id,variant,condition).
    drift = sentinel_error - formal_error (truth identical -> = measured difference). Compared against
    the routine test-retest noise BASELINE (pooled within-target repeat SD); drift is "real" only if it
    exceeds normal repeat variation. Paired test (t + Wilcoxon) for systematic departure from zero.
    Honest boundary: in-batch only; NOT extrapolated to cross-batch / cross-round (that is LEG B).
  LEG B — cross-round stability (formal C1 repeats support "between-round drift"):
    each C1 target is measured once per round (rep r in round r) -> same-target 3-round series.
    Per-round error mean/SD; Kruskal-Wallis across rounds; linear trend (error~round) pooled and a
    per-target slope panel. Compared against the resolution floor (0.1mm quantization / 0.488mm pixel).

STANCE: measurement robustness MONITORING — we report drift NUMBERS vs a noise baseline (Leg A) and
vs statistical trend + magnitude (Leg B). NO artificial pass/fail thresholds are imposed.

OUTPUT analysis/ (NEW only): sentinel_intrabatch_drift.csv, cross_round_stability.csv,
robustness_summary.md.
"""
from __future__ import annotations
import os, csv, glob, re, json, math
import numpy as np
from scipy import stats

# Reuse the formal analysis machinery verbatim (no duplication, no modification of main logic).
import analyze_vv_sph as A
from analyze_vv_sph import (load_geometry, parse_meas, TF, SPACING, tost_margin,
                            DATA, EXE, MEAS, ANA)

RES_QUANT_MM = 0.1      # marker coordinate quantization floor
RES_PIXEL_MM = 0.5      # in-plane pixel pitch floor (MCVV-SPH ISO spacing = 0.5 mm; cf. analyze_vv_sph SPACING)
MM_TYPES = {"distance", "path", "perimeter"}   # angle is in degrees (mm floors do not map)


# ---------------------------------------------------------------------------
# Rebuild the EXACT (round,batch,id,variant) seq-alignment used by analyze_vv_sph.main(),
# but KEEP the sentinels (main discards them). Returns list of (parsed_meas, exe_entry).
# ---------------------------------------------------------------------------
def aligned_pairs():
    exe_all = json.load(open(EXE))
    files = sorted(glob.glob(os.path.join(MEAS, "R?-?B?", "*.csv")))
    NAME_RE = re.compile(r"MCVV-SPH-(\d+)-(ISO|ANI)")
    DIR_RE = re.compile(r"^R(\d+)-")
    parsed = []
    for p in files:
        d = parse_meas(p); d["file"] = os.path.basename(p)
        batch = os.path.basename(os.path.dirname(p))
        dm = DIR_RE.match(batch)
        d["batch"] = batch
        d["round"] = int(dm.group(1)) if dm else None
        nm = NAME_RE.search(d["file"])
        d["dataset_id"] = ("MCVV-SPH-%s" % nm.group(1)) if nm else None
        d["variant"] = nm.group(2) if nm else None
        parsed.append(d)
    exe_by_group = {}
    for e in exe_all:
        var = "ANI" if e["file"].endswith("ANI.nii.gz") else "ISO"
        exe_by_group.setdefault((e["round"], e["batch"], e["id"], var), []).append(e)
    for k in exe_by_group:
        exe_by_group[k].sort(key=lambda e: e["seq"])
    meas_by_group = {}
    for d in parsed:
        if d["dataset_id"] is None or d["round"] is None:
            continue
        meas_by_group.setdefault((d["round"], d["batch"], d["dataset_id"], d["variant"]), []).append(d)
    for k in meas_by_group:
        meas_by_group[k].sort(key=lambda x: (x["created"] or ""))
    pairs = []
    for key, mlist in sorted(meas_by_group.items()):
        elist = exe_by_group.get(key, [])
        if not elist:
            continue
        for i in range(min(len(mlist), len(elist))):   # surplus retests dropped (same as main)
            pairs.append((mlist[i], elist[i]))
    return pairs


def ci95(x):
    x = np.asarray(x, float); n = len(x)
    if n < 2:
        return (float("nan"), float("nan"))
    m, sd = x.mean(), x.std(ddof=1); se = sd / math.sqrt(n)
    h = stats.t.ppf(0.975, n - 1) * se
    return (float(m - h), float(m + h))


def main():
    geo = load_geometry()
    pairs = aligned_pairs()

    # Build records keyed by (round,batch,id,variant,condition); split formal vs sentinel.
    # truth is identical within a key (same id+variant) -> drift = measured difference == error diff.
    formal = {}    # key -> dict(error, measured, type, ...)
    sentinel = {}  # key -> dict(error, measured, type, ...)
    formal_reps = {}   # (id, condition, type) -> [errors]  (for repeat-noise baseline)
    for d, e in pairs:
        if d["type"] is None or d["value"] is None:
            continue
        did, typ, cond, variant = e["id"], e["type"], e["condition"], d["variant"]
        sp = np.array(SPACING[variant]); P = geo[did]
        truth = TF[typ](P, sp); err = d["value"] - truth
        key = (e["round"], e["batch"], did, variant, cond)
        rec = dict(round=e["round"], batch=e["batch"], dataset_id=did, variant=variant,
                   condition=cond, type=typ, truth=truth, measured=d["value"], error=err)
        if e.get("is_sentinel"):
            sentinel[key] = rec
        else:
            formal[key] = rec
            formal_reps.setdefault((did, cond, typ), []).append(err)

    # ---- repeat-noise baseline: pooled within-target SD per type (routine test-retest) ----
    # baseline_repeat_sd = sqrt( sum (n_g-1) var_g / sum (n_g-1) ) over targets with >=2 reps.
    base_num, base_den = {t: 0.0 for t in TF}, {t: 0 for t in TF}
    for (did, cond, typ), errs in formal_reps.items():
        if len(errs) >= 2:
            v = np.var(errs, ddof=1); base_num[typ] += (len(errs) - 1) * v; base_den[typ] += (len(errs) - 1)
    baseline_sd = {t: (math.sqrt(base_num[t] / base_den[t]) if base_den[t] > 0 else float("nan")) for t in TF}

    # ====================== LEG A: sentinel within-batch drift ======================
    drift_rows = []
    for key, srec in sorted(sentinel.items()):
        frec = formal.get(key)
        if frec is None:
            drift_rows.append(dict(dataset_id=key[2], variant=key[3], condition=key[4],
                                   batch=key[1], round=key[0], type=srec["type"],
                                   formal_error="", sentinel_error=round(srec["error"], 4),
                                   drift="", baseline_repeat_sd="", note="no_formal_match"))
            continue
        drift = srec["error"] - frec["error"]
        drift_rows.append(dict(dataset_id=key[2], variant=key[3], condition=key[4],
                               batch=key[1], round=key[0], type=srec["type"],
                               formal_error=round(frec["error"], 4),
                               sentinel_error=round(srec["error"], 4),
                               drift=round(drift, 4),
                               baseline_repeat_sd=(round(baseline_sd[srec["type"]], 4)
                                                   if not math.isnan(baseline_sd[srec["type"]]) else ""),
                               note=""))
    with open(os.path.join(ANA, "sentinel_intrabatch_drift.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["dataset_id", "variant", "condition", "batch", "round",
                                          "type", "formal_error", "sentinel_error", "drift",
                                          "baseline_repeat_sd", "note"])
        w.writeheader(); w.writerows(drift_rows)

    # Leg A per-type summary
    legA = {}
    matched = [r for r in drift_rows if r["drift"] != ""]
    for typ in TF:
        dv = [r["drift"] for r in matched if r["type"] == typ]
        if not dv:
            continue
        dv = np.array(dv, float); n = len(dv)
        mean, sd = float(dv.mean()), float(dv.std(ddof=1)) if n > 1 else float("nan")
        lo, hi = ci95(dv)
        pt = float(stats.ttest_1samp(dv, 0.0).pvalue) if n > 1 else float("nan")
        try:
            pw = float(stats.wilcoxon(dv).pvalue) if n >= 1 and np.any(dv != 0) else float("nan")
        except ValueError:
            pw = float("nan")
        bsd = baseline_sd[typ]
        exp_diff_sd = math.sqrt(2) * bsd if not math.isnan(bsd) else float("nan")  # SD of 2-repeat diff under no-drift
        legA[typ] = dict(n=n, mean=mean, sd=sd, ci=(lo, hi), p_t=pt, p_wilcoxon=pw,
                         baseline_repeat_sd=bsd, expected_diff_sd=exp_diff_sd,
                         exceeds_noise=(not math.isnan(sd) and not math.isnan(exp_diff_sd) and sd > exp_diff_sd))

    # ====================== LEG B: cross-round stability (C1) ======================
    # C1: each target measured once per round -> same-target 3-round longitudinal series.
    c1 = [r for r in formal.values() if r["condition"] == "C1"]
    cr_rows = []
    legB = {}
    for typ in TF:
        rows_t = [r for r in c1 if r["type"] == typ]
        if not rows_t:
            continue
        by_round = {}
        for r in rows_t:
            by_round.setdefault(int(r["round"]), []).append(r["error"])
        rounds_sorted = sorted(by_round)
        # Kruskal-Wallis across rounds
        groups = [np.array(by_round[rr], float) for rr in rounds_sorted]
        if len(groups) >= 2 and all(len(g) >= 1 for g in groups) and sum(len(g) for g in groups) > len(groups):
            try:
                kw_H, kw_p = stats.kruskal(*groups)
            except ValueError:
                kw_H, kw_p = float("nan"), float("nan")
        else:
            kw_H, kw_p = float("nan"), float("nan")
        # pooled linear trend error ~ round
        xs = np.array([int(r["round"]) for r in rows_t], float)
        ys = np.array([r["error"] for r in rows_t], float)
        if len(set(xs)) >= 2:
            lr = stats.linregress(xs, ys); slope, slope_p = float(lr.slope), float(lr.pvalue)
        else:
            slope, slope_p = float("nan"), float("nan")
        # per-target slope panel (targets with >=2 rounds)
        bytarget = {}
        for r in rows_t:
            bytarget.setdefault(r["dataset_id"], []).append((int(r["round"]), r["error"]))
        tslopes = []
        for did, series in bytarget.items():
            if len({rr for rr, _ in series}) >= 2:
                xx = np.array([rr for rr, _ in series], float); yy = np.array([ee for _, ee in series], float)
                tslopes.append(float(stats.linregress(xx, yy).slope))
        if len(tslopes) >= 2:
            ts_mean = float(np.mean(tslopes)); ts_p = float(stats.ttest_1samp(tslopes, 0.0).pvalue)
        else:
            ts_mean, ts_p = float("nan"), float("nan")
        for rr in rounds_sorted:
            e = np.array(by_round[rr], float)
            cr_rows.append(dict(type=typ, round=rr, n=len(e),
                                error_mean=round(float(e.mean()), 4),
                                error_sd=round(float(e.std(ddof=1)) if len(e) > 1 else float("nan"), 4),
                                abs_error_mean=round(float(np.mean(np.abs(e))), 4),
                                kruskal_H=round(kw_H, 4) if not math.isnan(kw_H) else "",
                                kruskal_p=round(kw_p, 4) if not math.isnan(kw_p) else "",
                                trend_slope_per_round=round(slope, 5) if not math.isnan(slope) else "",
                                trend_p=round(slope_p, 4) if not math.isnan(slope_p) else "",
                                pertarget_slope_mean=round(ts_mean, 5) if not math.isnan(ts_mean) else "",
                                pertarget_slope_p=round(ts_p, 4) if not math.isnan(ts_p) else ""))
        # round-to-round mean spread (max abs difference of per-round means) for magnitude context
        means = [float(np.mean(by_round[rr])) for rr in rounds_sorted]
        spread = float(max(means) - min(means)) if len(means) >= 2 else float("nan")
        legB[typ] = dict(rounds=rounds_sorted, means=means, spread=spread,
                         kw_H=kw_H, kw_p=kw_p, slope=slope, slope_p=slope_p,
                         ts_mean=ts_mean, ts_p=ts_p,
                         n_per_round={rr: len(by_round[rr]) for rr in rounds_sorted})
    with open(os.path.join(ANA, "cross_round_stability.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["type", "round", "n", "error_mean", "error_sd", "abs_error_mean",
                                          "kruskal_H", "kruskal_p", "trend_slope_per_round", "trend_p",
                                          "pertarget_slope_mean", "pertarget_slope_p"])
        w.writeheader(); w.writerows(cr_rows)

    # ====================== robustness_summary.md ======================
    def fnum(x, nd=4):
        return "n/a" if (x is None or (isinstance(x, float) and math.isnan(x))) else f"{x:.{nd}f}"

    md = []
    md.append("# Measurement robustness monitoring — drift\n")
    md.append("Pure-increment add-on to `analyze_vv_sph.py` (reuses its parsing / geometry / truth / "
              "seq-alignment; modifies neither its logic nor its 5 outputs). **Stance: monitoring, not "
              "threshold testing** — we report drift magnitudes against a repeat-noise baseline (Leg A) "
              "and against statistical trend + the resolution floor (Leg B); no artificial pass/fail "
              "cut-offs are imposed.\n")
    md.append(f"Resolution floor for magnitude context: **{RES_QUANT_MM} mm** coordinate quantization, "
              f"**{RES_PIXEL_MM} mm** in-plane pixel pitch.\n")

    n_match = len(matched); n_total = len(drift_rows)
    md.append("## Leg A — sentinel within-batch drift (within-batch fatigue ONLY)\n")
    md.append("Sentinel = first-2 targets of each batch re-measured at batch END (15 batches x 2 = 30 "
              "expected). `drift = sentinel_error - formal_error` (same truth -> equals the measured "
              "difference). A drift counts as exceeding noise only if its spread beats routine test-retest "
              "variation; the relevant null spread for a 2-measurement difference is "
              "`sqrt(2) x repeat_SD`. **Honest boundary: this leg speaks to within-batch fatigue only, "
              "NOT cross-batch or cross-round (that is Leg B).**\n")
    md.append(f"- Sentinels matched to a batch-start formal: **{n_match} / {n_total}** "
              f"(expected 30; unmatched listed in `sentinel_intrabatch_drift.csv`).\n")
    md.append("| type | n | drift mean | drift SD | 95% CI | paired t p | Wilcoxon p | "
              "repeat SD (baseline) | exp. diff SD (√2·baseline) | spread > noise? |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for typ in TF:
        if typ not in legA:
            continue
        a = legA[typ]
        unit = "mm" if typ in MM_TYPES else "°"
        md.append(f"| {typ} | {a['n']} | {fnum(a['mean'])} {unit} | {fnum(a['sd'])} {unit} | "
                  f"[{fnum(a['ci'][0])}, {fnum(a['ci'][1])}] | {fnum(a['p_t'])} | {fnum(a['p_wilcoxon'])} | "
                  f"{fnum(a['baseline_repeat_sd'])} {unit} | {fnum(a['expected_diff_sd'])} {unit} | "
                  f"{'YES' if a['exceeds_noise'] else 'no'} |")
    md.append("")
    # Leg A read-out
    any_sys = any((not math.isnan(legA[t]['p_t']) and legA[t]['p_t'] < 0.05) for t in legA)
    any_exc = any(legA[t]['exceeds_noise'] for t in legA)
    md.append(f"- **Read-out:** systematic batch-start→batch-end shift (paired t p<0.05) in any type: "
              f"**{'YES' if any_sys else 'NO'}**; drift spread exceeding √2·repeat-SD in any type: "
              f"**{'YES' if any_exc else 'NO'}**. "
              + ("No type shows drift beyond routine repeat variation, and no systematic within-batch "
                 "shift is detected → no evidence of within-batch fatigue drift."
                 if not any_sys and not any_exc else
                 "At least one type warrants inspection (see table) — reported as a monitoring signal, "
                 "not a failure verdict.") + "\n")

    md.append("## Leg B — cross-round stability (between-round drift, formal C1)\n")
    md.append("C1 targets are each measured once per round (rep r in round r) → same-target 3-round "
              "longitudinal series (100 targets × 3 rounds). Per-round error mean/SD, Kruskal–Wallis "
              "across rounds, pooled linear trend (error~round) and a per-target slope panel.\n")
    md.append("| type | per-round error mean (R1/R2/R3) | Kruskal p | trend slope/round | trend p | "
              "per-target slope mean | per-target slope p | round-mean spread | vs floor |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for typ in TF:
        if typ not in legB:
            continue
        b = legB[typ]
        unit = "mm" if typ in MM_TYPES else "°"
        means_s = " / ".join(fnum(m, 3) for m in b["means"])
        floor_cmp = ("≤ pixel floor" if (typ in MM_TYPES and not math.isnan(b["spread"]) and b["spread"] <= RES_PIXEL_MM)
                     else ("> pixel floor" if typ in MM_TYPES and not math.isnan(b["spread"]) else "n/a (deg)"))
        md.append(f"| {typ} | {means_s} {unit} | {fnum(b['kw_p'])} | {fnum(b['slope'],5)} {unit} | "
                  f"{fnum(b['slope_p'])} | {fnum(b['ts_mean'],5)} {unit} | {fnum(b['ts_p'])} | "
                  f"{fnum(b['spread'],3)} {unit} | {floor_cmp} |")
    md.append("")
    any_kw = any((not math.isnan(legB[t]['kw_p']) and legB[t]['kw_p'] < 0.05) for t in legB)
    any_tr = any((not math.isnan(legB[t]['slope_p']) and legB[t]['slope_p'] < 0.05) for t in legB)
    mm_within = all((legB[t]['spread'] <= RES_PIXEL_MM) for t in legB if t in MM_TYPES and not math.isnan(legB[t]['spread']))
    md.append(f"- **Read-out:** significant between-round difference (Kruskal p<0.05) in any type: "
              f"**{'YES' if any_kw else 'NO'}**; significant monotone trend (slope p<0.05) in any type: "
              f"**{'YES' if any_tr else 'NO'}**; all mm-type round-mean spreads ≤ {RES_PIXEL_MM} mm pixel "
              f"floor: **{'YES' if mm_within else 'NO'}**. "
              + ("No systematic between-round trend and round-to-round differences sit within the "
                 "resolution floor → cross-round stable."
                 if not any_kw and not any_tr and mm_within else
                 "At least one type shows a between-round signal (see table) — reported as monitoring, "
                 "not a failure verdict.") + "\n")

    md.append("## Honest separation of scope\n")
    md.append("- Leg A (sentinels) supports **within-batch fatigue** conclusions only — batch-start vs "
              "batch-end of the same target/condition — and is NOT extrapolated to cross-batch/cross-round.\n")
    md.append("- Leg B (C1 cross-round repeats) supports **between-round drift** conclusions and is the "
              "only leg that speaks to round-to-round stability.\n")
    md.append("- Both legs are quantitative monitoring against an empirical baseline (Leg A) / the "
              "resolution floor (Leg B); neither imposes a defended pass/fail threshold.\n")
    with open(os.path.join(ANA, "robustness_summary.md"), "w") as f:
        f.write("\n".join(md))

    # ----------------------------- console self-report -----------------------------
    print(f"[LEG A] sentinels matched {n_match}/{n_total} (expected 30) | repeat-SD baseline per type:")
    for typ in TF:
        if typ in legA:
            a = legA[typ]; unit = "mm" if typ in MM_TYPES else "deg"
            print(f"   {typ:9s} n={a['n']:2d} drift mean={fnum(a['mean'])}{unit} sd={fnum(a['sd'])}{unit} "
                  f"baseSD={fnum(a['baseline_repeat_sd'])} expDiffSD={fnum(a['expected_diff_sd'])} "
                  f"t_p={fnum(a['p_t'])} wilcoxon_p={fnum(a['p_wilcoxon'])} exceeds_noise={a['exceeds_noise']}")
    print(f"[LEG A] systematic shift any type: {any_sys} | exceeds noise any type: {any_exc}")
    print(f"[LEG B] cross-round (C1) per type:")
    for typ in TF:
        if typ in legB:
            b = legB[typ]; unit = "mm" if typ in MM_TYPES else "deg"
            print(f"   {typ:9s} means R1/R2/R3={'/'.join(fnum(m,3) for m in b['means'])}{unit} "
                  f"kruskal_p={fnum(b['kw_p'])} slope/round={fnum(b['slope'],5)} slope_p={fnum(b['slope_p'])} "
                  f"spread={fnum(b['spread'],3)}{unit}")
    print(f"[LEG B] between-round diff any type: {any_kw} | trend any type: {any_tr} | "
          f"mm spreads within pixel floor: {mm_within}")
    print(f"[done] wrote sentinel_intrabatch_drift.csv, cross_round_stability.csv, robustness_summary.md")


if __name__ == "__main__":
    main()
