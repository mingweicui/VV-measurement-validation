# MCVV-SPH-pilot — Systematic Pilot Run (gating)

A small, self-contained **pilot-run** dataset used to gate the full MCVV-SPH measurement
pipeline (generation → import → baked-label localization → marker placement → measurement
→ export) **before** the formal 100-target dataset is measured. Part of
[VV-measurement-validation](../README.md), a **peer** of [MCVV-SPH](../MCVV-SPH/README.md).

## Isolation (hard rule)

- Pilot-run targets are **purpose-built**, are **NOT** among the 100 formal targets, and are
  **NOT** in the formal metadata. Independent IDs: `PILOT-01 … PILOT-04`.
- This dataset's data and generation script do **not** reference MCVV-SPH data/scripts (and
  vice versa). The only shared items are tools — the database-level paginator
  (`../tools/paginator/`) and the vendored synthesis library
  (`../tools/phantom_toolkit/`); both are shared with MCVV-SPH but couple no data.

## Coverage (4 items = minimal complete)

| # | ID | Type | Condition | Variant | Label tier |
|---|----|------|-----------|---------|------------|
| 1 | PILOT-01 | distance | C1 (visionOS tracked, iso) | ISO | above |
| 2 | PILOT-02 | angle | C2 (visionOS tracked, aniso) | ANI (+ISO pair) | left ("8-") |
| 3 | PILOT-03 | path | C3 (iPhone tracked, iso) | ISO | right ("-8") |
| 4 | PILOT-04 | perimeter | C4 (visionOS fixed, iso) | ISO | above |

Covers all 4 measurement types × all 4 conditions (iso/aniso, visionOS/iPhone,
tracked/fixed) × all 3 baked-label placement tiers (above / left / right). Items 2–4 are
paired targets; item 1 is non-paired. PILOT-02 ships both ISO and ANI to validate
paired iso/aniso geometry alignment.

## Generation spec (matches the formal spec)

Single-target 256³, physical sphere r_mm=1.25, noisy "B" version, baked three-tier
7-segment labels, zero label↔sphere / label↔label contact. **Aniso = physical-isotropic**:
ellipsoid voxel sphere (semi 2.5,2.5,1.25 = physical sphere) + PSF σ_vox=(0.8,0.8,0.4)
(0.4 mm constant) + physically-equal label (k-extent halved to ~7 vox, k-gaps halved).
Pilot-run geometries are positioned to trigger each tier and are **not** bound by
measurement-validity constraints (e.g. angle L_min), since this is a pipeline test.

## Contents

- `data/PILOT-0{1..4}-{ISO|ANI}.nii.gz` — single-target volumes (import into VV).
- `data/pilot_sequence.json` — paginator sequence (no coordinates / no scalar truth).
- `scripts/gen_pilot.py` — deterministic generator (imports the vendored `../tools/phantom_toolkit/` only).
- `scripts/analyze_pilot.py` — pilot-run truth recomputation + consistency check.
- `measurements/`, `analysis/` — on-device export CSVs and derived results, including
  [`analysis/pilot_analysis_report.md`](analysis/pilot_analysis_report.md) — the pilot gating
  result report (consistency + marker-placement tables, alongside the CSVs it summarizes).
- [`gating_checklist.md`](gating_checklist.md) — the pre-measurement gating procedure
  (per-item app + paginator checks for the real-machine pilot run).

> **Image data via Zenodo.** The `data/` image volumes are archived on Zenodo, not in git. See
> the repository [data-fetch guide](../README.md#obtaining-the-imaging-data-zenodo) and dataset
> DOI [10.5281/zenodo.21029537](https://doi.org/10.5281/zenodo.21029537). For this dataset,
> download `MCVV-SPH-pilot.zip` and unpack it into `data/`.

> **Reference experiment data.** The `measurements/` directory contains the VoxelVision export
> records from the reference experiment reported in the associated study; they are provided for
> end-to-end reproducibility of the analysis, not as a general-purpose component of the toolkit.

## How to run the pilot run

1. Open `../tools/paginator/index.html`, select **MCVV-SPH-pilot** mode.
2. For each of the 4 entries: import the named file, read the baked `P{k}` labels to place
   markers in the listed processing order, measure, export, and tick
   [`gating_checklist.md`](gating_checklist.md).

## Ground truth & blinding

No truth scalar is stored. The ground truth for these pilot-run targets is computed **after
measurement** by `scripts/analyze_pilot.py`, on the fly from the target sphere-center
geometry defined in `scripts/gen_pilot.py` (`TARGETS`); the computed scalars appear in
`analysis/consistency_results.csv` and `analysis/pilot_analysis_report.md` only after
analysis. The paginator carries no coordinates or scalar truth, and `data/pilot_sequence.json`
has none.

**Blinding caution.** Before your measurements are complete, do **not** open the target
coordinates in `scripts/gen_pilot.py` or any file under `analysis/` — localize each target
purely from its baked image label, not from coordinates or computed truth.

## Licensing

- **Code** (`scripts/`) — MIT, see [`../LICENSE-CODE`](../LICENSE-CODE).
- **Data content** (`data/`, `measurements/`, `analysis/`) — CC-BY-4.0, see
  [`../LICENSE-DATA`](../LICENSE-DATA). Attribution is satisfied by citing the dataset/paper
  — see [`CITATION.cff`](CITATION.cff).
