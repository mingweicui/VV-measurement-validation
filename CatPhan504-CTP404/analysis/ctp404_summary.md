# CatPhan504-CTP404 Ideal-Endpoint Trueness (external-validity tier 2)

- **Measurements:** 36 (CTP404-vision 18 + CTP404-ios 18)
- **Ground truth (official nominal):** adjacent = 50.0 mm (on-center spec); diagonal = 70.71 mm = 50·√2 (**geometric derivation from the square, not an explicit official figure**).
- **Independent corroboration:** pylinac measured adjacent mean = 49.96 mm (third-party, modality-independent), consistent with the 50.0 mm nominal.
- **Double cross-check anomalies:** 0 (coordinate-orientation + intensity-hole-id; 0 = collation verified).

## Trueness — adjacent vs diagonal (both platforms)

| group | n | mean measured | mean error | SD | MAPE % |
|---|---|---|---|---|---|
| adjacent (nominal 50.0) | 24 | 49.917 | -0.0833 | 0.1239 | 0.2167 |
| diagonal (nominal 70.71) | 12 | 70.617 | -0.0933 | 0.0835 | 0.132 |

## Trueness by pair_type × platform

| pair_type | platform | n | mean measured | mean error | SD | MAPE % |
|---|---|---|---|---|---|---|
| adjacent | visionOS | 12 | 49.933 | -0.0667 | 0.0888 | 0.1667 |
| adjacent | iOS | 12 | 49.9 | -0.1 | 0.1537 | 0.2667 |
| diagonal | visionOS | 6 | 70.617 | -0.0933 | 0.0983 | 0.132 |
| diagonal | iOS | 6 | 70.617 | -0.0933 | 0.0753 | 0.132 |

## Trueness by (platform, distance_id)

| platform | distance | pair_type | n | nominal | mean measured | mean error | SD | MAPE % |
|---|---|---|---|---|---|---|---|---|
| iOS | N1-N2 | adjacent | 3 | 50.0 | 49.8667 | -0.1333 | 0.1155 | 0.2667 |
| iOS | N1-N3 | adjacent | 3 | 50.0 | 50.0333 | +0.0333 | 0.0577 | 0.0667 |
| iOS | N1-N4 | diagonal | 3 | 70.71 | 70.6667 | -0.0433 | 0.0577 | 0.0613 |
| iOS | N2-N3 | diagonal | 3 | 70.71 | 70.5667 | -0.1433 | 0.0577 | 0.2027 |
| iOS | N2-N4 | adjacent | 3 | 50.0 | 49.7 | -0.3 | 0.0 | 0.6 |
| iOS | N3-N4 | adjacent | 3 | 50.0 | 50.0 | +0.0 | 0.1 | 0.1333 |
| visionOS | N1-N2 | adjacent | 3 | 50.0 | 49.8667 | -0.1333 | 0.0577 | 0.2667 |
| visionOS | N1-N3 | adjacent | 3 | 50.0 | 49.9667 | -0.0333 | 0.1528 | 0.2 |
| visionOS | N1-N4 | diagonal | 3 | 70.71 | 70.6 | -0.11 | 0.1 | 0.1556 |
| visionOS | N2-N3 | diagonal | 3 | 70.71 | 70.6333 | -0.0767 | 0.1155 | 0.1084 |
| visionOS | N2-N4 | adjacent | 3 | 50.0 | 49.9667 | -0.0333 | 0.0577 | 0.0667 |
| visionOS | N3-N4 | adjacent | 3 | 50.0 | 49.9333 | -0.0667 | 0.0577 | 0.1333 |

## Endpoint intensity check (hole-id / placement corroboration)

- **Teflon endpoints (N2 pairs):** n=18, HU range 936…936 (mean 936).
- **Air endpoints:** n=54, HU range -939…-887 (mean -922).

> The high-HU (Teflon) vs negative-HU (air) split objectively confirms correct hole identification and placement (corroboration, NOT a primary HU-accuracy claim).

## Interpretation (three-level gradient)

This is the **ideal-endpoint** tier (tier 2): unambiguous node centroids. Contrast with **MCVV-RPH** (tier 3, real anatomical-like endpoints), whose L2/L3 showed a systematic ~0.5–0.95 mm short bias from center-definition ambiguity. CTP404 trueness near the nominal demonstrates that where the endpoint is unambiguous, VV distance is accurate — isolating the RPH bias as an endpoint-definition effect, not an engine error.

## Zero-offset test (repeated-measures aware)

Each (distance_id × platform) has 3 non-independent repeats → collapsed to the unit mean error first (adjacent 8 units, diagonal 4, combined 12). One-sample t-test vs 0; the **naive** rows treat all repeats as independent (24/12/36) and over-state significance — shown only as a contrast.

| group | method | n | mean err (mm) | SD | 95% CI | t | p | df | CI∋0 |
|---|---|---|---|---|---|---|---|---|---|
| adjacent | unit-level | 8 | -0.0833 | 0.1054 | [-0.1715, +0.0048] | -2.2361 | 0.06043 | 7 | yes |
| adjacent | naive-independent | 24 | -0.0833 | 0.1239 | [-0.1357, -0.031] | -3.2938 | 0.00318 | 23 | no |
| diagonal | unit-level | 4 | -0.0933 | 0.043 | [-0.1618, -0.0249] | -4.3377 | 0.02261 | 3 | no |
| diagonal | naive-independent | 12 | -0.0933 | 0.0835 | [-0.1464, -0.0403] | -3.8728 | 0.0026 | 11 | no |
| combined | unit-level | 12 | -0.0867 | 0.0872 | [-0.1421, -0.0313] | -3.4438 | 0.00549 | 11 | no |
| combined | naive-independent | 36 | -0.0867 | 0.1109 | [-0.1242, -0.0491] | -4.687 | 4e-05 | 35 | no |

- **Magnitude context:** VV distance quantization = 0.1 mm; in-plane pixel = 0.488 mm. Unit-level mean errors (~0.08–0.09 mm) are **below one pixel and ≈ one quantization step**, so even where the CI excludes zero the offset is at the resolution floor — **statistically detectable ≠ practically important**. The sign (slightly short) is reported descriptively, not as a claimed bias.

## Single-point marking precision by platform

Each (node × platform) marked 9× (3 pairs × 3 reps). Dispersion = RMS of 3D Euclidean deviation from the cell centroid (mm).

| node | platform | n | unique coords | dispersion RMS (mm) | SD (mm) |
|---|---|---|---|---|---|
| N1 | iOS | 9 | 1 | 0.0 | 0.0 |
| N1 | visionOS | 9 | 2 | 0.203 | 0.1196 |
| N2 | iOS | 9 | 1 | 0.0 | 0.0 |
| N2 | visionOS | 9 | 1 | 0.0 | 0.0 |
| N3 | iOS | 9 | 2 | 0.1535 | 0.1266 |
| N3 | visionOS | 9 | 2 | 0.1535 | 0.1266 |
| N4 | iOS | 9 | 1 | 0.0 | 0.0 |
| N4 | visionOS | 9 | 1 | 0.0 | 0.0 |

- **Finding:** 5/8 (node×platform) cells have all 9 markings at a SINGLE identical coordinate (unique=1) → CTP404 marking is highly deterministic / voxel-snapped (fixed-mode). Where dispersion ≈ 0, a visionOS-vs-iOS precision contrast is **not meaningfully computable** — this determinism is itself the finding, not evidence of equal spread to be tested.

## Single-point marking accuracy vs pylinac centroid (reference estimate, not absolute truth)

**Framing:** the reference is the pylinac node centroid — one independent algorithm's sub-pixel ESTIMATE, NOT ground truth. This is *agreement* of VV integer-voxel marks with that estimate (deviation mixes VV quantization + method-definition differences).

**C1 — coordinate-frame alignment check:**

| node | pylinac col | pylinac row | pylinac slice | VV mean col | VV mean row | VV z | Δcol (px) | Δrow (px) |
|---|---|---|---|---|---|---|---|---|
| N1 | 205.4 | 203.81 | 32 | 206.0 | 204.11 | [32] | +0.6 | +0.3 |
| N2 | 307.69 | 203.33 | 32 | 308.0 | 204.0 | [32] | +0.31 | +0.67 |
| N3 | 205.8 | 306.19 | 32 | 206.06 | 306.94 | [32] | +0.26 | +0.76 |
| N4 | 308.17 | 305.56 | 32 | 309.0 | 306.0 | [32] | +0.83 | +0.44 |

- **xy:** max |residual| = 0.94 px (<0.49 mm) → **xy aligned** (yes).
- **z:** all VV marks at z=[32] and pylinac origin_slice=32 → value-consistent (yes), BUT the whole CTP404 measurement is a single axial plane (zero z-variation) and the z origin/direction cannot be independently validated from one plane.
- **Decision:** accuracy computed **in-plane (xy (in-plane))**; not forced into 3D. (A 3D figure would equal the in-plane value since the z residual is identically 0 under the value match.)

**C2 — accuracy (in-plane) by node × platform:**

| node | platform | n | pylinac (col,row) | mean dev (mm) | RMS dev (mm) |
|---|---|---|---|---|---|
| N1 | iOS | 9 | (205.4, 203.81) | 0.3082 | 0.3082 |
| N1 | visionOS | 9 | (205.4, 203.81) | 0.3844 | 0.41 |
| N2 | iOS | 9 | (307.69, 203.33) | 0.3603 | 0.3603 |
| N2 | visionOS | 9 | (307.69, 203.33) | 0.3603 | 0.3603 |
| N3 | iOS | 9 | (205.8, 306.19) | 0.3785 | 0.3881 |
| N3 | visionOS | 9 | (205.8, 306.19) | 0.4422 | 0.4522 |
| N4 | iOS | 9 | (308.17, 305.56) | 0.4586 | 0.4586 |
| N4 | visionOS | 9 | (308.17, 305.56) | 0.4586 | 0.4586 |

- **Platform:** mean RMS deviation vs pylinac centroid — visionOS 0.420 mm, iOS 0.379 mm (sub-pixel; agreement with the reference estimate, not absolute accuracy).
