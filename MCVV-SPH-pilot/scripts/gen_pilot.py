#!/usr/bin/env python3
"""Self-contained systematic pilot-run generator (MCVV-SPH-pilot).

Generates 4 purpose-built pilot-run targets (PILOT-01..04), NOT part of the 100 formal
targets and NOT in the formal metadata. Coverage: 4 types x 4 conditions x 3 label tiers.
Formal generation spec applied: single-target 256^3, physical sphere r_mm=1.25, noisy B,
physical-isotropic aniso (ellipsoid sphere + PSF sigma_z=0.4 + label k halved to ~7vox +
k-gaps physically halved), baked three-tier 7-seg labels, zero contact.

Isolation: this script + its data live under MCVV-SPH-pilot/ and do NOT reference MCVV-SPH
data/scripts. It imports only the vendored shared toolkit (tools/phantom_toolkit/), the
same shared code the paginator tool draws on — no formal-dataset coupling.
Outputs NIfTI + pilot_sequence.json into ../data/. Deterministic.
"""
from __future__ import annotations
import os, sys, csv, json
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLKIT = os.path.abspath(os.path.join(HERE, "..", "..", "tools", "phantom_toolkit"))
sys.path.insert(0, TOOLKIT)                        # vendored shared toolkit
import phantom_lib as pl
from sevenseg_analysis import seg_offsets
from sevenseg_dash import combined_face
import aniso_physsphere as physsphere

DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
R, YJ, HU_LAB, CLEAR = 2.5, 11, 1500.0, 2.0
ANI_KEXT = 7                                        # aniso label k-extent (physically halved)


def glyph_face(digit, variant, side):
    """(face px set in (i=dx,k=dz), W, H, sphere_side_x). side: None=above / 'left' / 'right'.
    aniso halves k to ANI_KEXT (physical-equal label)."""
    if side is None:
        px, W, H = seg_offsets(digit, 3); ssx = None
    else:
        px, W, H, _tw, ssx = combined_face(digit, 3, side)
    if variant == "ANI":
        px = {(dx, int(round(dz * (ANI_KEXT - 1) / (H - 1)))) for (dx, dz) in px}
        H = max(z for _, z in px) + 1
    return px, W, H, ssx


def _vox(px, base_x, kb, vj):
    arr = []
    for (dx, dz) in px:
        gx, gk = base_x + dx, kb + dz
        for jt in range(-(YJ // 2), YJ // 2 + 1):
            a = (255 - gx, 255 - (vj + jt), gk)
            if not all(0 <= v < 256 for v in a):
                return None
            arr.append(a)
    return arr


def place_tiered(svv, digit, variant, occupied):
    """Three-tier: above (no dash) -> left ('8-') -> right ('-8'). Never below. k-gaps
    physically halved for aniso. Returns (voxels, tier, dash)."""
    vi, vj, vk = svv
    tree = cKDTree(occupied) if len(occupied) else None
    gap_up = 6 if variant == "ISO" else 3
    rr = int(round(R)); side_gap = 5
    def clear(arr):
        return tree is None or cKDTree(occupied).query(np.array(arr), k=1)[0].min() >= CLEAR
    # ABOVE
    px, W, H, _ = glyph_face(digit, variant, None)
    for dk in range(0, 80, 2):
        for di in (0, 2, -2, 4, -4, 6, -6):
            arr = _vox(px, vi + di - W // 2, vk + rr + gap_up + dk, vj)
            if arr and clear(arr):
                return np.array(arr), "above", "none"
    # LEFT (dash right '8-')  /  RIGHT (dash left '-8')
    for side, tier, dash in (("left", "left", "dash-right(8-)"), ("right", "right", "dash-left(-8)")):
        px, W, H, ssx = glyph_face(digit, variant, side)
        for push in range(0, 60, 2):
            for vn in (0, 2, -2, 4, -4):
                if side == "left":
                    ssx_t = vi - rr - side_gap - push
                else:
                    ssx_t = vi + rr + side_gap + push
                arr = _vox(px, ssx_t - ssx, vk - H // 2 + vn, vj)
                if arr and clear(arr):
                    return np.array(arr), tier, dash
    return None, "FAIL", "none"


# ---- pilot-run target geometries (purpose-built to trigger tiers; pipeline test, not
#      bound by measurement-validity constraints like angle L_min) ----
TARGETS = {
    "PILOT-01": dict(type="distance", paired=False, cond="C1", variant="ISO",
                      want="above",
                      pts=[(108, 120, 112), (146, 150, 140)]),
    "PILOT-02": dict(type="angle", paired=True, cond="C2", variant="ANI",
                      want="left",            # all spheres high-k (above fails) + left room
                      pts=[(128, 128, 245), (128, 178, 245), (178, 128, 245)]),  # vertex first
    "PILOT-03": dict(type="path", paired=True, cond="C3", variant="ISO",
                      want="right",           # all spheres high-i (left fails) + high-k
                      pts=[(238, 100, 238), (238, 122, 240), (238, 144, 242),
                           (238, 166, 239), (238, 188, 241)]),
    "PILOT-04": dict(type="perimeter", paired=True, cond="C4", variant="ISO",
                      want="above",
                      pts=[(112, 120, 114), (132, 122, 116), (138, 142, 113),
                           (120, 152, 117), (106, 138, 115)]),
}
# Pilot upgraded to DUAL-PLATFORM full-link validation. Condition (C1-C4)
# semantics are STRIPPED — pilot validates only the software link (prompter -> VV -> markers ->
# export -> analysis), not condition-equivalence. Each of the 4 phantoms is run on BOTH platforms,
# giving 2 platforms x 4 types = 8 sequence entries. The 4 PILOT NIfTI phantoms are REUSED (this
# change does not regenerate them); only the sequence labelling changed.
PLATFORMS = ["visionOS", "iOS"]
def pilot_batch(platform): return "pilot-vision" if platform == "visionOS" else "pilot-ios"
CONNECT = {
    "distance": "Place 2 markers in order — the segment between them.",
    "angle": "Place 3 markers in order; point 2 is the VERTEX, points 1 & 3 the ray ends.",
    "path": "Place markers in order — OPEN polyline (do NOT close last→first).",
    "perimeter": "Place markers in order around a CLOSED loop (last connects to point 1)."}
ROLES = {"distance": lambda n: ["endpoint"]*n,
         "angle": lambda n: ["vertex"]+["arm_endpoint"]*(n-1),
         "path": lambda n: ["start"]+["vertex"]*(n-1),
         "perimeter": lambda n: ["start"]+["vertex"]*(n-1)}
TRUTHFN = {"distance": pl.truth_distance, "angle": pl.truth_angle,
           "path": pl.truth_path, "perimeter": pl.truth_perimeter}


def layer2_order(typ, n, rng):
    if typ == "distance":
        return [1, 0] if rng.random() < 0.5 else [0, 1]
    if typ == "angle":
        arms = [2, 1] if rng.random() < 0.5 else [1, 2]
        return [arms[0], 0, arms[1]]              # vertex (idx0) stays middle
    seq = list(range(n))
    if typ == "path":
        return seq[::-1] if rng.random() < 0.5 else seq
    start = int(rng.integers(n)); seq = [(start + k) % n for k in range(n)]
    return [seq[0]] + seq[1:][::-1] if rng.random() < 0.5 else seq


def build(name, spec):
    variant = spec["variant"]; centers = spec["pts"]
    spacing = pl.SPACING_ISO if variant == "ISO" else pl.SPACING_ANISO
    sph = physsphere.phys_sphere_voxels(centers, spacing)
    occ = sph.copy(); labs = []; tiers = []
    for idx, c in enumerate(centers):
        A, tier, dash = place_tiered((255 - c[0], 255 - c[1], c[2]), str(idx + 1), variant, occ)
        if A is None:
            raise RuntimeError(f"{name}: label placement failed at P{idx+1}")
        labs.append(A); occ = np.vstack([occ, A]); tiers.append(tier)
    vol = np.full((256, 256, 256), pl.HU_BG, np.float32)
    for ii, jj, kk in sph: vol[ii, jj, kk] = pl.HU_FG
    for A in labs: vol[A[:, 0], A[:, 1], A[:, 2]] = HU_LAB
    sigma = (0.8, 0.8, 0.8) if variant == "ISO" else (0.8, 0.8, 0.4)
    noisy = gaussian_filter(vol, sigma=sigma) + \
        np.random.default_rng(pl.NOISE_SEED).normal(0, pl.NOISE_SD_HU, vol.shape).astype(np.float32)
    return noisy, sph, labs, tiers, spacing


def main():
    seq = []; base_entries = []; report = []
    rng = np.random.default_rng(20260615)
    paired_alignment = None
    for name, spec in TARGETS.items():
        files = [(name, spec["variant"], spec["cond"])]
        # paired angle PILOT-02: also emit ISO to validate pairing alignment (mismatch 0)
        if name == "PILOT-02":
            files = [(name, "ISO", None), (name, "ANI", "C2")]
        built = {}
        for fname, variant, cond in files:
            s2 = dict(spec); s2["variant"] = variant
            noisy, sph, labs, tiers, spacing = build(fname, s2)
            fn = os.path.join(DATA, f"{name}-{variant}.nii.gz")
            pl.save_nifti(noisy, spacing, fn)
            built[variant] = (noisy, sph, labs, tiers, spacing)
            # self-check: centroid vs analytic center
            cents = np.array([pl.intensity_centroid(noisy, c, half=3) for c in spec["pts"]])
            coff = float(np.max(np.linalg.norm(cents - np.array(spec["pts"], float), axis=1)))
            gls = float(cKDTree(sph).query(np.vstack(labs), k=1)[0].min())
            gll = min([float(cKDTree(labs[a]).query(labs[b], k=1)[0].min())
                       for a in range(len(labs)) for b in range(a+1, len(labs))], default=99.0)
            truth = TRUTHFN[spec["type"]](np.array(spec["pts"], float), spacing)
            report.append((f"{name}-{variant}", spec["type"], tiers, round(coff, 4),
                           round(gls, 2), round(gll, 2), round(truth, 3)))
        # pairing alignment iso vs aniso (same voxel sphere CENTERS)
        if name == "PILOT-02":
            ci = np.array([pl.intensity_centroid(built["ISO"][0], c, half=3) for c in spec["pts"]])
            ca = np.array([pl.intensity_centroid(built["ANI"][0], c, half=3) for c in spec["pts"]])
            paired_alignment = float(np.max(np.linalg.norm(ci - ca, axis=1)))
        # sequence entry (uses the measured condition's variant)
        mv = spec["variant"]; _, _, labs, tiers, _ = built[mv]
        n = len(spec["pts"]); order = layer2_order(spec["type"], n, rng)
        typ = spec["type"]
        pts_seq = []
        for pos, idx in enumerate(order):
            if typ == "angle":
                role = "vertex" if idx == 0 else ""        # geometric vertex (baked P1)
            elif typ in ("path", "perimeter"):
                role = "start" if pos == 0 else ""         # procedural: first placed = start
            else:
                role = ""
            pts_seq.append({"n": pos + 1, "label": f"P{idx+1}", "role": role,
                            "tier": tiers[idx]})
        # Condition stripped. Collect a platform-agnostic base entry per phantom; expand
        # to both platforms below. points order + tier preserved (link validation covers 3 tiers).
        base_entries.append({"id": name, "type": spec["type"],
                             "file": f"{name}-{mv}.nii.gz", "n_points": n,
                             "connect": CONNECT[spec["type"]], "points": pts_seq})
    # expand to 2 platforms x 4 types = 8 entries, ordered visionOS block then iOS block
    sq = 0
    for platform in PLATFORMS:
        for be in base_entries:
            sq += 1
            seq.append({"id": be["id"], "type": be["type"], "platform": platform,
                        "batch": pilot_batch(platform),
                        "label": f"pilot · {platform} · {be['type']}",
                        "file": be["file"], "n_points": be["n_points"],
                        "connect": be["connect"], "points": be["points"], "seq": sq})
    json.dump(seq, open(os.path.join(DATA, "pilot_sequence.json"), "w"),
              ensure_ascii=False, indent=1)

    print("=== pilot-run generation self-check ===")
    print(f"{'file':18s} {'type':10s} {'tiers':28s} {'cOff':6s} {'L-S':5s} {'L-L':6s} truth")
    for r in report:
        print(f"{r[0]:18s} {r[1]:10s} {str(r[2]):28s} {r[3]:<6} {r[4]:<5} {r[5]:<6} {r[6]}")
    print(f"\npaired alignment (PILOT-02 iso vs aniso centroid mismatch) = {paired_alignment:.2e} vox")
    # coverage
    types = {s['type'] for s in TARGETS.values()}
    conds = {s['cond'] for s in TARGETS.values()}
    achieved_tiers = set()
    for r in report: achieved_tiers.update(r[2])
    want = {n: TARGETS[n]['want'] for n in TARGETS}
    got = {r[0].split('-ISO')[0].split('-ANI')[0]: r[2] for r in report}
    print(f"coverage: types={sorted(types)} conds={sorted(conds)} tiers={sorted(achieved_tiers)}")
    print(f"tier targets met: {[(n, want[n], got[n][0] if got[n] else '?') for n in TARGETS]}")
    print(f"wrote {len([f for f in os.listdir(DATA) if f.endswith('.nii.gz')])} NIfTI + pilot_sequence.json to {DATA}")


if __name__ == "__main__":
    main()
