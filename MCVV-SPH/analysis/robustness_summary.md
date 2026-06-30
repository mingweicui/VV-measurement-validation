# Measurement robustness monitoring — drift

Pure-increment add-on to `analyze_vv_sph.py` (reuses its parsing / geometry / truth / seq-alignment; modifies neither its logic nor its 5 outputs). **Stance: monitoring, not threshold testing** — we report drift magnitudes against a repeat-noise baseline (Leg A) and against statistical trend + the resolution floor (Leg B); no artificial pass/fail cut-offs are imposed.

Resolution floor for magnitude context: **0.1 mm** coordinate quantization, **0.5 mm** in-plane pixel pitch.

## Leg A — sentinel within-batch drift (within-batch fatigue ONLY)

Sentinel = first-2 targets of each batch re-measured at batch END (15 batches x 2 = 30 expected). `drift = sentinel_error - formal_error` (same truth -> equals the measured difference). A drift counts as exceeding noise only if its spread beats routine test-retest variation; the relevant null spread for a 2-measurement difference is `sqrt(2) x repeat_SD`. **Honest boundary: this leg speaks to within-batch fatigue only, NOT cross-batch or cross-round (that is Leg B).**

- Sentinels matched to a batch-start formal: **30 / 30** (expected 30; unmatched listed in `sentinel_intrabatch_drift.csv`).

| type | n | drift mean | drift SD | 95% CI | paired t p | Wilcoxon p | repeat SD (baseline) | exp. diff SD (√2·baseline) | spread > noise? |
|---|---|---|---|---|---|---|---|---|---|
| distance | 9 | 0.1556 mm | 0.4902 mm | [-0.2212, 0.5323] | 0.3690 | 0.3047 | 0.2716 mm | 0.3841 mm | YES |
| angle | 10 | -0.1600 ° | 0.4061 ° | [-0.4505, 0.1305] | 0.2442 | 0.2285 | 0.4009 ° | 0.5669 ° | no |
| path | 6 | 0.6167 mm | 0.6242 mm | [-0.0384, 1.2718] | 0.0601 | 0.0938 | 0.5068 mm | 0.7168 mm | no |
| perimeter | 5 | -0.4600 mm | 0.6804 mm | [-1.3049, 0.3849] | 0.2052 | 0.5000 | 0.6843 mm | 0.9678 mm | no |

- **Read-out:** systematic batch-start→batch-end shift (paired t p<0.05) in any type: **NO**; drift spread exceeding √2·repeat-SD in any type: **YES**. At least one type warrants inspection (see table) — reported as a monitoring signal, not a failure verdict.

## Leg B — cross-round stability (between-round drift, formal C1)

C1 targets are each measured once per round (rep r in round r) → same-target 3-round longitudinal series (100 targets × 3 rounds). Per-round error mean/SD, Kruskal–Wallis across rounds, pooled linear trend (error~round) and a per-target slope panel.

| type | per-round error mean (R1/R2/R3) | Kruskal p | trend slope/round | trend p | per-target slope mean | per-target slope p | round-mean spread | vs floor |
|---|---|---|---|---|---|---|---|---|
| distance | -0.014 / 0.069 / 0.026 mm | 0.1842 | 0.02000 mm | 0.4964 | 0.02000 mm | 0.5141 | 0.082 mm | ≤ pixel floor |
| angle | 0.012 / 0.069 / 0.132 ° | 0.7493 | 0.06000 ° | 0.2918 | 0.06000 ° | 0.2119 | 0.120 ° | n/a (deg) |
| path | -0.184 / 0.136 / -0.264 mm | 0.2769 | -0.04000 mm | 0.7044 | -0.04000 mm | 0.6074 | 0.400 mm | ≤ pixel floor |
| perimeter | 0.004 / -0.149 / 0.144 mm | 0.4788 | 0.07000 mm | 0.5548 | 0.07000 mm | 0.4843 | 0.293 mm | ≤ pixel floor |

- **Read-out:** significant between-round difference (Kruskal p<0.05) in any type: **NO**; significant monotone trend (slope p<0.05) in any type: **NO**; all mm-type round-mean spreads ≤ 0.5 mm pixel floor: **YES**. No systematic between-round trend and round-to-round differences sit within the resolution floor → cross-round stable.

## Honest separation of scope

- Leg A (sentinels) supports **within-batch fatigue** conclusions only — batch-start vs batch-end of the same target/condition — and is NOT extrapolated to cross-batch/cross-round.

- Leg B (C1 cross-round repeats) supports **between-round drift** conclusions and is the only leg that speaks to round-to-round stability.

- Both legs are quantitative monitoring against an empirical baseline (Leg A) / the resolution floor (Leg B); neither imposes a defended pass/fail threshold.
