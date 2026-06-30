# MCVV-RPH Real-Phantom Trueness Summary (external caliper anchor)

- **Measurements analyzed:** 36 (RPH-vision + RPH-iOS, T0625+T1250)
- **Caliper truth:** L1=54.06mm(SD 0.081), L2=47.65mm(SD 0.279), L3=73.75mm(SD 0.422)
- **Anomalies:** 0
- **Groups consistent within combined uncertainty:** 1sigma 2/12, 2sigma 7/12

## Trueness by (platform, thickness, distance)

| platform | thick | dist | n | VV mean | VV SD | caliper | cal SD | mean err | comb unc | <=1s | <=2s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| iOS | T0625 | L1 | 3 | 54.033 | 0.3215 | 54.06 | 0.0814 | -0.0267 | 0.3316 | Y | Y |
| iOS | T0625 | L2 | 3 | 46.867 | 0.1528 | 47.65 | 0.2787 | -0.7833 | 0.3179 | n | n |
| iOS | T0625 | L3 | 3 | 72.8 | 0.3 | 73.75 | 0.4215 | -0.95 | 0.5174 | n | Y |
| iOS | T1250 | L1 | 3 | 54.533 | 0.1155 | 54.06 | 0.0814 | 0.4733 | 0.1413 | n | n |
| iOS | T1250 | L2 | 3 | 46.767 | 0.3055 | 47.65 | 0.2787 | -0.8833 | 0.4136 | n | n |
| iOS | T1250 | L3 | 3 | 73.333 | 0.1528 | 73.75 | 0.4215 | -0.4167 | 0.4484 | Y | Y |
| visionOS | T0625 | L1 | 3 | 54.267 | 0.0577 | 54.06 | 0.0814 | 0.2067 | 0.0998 | n | n |
| visionOS | T0625 | L2 | 3 | 47.133 | 0.1528 | 47.65 | 0.2787 | -0.5167 | 0.3179 | n | Y |
| visionOS | T0625 | L3 | 3 | 73.2 | 0.1732 | 73.75 | 0.4215 | -0.55 | 0.4557 | n | Y |
| visionOS | T1250 | L1 | 3 | 54.333 | 0.2517 | 54.06 | 0.0814 | 0.2733 | 0.2645 | n | Y |
| visionOS | T1250 | L2 | 3 | 46.867 | 0.1155 | 47.65 | 0.2787 | -0.7833 | 0.3017 | n | n |
| visionOS | T1250 | L3 | 3 | 73.033 | 0.2309 | 73.75 | 0.4215 | -0.7167 | 0.4807 | n | Y |

## Thickness contrast (real-imaging slice-thickness robustness)

- T0625: mean error -0.4367 mm (SD 0.4538, n=18)
- T1250: mean error -0.3422 mm (SD 0.5715, n=18)

## Platform contrast (external backing for platform equivalence)

- visionOS: mean error -0.3478 mm (SD 0.4626, n=18)
- iOS: mean error -0.4311 mm (SD 0.5653, n=18)

> Wording: VV vs caliper agreement is reported as *consistent within combined uncertainty* (sqrt(VV_SD^2 + caliper_SD^2)); RPH does not repeat SPH's precision/ICC argument.

## Endpoint intensity check (center-definition evidence)

- **Endpoints extracted:** 72 (expected 36x2=72); AIR_THRESHOLD = -700 HU (intensity <= threshold => placed in air).
- **Endpoints in air overall:** 71/72 (98.6%)

| distance | n endpoints | mean HU | min HU | max HU | in air |
|---|---|---|---|---|---|
| L1 | 24 | -951.3 | -1024 | -621 | 23/24 (96%) |
| L2 | 24 | -986.0 | -1024 | -827 | 24/24 (100%) |
| L3 | 24 | -1019.5 | -1024 | -998 | 24/24 (100%) |

> Purpose: endpoint HU near air (~-1000) is objective evidence that VV anchors the hollow-cylinder **geometric centre** (cavity), supporting the center-definition interpretation of the L2/L3 systematic bias (VV geometric centre vs caliper sticker midpoint). This is objective corroboration of placement correctness, NOT a primary HU-accuracy conclusion.
