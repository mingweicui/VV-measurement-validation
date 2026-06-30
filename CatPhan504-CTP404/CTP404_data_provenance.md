# CatPhan CTP404 — Open-Source CT Ground-Truth Provenance

> Ideal-endpoint tier of the three-level external-validity gradient. See
> `_VV Article/methodology_decision_phantom_strategy.md` section 9.4. CTP404 provides an
> unambiguous, multi-distance real-CT distance ground truth (node centroids at a precise
> nominal 50 mm spacing) that complements the anatomical-feature RPH airway phantom.

## 1. Data source

- **Tool:** pylinac — https://github.com/jrkerns/pylinac (version used: 3.45.0)
- **Dataset:** `CatPhan504` demo image series (contains the CTP404 geometry/HU-linearity module).
- **Retrieval:** pylinac's own demo-file mechanism, which downloads from the project's public
  Google Cloud Storage bucket:
  `https://storage.googleapis.com/pylinac_demo_files/CatPhan504.zip`
- **Fetch script:** `VV-measurement-validation/CatPhan504-CTP404/scripts/fetch_ctp404_demo.py`
  (downloads the demo ZIP, extracts the DICOM slices as real files into `data/`).
- **Verification script:** `VV-measurement-validation/CatPhan504-CTP404/scripts/verify_ctp404_geometry.py`
- **Acquisition date:** 2026-06-24

### 1.1 Naming (external data — no VV/MCVV ownership prefix)

This is **third-party open-source data**, not a VV-built or VV-owned phantom, so it carries **no
`VV-` or `MCVV-` prefix** (those denote VoxelVision's own SPH/RPH study assets). Naming is based on
the **provider's official dataset name**:

- Official dataset name (data provider): **`CatPhan504`** — pylinac's canonical identifier
  (class `CatPhan504`, demo file `CatPhan504.zip`). The physical phantom is **Catphan® 504**
  (The Phantom Laboratory); the measured module is **CTP404**.
- Identifiers used in this study are derived from that official name, optionally with a
  test-case suffix, e.g. phantom/series id **`CatPhan504-CTP404`** (paginator `id`/`file`),
  test cases distinguished by hole-pair (`N1-N2` … `N2-N3`), platform, and rep.
- The folder is `VV-measurement-validation/CatPhan504-CTP404/` and the paginator mode is `CTP404` (no `VV-` prefix).

## 2. License & citation

- **License:** MIT (pylinac). Free to use, **publish, and open-source**.
- **Cite as:**
  Kerns, J. (2023). *pylinac*. Journal of Open Source Software, 8(92), 6001.
  DOI: [10.21105/joss.06001](https://doi.org/10.21105/joss.06001)

## 3. Data nature (honest scope)

- **Modality:** CBCT (Varian Medical Systems, head protocol) — **not a diagnostic CT.**
- **Sufficiency:** adequate as an *ideal-endpoint trueness baseline* — node geometry is
  modality-independent, so the 50 mm node spacings are valid distance truth regardless of CBCT
  vs diagnostic CT.
- **Caveat:** modality differs from the RPH diagnostic-CT airway data. If a diagnostic-CT-modality
  Catphan is later required, search TCIA (note: TCIA's current phantom collections are mostly
  radiomics/texture and lack explicit linear-distance ground truth).

## 4. Dataset facts (as fetched)

| Property | Value |
|---|---|
| DICOM slices | 65 |
| In-plane matrix | 512 × 512 |
| Pixel spacing | 0.48828125 mm/pixel |
| Slice thickness | 2.5 mm |
| Modality / vendor | CT (CBCT acquisition) / Varian Medical Systems |

## 5. CTP404 geometric ground truth (measured by pylinac)

- **Nominal node spacing:** 50 mm (four acrylic nodes forming a square; adjacent-pair distances).
- **Geometric Line Average (measured):** **49.9612 mm** (matches the expected ~49.95 mm).
- **Geometry Passed:** **True**
- **Per node-pair line distances (`line_distances_mm`):**

  | Node pair | Distance (mm) |
  |---|---|
  | Top-Horizontal | 49.9484 |
  | Bottom-Horizontal | 49.9885 |
  | Left-Vertical | 49.9897 |
  | Right-Vertical | 49.9183 |

- **Derivable multi-distances:** adjacent node pairs = 50 mm (above); diagonal node pairs ≈ 70.7 mm
  (√2 × 50). This spans the RPH distance scale (L1/L2/L3 = 54.06 / 47.65 / 73.75 mm).
- These node-centroid distances are the truth source for the forthcoming ideal-endpoint
  (third-tier) analysis.

## 6. Non-image object removed (RT Structure Set)

The original pylinac CatPhan504 demo ZIP contained **65 DICOM objects: 64 CT images + 1 RT
Structure Set (RS)**. The RS object is a radiotherapy contour set, not an image — it carries no
PixelData, so VV's importer (which treats every `.dcm` as an image) fails on it with
"PixelData tag missing". Distance measurement does not need RT contours.

The RS object was therefore **moved (not deleted)** to `CTP404/_non_image_objects/` for
traceability; `data/` is now a **pure 64-slice CT image series**.

| Property | Value |
|---|---|
| Moved file | `RS.1.2.246.352.61.4.4629243971856054928.10351809266615445418.dcm` |
| Modality | RTSTRUCT |
| SOPClass | RT Structure Set Storage |
| SOPClassUID | `1.2.840.10008.5.1.4.1.1.481.3` |
| New location | `CTP404/_non_image_objects/` |

**CT series after removal (audited):** 64 CT slices, single SeriesInstanceUID, ImagePositionPatient
z from −81.31 to +76.19 mm, slice spacing uniformly 2.5 mm (std 0, no missing slices),
InstanceNumber 0→63 contiguous. Complete, gapless geometric series for VV import.

## 7. Distribution strategy (data not shipped with the repo)

This is **third-party data**. The pylinac **code** is MIT-licensed, but **redistribution rights
for the demo DICOM data** (externally hosted on a Google Cloud Storage bucket; originally a Varian
CBCT scan) are **not clearly established** — MIT covers the code, not necessarily the data files,
and the upstream rights chain for the scan is unclear. To avoid that uncertainty **without losing
scientific reproducibility**, the 64 DICOM files are **NOT committed to / redistributed with this
repository** (`data/` is git-ignored). Reproducible acquisition instead:

1. **Fetch:** `python3 scripts/fetch_ctp404_demo.py` — downloads the pylinac CatPhan504 demo and
   extracts the DICOM into `data/`. After fetch + RS removal you should have **64 CT DICOM**.
2. **Verify bit-identity:** `python3 scripts/verify_checksums.py --check` — confirms each fetched
   file matches `checksums.txt` (SHA-256). Geometry truth anchor: **49.96 mm** (pylinac CTP404
   Geometric Line Average, nominal 50 mm).

What **is** version-controlled: the fetch/verify/extract scripts, `checksums.txt`, this provenance,
and `node_orientation_map.md`. What is **excluded** (git-ignored): `data/` (the DICOM) and
`analysis/*.png` (the DICOM-derived node figure, which renders actual scan pixels — conservatively
treated as potential redistribution; reproducible via `scripts/extract_ctp404_nodes.py`).

## 8. Status

- [x] pylinac installed; CatPhan504 demo fetched; demo ZIP held 65 DICOM (64 CT + 1 RS).
- [x] Geometry verified: line average 49.96 mm, Geometry Passed = True.
- [x] RS (RT Structure Set) moved to `_non_image_objects/`; `data/` now 64 CT images only.
- [ ] Third-tier (ideal-endpoint) analysis script + write-up — pending (`analysis/` left empty for now).
