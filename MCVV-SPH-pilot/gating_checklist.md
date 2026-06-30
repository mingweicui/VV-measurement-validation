# Systematic Pilot-Run Gating Checklist (MCVV-SPH-pilot)

> Purpose: after running the pilot on real devices, verify **app + prompter** behavior
> item by item, as a gate before the formal 570 measurements.
> The 4 items cover: 4 types × 4 conditions × 3 label-degradation tiers. Prompter =
> `../tools/paginator/index.html` (MCVV-SPH-pilot mode).
> Mark ✅/❌; for ❌ record the symptom. Any ❌ → pause the formal measurement, locate and
> fix, then rerun that item.

## 0. Prompter (pre-check before measuring)
- [ ] Mode selection: can switch between **MCVV-SPH** / **MCVV-SPH-pilot**; the pilot sequence loads correctly (4 entries).
- [ ] MCVV-SPH mode shows a placeholder note ("to be populated…"), without errors and without affecting pilot mode.
- [ ] Prompter shows **no coordinates / no truth scalar** (only ID + type + P{k} + role + file name + condition + progress).
- [ ] Paging (space/arrow keys), fullscreen (F), progress restore (returns to the last entry after refresh), and go-to (G) all work.
- [ ] P{k} and point-order hints are correct (angle marks VERTEX; path/perimeter mark the first point as START + connection note).

## Per-item check (each: import → labels → marking → measure → export)

### Item 1 — PILOT-01 · distance · C1 (visionOS tracked, iso) · label above
File: `PILOT-01-ISO.nii.gz`
- [ ] **Import**: file imports correctly; sphere undistorted; a true physical sphere (round, not an ellipsoid).
- [ ] **Labels**: the 2 labels sit **directly above** the sphere (no dash); the digits are legible on the oblique slice.
- [ ] **Marking**: place 2 markers at the sphere center in the prompted point order (purely visual, no coordinate hint).
- [ ] **Measure**: the distance value is generated normally.
- [ ] **Export**: CSV Type/Markers/Value/Created correct; marker IDs align with point order.
- [ ] **Coordinate frame**: the marking UI shows coordinates as expected.

### Item 2 — PILOT-02 · angle · C2 (visionOS tracked, **aniso**) · label left "8-"
File: `PILOT-02-ANI.nii.gz` (paired target; an `-ISO` counterpart also validates pairing alignment)
- [ ] **Import (aniso)**: aniso file imports correctly; **sphere is a true physical sphere (round, not Z-stretched ellipsoid)**; spacing 0.5×0.5×1.0 correct.
- [ ] **Labels (left + dash)**: label on the **left** of the sphere, dash on the right side of the digit against the sphere (form "8-"); the **direction toward the sphere** is clear; under aniso the label's physical size matches the iso version (not Z-stretched) and is legible on the oblique slice.
- [ ] **Marking**: angle in point order, **vertex = P1 (marked VERTEX)** in the middle, the two arm endpoints as prompted.
- [ ] **Measure**: the angle value is generated normally.
- [ ] **Export**: fields correct; point order aligns.
- [ ] **Condition**: aniso (spacing) behaves normally with no anomaly.
- [ ] **Pairing alignment**: if the `-ISO` counterpart is imported for comparison, the iso/aniso sphere-center geometry matches (same position).

### Item 3 — PILOT-03 · path · C3 (**iPhone** tracked, iso) · label right "-8"
File: `PILOT-03-ISO.nii.gz`
- [ ] **Import**: normal.
- [ ] **Labels (right + dash)**: label on the **right** of the sphere, dash on the left side of the digit against the sphere (form "-8"); direction toward the sphere is clear.
- [ ] **Marking**: path in point order, **START = first point**, open polyline **not closed** (last point does not connect back to the first).
- [ ] **Measure**: the path value is generated normally.
- [ ] **Export**: fields correct; point order aligns.
- [ ] **Platform**: marking flow on the iPhone tracked form is smooth (hand-held, high-frequency motion).

### Item 4 — PILOT-04 · perimeter · C4 (visionOS **fixed**, iso) · label above
File: `PILOT-04-ISO.nii.gz`
- [ ] **Import**: normal.
- [ ] **Labels**: labels directly above the sphere, legible.
- [ ] **Marking**: perimeter in point order, **START = first point**, closed loop (last point connects back to the first).
- [ ] **Measure**: the perimeter value is generated normally.
- [ ] **Export**: fields correct; point order aligns.
- [ ] **Mode**: marking flow in fixed mode (tracking off, manual cut-plane interaction) works normally.

## Cross-item checks
- [ ] **Three-tier degradation**: above (items 1/4), left "8-" (item 2), right "-8" (item 3) are all legible on real devices with clear direction semantics.
- [ ] **Condition switching**: iso↔aniso (spacing), visionOS↔iPhone (platform), tracked↔fixed (mode) all switch correctly.
- [ ] **Import overhead**: ~2–3 s per file import is acceptable; the flow is not interrupted.
- [ ] **Purely visual marking**: localization relies on baked labels + visual judgment of the sphere center throughout, with no coordinate copying.

## Anomaly / stutter log
| Item | Symptom | Repro condition | Screenshot/recording |
|----|------|----------|-----------|
|    |      |          |           |
|    |      |          |           |

## Gating conclusion
- [ ] All ✅ → prompter + measurement chain ready; proceed to the formal 570 measurements.
- [ ] Any ❌ → record in the table above, pause, locate and fix, then rerun the affected items.
