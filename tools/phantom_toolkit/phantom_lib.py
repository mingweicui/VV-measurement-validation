"""
phantom_lib.py — Shared primitives for the VV synthetic phantom toolchain.

Responsibilities
----------------
1. Render solid spheres (clean A) and apply PSF blur + noise (B) — geometry-preserving.
2. Compute rotation-invariant analytic ground truth (distance / angle / path / perimeter).
3. Export volumes as RAS NIfTI (.nii.gz) and RAS NRRD with matching geometry.
4. Verification helpers: centroid offset, cross-format equivalence, plane fitting.

Coordinate convention (verified on real VV hardware, see probe_validation_results.md)
--------------------------------------------------------------------------------------
Generation side writes RAS with origin (0,0,0):
    world(i,j,k) = (sx*i, sy*j, sz*k)   [Right, Anterior, Superior], all-positive diagonal.
VV normalizes RAS -> LPS by flipping i and j (det = +1, true rotation, handedness kept).
All ground truth is expressed ONLY as rotation-invariant scalars, so it is fully decoupled
from the RAS/LPS convention. Voxel coordinates exist purely as construction geometry, never
as truth.

Units: HU for intensity, voxel index for coords, mm/deg for physical truth.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
import nibabel as nib
import nrrd

# ---------------------------------------------------------------------------
# Global phantom constants (single source of truth)
# ---------------------------------------------------------------------------
VOL_SHAPE = (256, 256, 256)          # 256^3
HU_FG = 1000.0                       # solid sphere foreground
HU_BG = -1000.0                      # background
SPHERE_RADIUS_VOX = 2.5              # solid sphere radius in voxels
EDGE_MARGIN_VOX = 8                  # keep sphere centers this far from each face

# Version B (noisy/blurred) parameters — identical to probe validation that
# achieved max centroid offset 0.0324 vox (< 0.1) on the toolchain probe.
PSF_SIGMA_VOX = 0.8                  # Gaussian PSF / PVE
NOISE_SD_HU = 50.0                   # additive Gaussian noise SD
NOISE_SEED = 20260611               # fixed RNG seed for noise reproducibility

# Geometry RNG seed (target layout) — fixed for deterministic reproduction.
LAYOUT_SEED = 20260612

# Truth-value RNG seed (nominal target magnitudes) — fixed so the objectified,
# pattern-free value schedule is reproducible and independent of placement RNG.
VALUE_SEED = 20260613

# Spacings (mm). Aniso doubles z (k axis) only.
SPACING_ISO = (0.5, 0.5, 0.5)
SPACING_ANISO = (0.5, 0.5, 1.0)

# Localization uncertainty = iso voxel-space diagonal (direction-invariant single-voxel
# positioning ambiguity), used for the angle error-propagation bound. = sqrt(0.5^2 * 3).
SIGMA_LOC_MM = float(np.sqrt(sum(s * s for s in SPACING_ISO)))   # 0.8660 mm

# Angle target minimum arm length (hard constraint of the phantom design).
ANGLE_LMIN_MM = 40.0


def angle_uncertainty_deg(L_min_mm, sigma_mm=SIGMA_LOC_MM):
    """First-order conservative angle uncertainty from endpoint localization sigma and
    the shorter arm length: Delta-theta ~= sqrt(2)*sigma/L (deg). See
    audits/angle-error-propagation-reference.md (derived from GUM/Taylor first-order
    propagation; Monte-Carlo-confirmed upper bound)."""
    return float(np.sqrt(2.0) * sigma_mm / L_min_mm * 180.0 / np.pi)

# Minimum center-to-center separation between ANY two spheres (voxels).
# 5 mm distance target => 10 vox; blur reach ~r + 3 sigma = 2.5 + 2.4 = 4.9 vox
# per sphere, so 10 vox keeps blurred tails just non-overlapping. Verified
# empirically by the centroid-offset self-check.
MIN_SPHERE_GAP_VOX = 10.0

# Planarity threshold: a multi-vertex target is "non-coplanar" if the max
# vertex deviation from its best-fit plane exceeds this (voxels).
PLANARITY_THRESH_VOX = 6.0


# ---------------------------------------------------------------------------
# Geometry data model
# ---------------------------------------------------------------------------
@dataclass
class Target:
    """A single measurement target = an ordered list of integer voxel points."""
    target_id: str
    ttype: str                       # 'distance' | 'angle' | 'path' | 'perimeter'
    points: np.ndarray               # (n,3) int voxel coords (RAS index order i,j,k)
    orientation_class: str = ""      # detailed class (see classify_orientation)
    coplanar: bool = False           # True = degenerate control (axis/plane aligned)
    zone: str = ""                   # navigation zone label
    in_paired_subset: bool = False
    nominal: float = 0.0             # design target value (for bookkeeping only)

    def centers(self) -> np.ndarray:
        return self.points.astype(float)


# ---------------------------------------------------------------------------
# Analytic ground-truth computations (rotation-invariant scalars)
# ---------------------------------------------------------------------------
def _world(points: np.ndarray, spacing) -> np.ndarray:
    """Voxel index -> RAS world mm (origin 0). Scalars below are invariant to
    the all-positive vs flipped-axis choice, so any consistent frame works."""
    return points.astype(float) * np.asarray(spacing, dtype=float)


def truth_distance(points, spacing) -> float:
    w = _world(points, spacing)
    return float(np.linalg.norm(w[1] - w[0]))


def truth_angle(points, spacing) -> float:
    """points = [vertex, rayA_end, rayB_end]; returns interior angle at vertex (deg)."""
    w = _world(points, spacing)
    a = w[1] - w[0]
    b = w[2] - w[0]
    cosang = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
    cosang = float(np.clip(cosang, -1.0, 1.0))
    return float(np.degrees(np.arccos(cosang)))


def truth_path(points, spacing) -> float:
    w = _world(points, spacing)
    return float(np.sum(np.linalg.norm(np.diff(w, axis=0), axis=1)))


def truth_perimeter(points, spacing) -> float:
    w = _world(points, spacing)
    closed = np.vstack([w, w[0]])
    return float(np.sum(np.linalg.norm(np.diff(closed, axis=0), axis=1)))


TRUTH_FN = {
    "distance": truth_distance,
    "angle": truth_angle,
    "path": truth_path,
    "perimeter": truth_perimeter,
}
TRUTH_UNIT = {"distance": "mm", "angle": "deg", "path": "mm", "perimeter": "mm"}


def compute_truth(target: Target, spacing) -> float:
    return TRUTH_FN[target.ttype](target.points, spacing)


# ---------------------------------------------------------------------------
# Orientation / coplanarity classification
# ---------------------------------------------------------------------------
def _plane_max_deviation(points: np.ndarray) -> float:
    """Max distance of points from their best-fit plane (voxels). 0 if <3 pts."""
    p = points.astype(float)
    if len(p) < 3:
        return 0.0
    c = p.mean(axis=0)
    u, s, vh = np.linalg.svd(p - c)
    normal = vh[-1]
    return float(np.max(np.abs((p - c) @ normal)))


def classify_orientation(target: Target) -> tuple[str, bool]:
    """Return (orientation_class, coplanar_degenerate_flag)."""
    p = target.points.astype(float)
    if target.ttype == "distance":
        d = np.abs(p[1] - p[0])
        nz = np.count_nonzero(d > 1e-9)
        if nz == 1:
            axis = "XYZ"[int(np.argmax(d))]
            return f"axis_aligned_{axis}", True
        if nz == 2:
            return "planar_oblique", False
        return "double_oblique", False
    if target.ttype == "angle":
        a = p[1] - p[0]
        b = p[2] - p[0]
        # plane normal of the triangle
        normal = np.cross(a, b)
        n_nz = np.count_nonzero(np.abs(normal) > 1e-9)
        ray_axis = (np.count_nonzero(np.abs(a) > 1e-9) == 1 or
                    np.count_nonzero(np.abs(b) > 1e-9) == 1)
        # plane is a coordinate plane if normal aligned to one axis
        plane_axis_aligned = n_nz == 1
        if plane_axis_aligned or ray_axis:
            return "planar_axis", True
        return "double_oblique", False
    # path / perimeter
    dev = _plane_max_deviation(p)
    if dev <= PLANARITY_THRESH_VOX:
        return "coplanar", True
    return "non_coplanar", False


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def render_clean(targets: list[Target], shape=VOL_SHAPE,
                 radius=SPHERE_RADIUS_VOX) -> np.ndarray:
    """Render solid spheres centered at integer voxels. Symmetric => exact centroids."""
    vol = np.full(shape, HU_BG, dtype=np.float32)
    r2 = radius * radius
    rr = int(np.ceil(radius)) + 1
    for t in targets:
        for c in t.points:
            ci, cj, ck = int(c[0]), int(c[1]), int(c[2])
            i0, i1 = max(0, ci - rr), min(shape[0], ci + rr + 1)
            j0, j1 = max(0, cj - rr), min(shape[1], cj + rr + 1)
            k0, k1 = max(0, ck - rr), min(shape[2], ck + rr + 1)
            ii, jj, kk = np.meshgrid(
                np.arange(i0, i1), np.arange(j0, j1), np.arange(k0, k1),
                indexing="ij")
            d2 = (ii - ci) ** 2 + (jj - cj) ** 2 + (kk - ck) ** 2
            mask = d2 <= r2
            sub = vol[i0:i1, j0:j1, k0:k1]
            sub[mask] = HU_FG
            vol[i0:i1, j0:j1, k0:k1] = sub
    return vol


def make_noisy(clean: np.ndarray, sigma=PSF_SIGMA_VOX, noise_sd=NOISE_SD_HU,
               seed=NOISE_SEED) -> np.ndarray:
    """Version B: Gaussian PSF blur (symmetric, geometry-preserving) + fixed-seed
    Gaussian noise. Matches probe validation parameters."""
    from scipy.ndimage import gaussian_filter
    blurred = gaussian_filter(clean.astype(np.float32), sigma=sigma)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, noise_sd, size=clean.shape).astype(np.float32)
    return blurred + noise


# ---------------------------------------------------------------------------
# Export: RAS NIfTI + RAS NRRD (matching geometry)
# ---------------------------------------------------------------------------
def ras_affine(spacing) -> np.ndarray:
    sx, sy, sz = spacing
    aff = np.diag([sx, sy, sz, 1.0]).astype(float)  # RAS+, origin 0
    return aff


def save_nifti(vol: np.ndarray, spacing, path: str, dtype=np.int16):
    data = np.rint(vol).astype(dtype)
    img = nib.Nifti1Image(data, ras_affine(spacing))
    img.header.set_xyzt_units("mm")
    nib.save(img, path)


def save_nrrd(vol: np.ndarray, spacing, path: str, dtype=np.int16):
    data = np.rint(vol).astype(dtype)
    sx, sy, sz = spacing
    header = {
        "type": "short",
        "dimension": 3,
        "space": "right-anterior-superior",
        "sizes": np.array(data.shape),
        "space directions": np.diag([sx, sy, sz]).astype(float),
        "kinds": ["domain", "domain", "domain"],
        "endian": "little",
        "encoding": "gzip",
        "space origin": np.array([0.0, 0.0, 0.0]),
    }
    nrrd.write(path, data, header)


# ---------------------------------------------------------------------------
# Verification helpers
# ---------------------------------------------------------------------------
def intensity_centroid(vol: np.ndarray, center, half=6, thresh=0.0) -> np.ndarray:
    """Intensity-weighted centroid in a local window around an integer center.
    Voxels below `thresh` HU are excluded; weights shifted to be non-negative."""
    ci, cj, ck = (int(round(x)) for x in center)
    i0, i1 = max(0, ci - half), min(vol.shape[0], ci + half + 1)
    j0, j1 = max(0, cj - half), min(vol.shape[1], cj + half + 1)
    k0, k1 = max(0, ck - half), min(vol.shape[2], ck + half + 1)
    sub = vol[i0:i1, j0:j1, k0:k1]
    ii, jj, kk = np.meshgrid(
        np.arange(i0, i1), np.arange(j0, j1), np.arange(k0, k1), indexing="ij")
    mask = sub >= thresh
    if not np.any(mask):
        return np.array([np.nan, np.nan, np.nan])
    w = (sub[mask] - thresh)
    w = np.clip(w, 0, None)
    if w.sum() <= 0:
        return np.array([np.nan, np.nan, np.nan])
    cx = np.sum(ii[mask] * w) / w.sum()
    cy = np.sum(jj[mask] * w) / w.sum()
    cz = np.sum(kk[mask] * w) / w.sum()
    return np.array([cx, cy, cz])


def all_centers(targets: list[Target]) -> np.ndarray:
    return np.vstack([t.points for t in targets]).astype(float)


def min_pairwise_gap(targets: list[Target]) -> float:
    c = all_centers(targets)
    from scipy.spatial.distance import pdist
    return float(np.min(pdist(c)))


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
