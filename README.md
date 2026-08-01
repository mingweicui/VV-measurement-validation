# VV-measurement-validation — VoxelVision Measurement-Accuracy Validation

Data and tools for a research study validating the **measurement accuracy of VoxelVision** in its *tracked-mode* interaction paradigm for volumetric medical-image measurement (distance / angle / path / perimeter). Built and maintained by **Mingwei Cui**.

Every measurement here was produced with **VoxelVision v1.2.1** — <https://apps.apple.com/app/voxelvision/id6762214194> — on a head-mounted display (Apple Vision Pro, visionOS 26) and a handheld device (iPhone 17 Pro Max, iOS 26). The instrument was therefore invariant across every dataset in this repository.

This container holds **two distinct classes of dataset**, kept separate because their **ownership and redistribution rights differ**:

## Repository layout

The numbered markers ①②③ are the three external-validity tiers of §3 (endpoint ambiguity increases
①→②→③); the bracketed tags are the dual-license classes of §5. The dataset modules are structurally
isomorphic — each carries `data/ measurements/ analysis/ scripts/ README.md` and a blinded
`execution_list*.json`, with module-specific extras (`·`-joined entries share one line below).

```text
VV-measurement-validation/
├── MCVV-SPH/         ① synthetic · geometric truth · large-N   [CC-BY|MIT]
│   ├── data/                 130 NIfTI volumes (100 ISO + 30 ANI)
│   ├── data_nrrd_subset/     NRRD format-portability subset
│   ├── measurements/         on-device VoxelVision CSVs
│   ├── analysis/             truth recompute · TOST · ICC
│   ├── scripts/              deterministic generators + analysis
│   ├── execution_list.json   570-entry blinded sequence ← scripts/
│   ├── README.md  ·  CITATION.cff
├── MCVV-SPH-pilot/   pipeline/gating validation before formal SPH
│   ├── data/  ·  measurements/  ·  analysis/  ·  scripts/
│   ├── gating_checklist.md   go/no-go gates
│   ├── README.md  ·  CITATION.cff
├── CatPhan504-CTP404/   ② real scan · ideal nodes   [3rd-party: fetch only]
│   ├── data/                 CatPhan504 DICOM (fetched, git-ignored)
│   ├── _non_image_objects/   pylinac extraction artifacts
│   ├── measurements/  ·  analysis/  ·  scripts/
│   ├── execution_list_ctp404.json   36-entry blinded ← scripts/
│   ├── checksums.txt  ·  CTP404_data_provenance.md
│   ├── node_orientation_map.md   N1–N4 ↔ orientation
│   ├── README.md
├── MCVV-RPH/         ③ real CT · caliper truth · small-N   [CC-BY|MIT]
│   ├── data/                 CT volumes + caliper reference/photos
│   ├── measurements/  ·  analysis/  ·  scripts/
│   ├── execution_list_rph.json   36-entry blinded ← scripts/
│   ├── Point Scheme.png   endpoint labelling diagram
│   ├── README.md  ·  CITATION.cff
├── tools/            shared code, not a dataset   [MIT]
│   ├── phantom_toolkit/   synthesis lib + frozen data/ (SPH, SPH-pilot)
│   └── paginator/         offline measurement prompter
├── LICENSE-CODE · LICENSE-DATA · CITATION.cff · requirements.txt
└── README.md
```

## 1. Self-built datasets (MCVV namespace — Mingwei Cui, full ownership)

The **MCVV** namespace = **M**ingwei **C**ui + **V**oxel**V**ision. These datasets were created and
owned by the author; their data content is released under CC-BY-4.0 and their code under MIT (see §5).

| Dataset | Full name | Role | Location |
|---|---|---|---|
| **MCVV-SPH** | VoxelVision Synthetic Phantom | synthetic phantoms; large-N internal validity (engine fidelity, cross-condition equivalence, precision/ICC) | [`MCVV-SPH/`](MCVV-SPH/README.md) |
| **MCVV-SPH-pilot** | MCVV-SPH systematic pilot run | pipeline/gating validation (generation → import → localization → placement → measurement → export) before the formal dataset | [`MCVV-SPH-pilot/`](MCVV-SPH-pilot/README.md) |
| **MCVV-RPH** | VoxelVision Real Phantom | real physical (airway-tree) phantom; small-N external validity anchored to independent caliper ground truth | [`MCVV-RPH/`](MCVV-RPH/README.md) |

> Self-built data is released under **CC-BY-4.0** (see [`LICENSE-DATA`](LICENSE-DATA)); the code
> is **MIT** (see [`LICENSE-CODE`](LICENSE-CODE)). Code, metadata, measurements, and analysis are
> version-controlled in git; the bulky imaging volumes are archived on Zenodo — see
> [Obtaining the imaging data](#obtaining-the-imaging-data-zenodo) below. Details in §5.

### Obtaining the imaging data (Zenodo)

The large imaging volumes for the three MCVV datasets are **archived on Zenodo**, not stored in
git: the repository tracks code, metadata, measurements, and analysis, while the bulky `data/`
image volumes are hosted externally and fetched on demand (the same fetch-on-demand model as the
CatPhan tier in §2, but here for self-built data we own and redistribute under CC-BY-4.0).

- **Record:** <https://zenodo.org/records/21029538>
- **Cite (concept DOI, all versions):** [10.5281/zenodo.21029537](https://doi.org/10.5281/zenodo.21029537)
- **License:** CC-BY-4.0

Download each archive from the record and unpack its contents into the matching dataset's
`data/` directory:

| Archive | Unpack into | How |
|---|---|---|
| `MCVV-RPH.zip` | `MCVV-RPH/data/` | download → unzip |
| `MCVV-SPH-pilot.zip` | `MCVV-SPH-pilot/data/` | download → unzip |
| `MCVV-SPH.zip` (20 parts) | `MCVV-SPH/data/` | download all parts → merge → unzip |

`MCVV-SPH.zip` was split into 20 parts for upload. Download `MCVV-SPH.zip.part00` …
`MCVV-SPH.zip.part19` into one folder, then reassemble and verify before unzipping:

```bash
cat MCVV-SPH.zip.part* > MCVV-SPH.zip     # the part* glob sorts 00..19 → correct order
md5 MCVV-SPH.zip                          # macOS;  Linux: md5sum MCVV-SPH.zip
# expected md5: d2f982947b927e2aa196b225cf9f6316
unzip MCVV-SPH.zip                        # then place the extracted contents into MCVV-SPH/data/
```

After unpacking, each dataset's `data/` holds the image volumes its README references, and the
per-dataset analysis can be reproduced (see each dataset's **Reproduce** section).

## 2. External public dataset (third-party ownership — referenced, not owned)

| Dataset | Source | Ownership / license |
|---|---|---|
| **[CatPhan504-CTP404](CatPhan504-CTP404/README.md)** | pylinac CatPhan504 demo (The Phantom Laboratory **Catphan® 504**, Varian CBCT scan) | third-party; pylinac **code** is MIT, but **redistribution rights for the demo DICOM data are not clearly established** |

Because the data's redistribution rights are unclear, the **DICOM files are NOT redistributed with
this repository**. Reproducible acquisition is provided instead via a **fetch script + SHA-256
checksums** — fetch the data locally, then verify bit-identity. Only the fetch/verify/analysis
**scripts** (plus checksums and provenance) are version-controlled; the `data/` directory is
git-ignored. See [`CatPhan504-CTP404/CTP404_data_provenance.md`](CatPhan504-CTP404/CTP404_data_provenance.md)
and [`CatPhan504-CTP404/checksums.txt`](CatPhan504-CTP404/checksums.txt).

## 3. Three-level external-validity gradient

The datasets form a deliberate gradient of endpoint ambiguity:

1. **MCVV-SPH** (synthetic, geometric truth) → engine geometric fidelity, sub-millimeter.
2. **CatPhan504-CTP404** (real scan, ideal unambiguous node centroids) → ideal-endpoint trueness.
3. **MCVV-RPH** (real CT, anatomical-like features) → real-endpoint judgment under an independent
   physical (caliper) standard.

The middle (external) tier makes the MCVV-RPH endpoint behavior an *ideal-vs-real endpoint*
contrast by design, rather than an isolated finding.

## 4. Tools

- [`tools/paginator/`](tools/paginator/README.md) — offline, single-file measurement prompter
  (modes: SPH-Pilot / SPH / CTP404 / RPH; no coordinates, no truth leakage).
- [`tools/phantom_toolkit/`](tools/phantom_toolkit/README.md) — vendored shared library used by the
  MCVV-SPH and MCVV-SPH-pilot generators (truth functions, voxelization, baked-label rendering).

Tools are not a dataset and carry no dataset prefix.

## 5. License

This repository is **dual-licensed**:

- **Code** — all `scripts/` and `tools/` — **MIT**. See [`LICENSE-CODE`](LICENSE-CODE).
- **Self-built dataset content** (MCVV-SPH / MCVV-SPH-pilot / MCVV-RPH — `data/`,
  `measurements/`, `analysis/`, `execution_list*.json`, caliper ground-truth) —
  **CC-BY-4.0**. See [`LICENSE-DATA`](LICENSE-DATA). Attribution is satisfied by the
  academic citation in [`CITATION.cff`](CITATION.cff).
- **External dataset** (CatPhan504-CTP404) — third-party data, **not redistributed** here
  (fetch script + checksums); governed by its original upstream license. See
  [`CatPhan504-CTP404/README.md`](CatPhan504-CTP404/README.md).
