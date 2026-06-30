#!/usr/bin/env python3
"""Aniso PHYSICAL-sphere sample + static checks. Renders aniso spheres as true
physical spheres (ellipsoid voxel mask: Z semi = r_mm/sz) so iso & aniso share IDENTICAL
physical shape (a sphere), removing the ellipsoid confound. Centers unchanged -> truth
unchanged. Sample + oblique render only; no full regen, frozen phantom untouched."""
import os, csv
import numpy as np
from collections import defaultdict
from scipy.ndimage import map_coordinates
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import phantom_lib as pl
from sevenseg_dash import place_three_tier
from sevenseg_analysis import seg_offsets

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "baked_label_samples")
R_MM = 1.25                       # physical sphere radius (unchanged from current)
HU_LAB = 1500.0; T, Y = 3, 11


def phys_sphere_voxels(centers, spacing):
    """Voxel set for physical spheres of radius R_MM at integer centers, given spacing.
    iso -> sphere (semi 2.5,2.5,2.5); aniso -> ellipsoid voxel mask (semi 2.5,2.5,1.25)
    that IS a physical sphere."""
    sx, sy, sz = spacing
    rx, ry, rz = R_MM / sx, R_MM / sy, R_MM / sz
    n = int(np.ceil(max(rx, ry, rz))) + 1
    out = []
    for (ci, cj, ck) in centers:
        for di in range(-n, n + 1):
            for dj in range(-n, n + 1):
                for dk in range(-n, n + 1):
                    if (di/rx)**2 + (dj/ry)**2 + (dk/rz)**2 <= 1.0:
                        out.append((ci+di, cj+dj, ck+dk))
    return np.array(out)


def build_single(tid, centers, variant):
    spacing = pl.SPACING_ISO if variant == "ISO" else pl.SPACING_ANISO
    sph = phys_sphere_voxels(centers, spacing)
    # baked labels (voxel-defined, three-tier) — reuse validated placement
    from sevenseg_dash import sphere_voxels as label_occ_sph
    occ = label_occ_sph(centers).copy(); labs = []; tiers = []
    for idx, c in enumerate(centers):
        A, tier, dash = place_three_tier((255-c[0], 255-c[1], c[2]), str(idx+1), T, Y, occ)
        labs.append(A); occ = np.vstack([occ, A]); tiers.append(tier)
    vol = np.full((256, 256, 256), pl.HU_BG, np.float32)
    for ii, jj, kk in sph: vol[ii, jj, kk] = pl.HU_FG
    for A in labs: vol[A[:, 0], A[:, 1], A[:, 2]] = HU_LAB
    noisy = pl.make_noisy(vol)
    return noisy, sph, spacing, tiers


def phys_reformat(vol, spacing, center_vox, yaw, pitch, half_mm=6.0, step_mm=0.15):
    """Physically-correct oblique reformat: sample a tilted plane in mm space."""
    sp = np.array(spacing)
    cen = np.array(center_vox, float) * sp
    a, p = np.radians(yaw), np.radians(pitch)
    def rz(v): return np.array([v[0]*np.cos(a)-v[1]*np.sin(a), v[0]*np.sin(a)+v[1]*np.cos(a), v[2]])
    def rx(v): return np.array([v[0], v[1]*np.cos(p)-v[2]*np.sin(p), v[1]*np.sin(p)+v[2]*np.cos(p)])
    h = rx(rz(np.array([1.0, 0, 0]))); v = rx(rz(np.array([0, 0, 1.0])))
    n = int(2*half_mm/step_mm)+1
    s = np.linspace(-half_mm, half_mm, n); S, Tt = np.meshgrid(s, s)
    P = cen[None, None, :] + S[..., None]*h + Tt[..., None]*v   # mm points
    vx = P / sp                                                 # -> voxel indices
    img = map_coordinates(vol, [vx[..., 0].ravel(), vx[..., 1].ravel(), vx[..., 2].ravel()],
                          order=1, mode="constant", cval=pl.HU_BG)
    return img.reshape(S.shape)


if __name__ == "__main__":
    geo = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"data","synthetic_phantom_geometry.csv"))):
        geo[r["target_id"]].append((int(r["point_index"]), int(r["voxel_i"]),
                                    int(r["voxel_j"]), int(r["voxel_k"])))
    for t in geo: geo[t] = [(i, j, k) for _, i, j, k in sorted(geo[t])]
    tid = "A009"; centers = geo[tid]
    # generate aniso PHYSICAL-sphere sample (+ iso for comparison), save NIfTI
    res = {}
    for variant in ("ISO", "ANI"):
        noisy, sph, spacing, tiers = build_single(tid, centers, variant)
        fn = os.path.join(OUT, f"MCVV-SPH-049-{variant}_physsphere.nii.gz")
        pl.save_nifti(noisy, spacing, fn); res[variant] = (noisy, spacing)
        # truth invariance: centroid vs analytic center
        offs = [np.linalg.norm(pl.intensity_centroid(noisy, c, half=5) - np.array(c, float)) for c in centers]
        print(f"[{variant}] saved {os.path.basename(fn)}  FGvox={len(sph)}  tiers={tiers}  "
              f"max centroid offset={max(offs):.4f} vox")
    # physical oblique reformat of the vertex sphere (P1) for both -> should be circles
    c0 = centers[0]
    fig, ax = plt.subplots(2, 4, figsize=(16, 8))
    cone = [("axial-ish (0,0)", 0, 0), ("yaw30", 30, 0), ("pitch30", 0, 30), ("diag30", 21.4, 21.4)]
    for row, variant in enumerate(("ISO", "ANI")):
        noisy, spacing = res[variant]
        for a, (nm, y, p) in zip(ax[row], cone):
            img = phys_reformat(noisy, spacing, c0, y, p, half_mm=6.0)
            a.imshow(img, cmap="gray", vmin=-200, vmax=1200, origin="lower")
            a.set_title(f"{variant} {nm}", fontsize=9); a.axis("off")
    fig.suptitle("Physical-space oblique reformat of one sphere (P1) — physical sphere => circle on every plane",
                 fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(os.path.join(OUT, "aniso_physsphere_oblique.png"), dpi=130)
    print("rendered oblique reformat png")
