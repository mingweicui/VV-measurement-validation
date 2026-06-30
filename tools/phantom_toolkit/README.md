# phantom_toolkit — Shared synthesis toolkit

**Part of:** [VV-measurement-validation](../../README.md)

## Purpose

A small, self-contained library of the primitives used to **generate** the synthetic
phantom datasets. It is a shared dependency of the [MCVV-SPH](../../MCVV-SPH/README.md)
and [MCVV-SPH-pilot](../../MCVV-SPH-pilot/README.md) generation scripts, vendored here so
the repository is fully self-contained (no reference to any external toolchain).

It is a **library, not a tier** — it produces no results of its own. It is consumed by
adding this directory to `sys.path`, exactly as the generators do:

```python
TOOLKIT = os.path.join(repo_root, "tools", "phantom_toolkit")
sys.path.insert(0, TOOLKIT)
import phantom_lib as pl
from sevenseg_analysis import seg_offsets
from sevenseg_dash import combined_face
import aniso_physsphere as physsphere
```

## Modules

| Module | Role |
|---|---|
| `phantom_lib.py` | Shared primitives: rotation-invariant truth functions (`truth_distance/angle/path/perimeter`), voxel-spacing constants (`SPACING_ISO/ANISO`), HU/noise constants |
| `sevenseg_analysis.py` | Seven-segment baked-label glyph geometry (segment offsets for the double-oblique cone) |
| `sevenseg_dash.py` | Three-tier label placement (above → left `8-` → right `-8`) around a sphere |
| `aniso_physsphere.py` | Physical-sphere voxelization (`phys_sphere_voxels`); anisotropic volumes are rendered as true physical spheres so ISO/ANI share identical physical shape |

## Data

`data/` holds the **frozen source geometry/truth** the synthetic generator reads:

- `synthetic_phantom_geometry.csv` — per-target sphere-center voxel coordinates.
- `synthetic_ground_truth.csv` — per-target type/metadata (truth scalars are recomputed
  downstream from geometry, never read from here by the blinded acquisition).

These paths are resolved relative to the module location, so the toolkit works regardless
of the current working directory.

## Dependencies

`numpy`, `scipy`. `aniso_physsphere.py` additionally imports `matplotlib` (used only by its
`__main__` sample/render block; not required for `phys_sphere_voxels`).

## Licensing

Code — MIT. See [`../../LICENSE-CODE`](../../LICENSE-CODE). The two frozen source CSVs in
`data/` are dataset content of MCVV-SPH, under CC-BY-4.0 ([`../../LICENSE-DATA`](../../LICENSE-DATA)).
