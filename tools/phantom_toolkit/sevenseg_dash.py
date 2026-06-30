#!/usr/bin/env python3
"""Three-tier label placement (above -> left '8-' -> right '-8') with a baked
direction dash, plus all-target feasibility. The dash sits on the sphere-side of the
digit (points at the sphere). Spheres are NEVER moved (no translate/rotate);
only the label adapts. Labels never go below (VV marker label lives there).

Frozen phantom untouched; analysis + sample renders; deterministic; labels never touch
spheres (truth preserved).
"""
from __future__ import annotations
import os, csv
import numpy as np
from collections import defaultdict
from scipy.spatial import cKDTree
from sevenseg_analysis import seg_offsets, sphere_voxels

R = 2.5
GAP_UP = 6        # gap sphere-surface -> glyph bottom (above)
SIDE_GAP = 5      # gap sphere-surface -> dash near edge (side)
DASH_GAP = 3      # gap between dash and digit
CLEAR = 2.0       # required min voxel distance label<->(sphere|other label)


def dash_cols(t):
    return 2 * t                      # dash width (vox); height = t (stroke), mid-height


def combined_face(digit, t, side):
    """Face pixels (x,z) for 'digit + dash' on the given side, plus sphere_side_x (the x
    column nearest the sphere) for anchoring. side='left'  -> '8-' (dash right of digit);
    side='right' -> '-8' (dash left of digit)."""
    dpx, W, H = seg_offsets(digit, t)
    Dw = dash_cols(t)
    z0 = (H - t) // 2                                  # dash vertical band (mid-height)
    px = set()
    if side == "left":      # 8-
        for (dx, dz) in dpx: px.add((dx, dz))
        x_dash = W + DASH_GAP
        for ax in range(Dw):
            for az in range(t): px.add((x_dash + ax, z0 + az))
        sphere_side_x = x_dash + Dw - 1                # rightmost (nearest sphere)
        total_w = x_dash + Dw
    else:                   # -8
        for ax in range(Dw):
            for az in range(t): px.add((ax, z0 + az))
        x_dig = Dw + DASH_GAP
        for (dx, dz) in dpx: px.add((x_dig + dx, dz))
        sphere_side_x = 0                              # leftmost (nearest sphere)
        total_w = x_dig + W
    return px, W, H, total_w, sphere_side_x


def _arr(vi, vj, vk):
    return (255 - vi, 255 - vj, vk)


def _voxels(face, Y, ic_shift, kbot, svj, sphere_side=None):
    """face: set of (x,z) in label-local coords; map to array voxels. x->vv_i via shift,
    z->vv_k via kbot. Extrude +-Y/2 in j around svj."""
    out = []
    for (x, z) in face:
        vi = x + ic_shift
        vk = kbot + z
        for jt in range(-(Y // 2), Y // 2 + 1):
            a = _arr(vi, svj + jt, vk)
            if not (0 <= a[0] < 256 and 0 <= a[1] < 256 and 0 <= a[2] < 256):
                return None
            out.append(a)
    return out


def try_above(svv, digit, t, Y, tree):
    px, W, H = seg_offsets(digit, t)
    vi, vj, vk = svv
    any_in = False
    for dk in range(0, 90, 2):
        for di in (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10, 12, -12):
            kbot = vk + int(round(R)) + GAP_UP + dk
            shift = (vi + di) - W // 2
            v = _voxels(px, Y, shift, kbot, vj)
            if v is None:
                continue
            any_in = True
            A = np.array(v)
            if tree is not None and tree.query(A, k=1)[0].min() < CLEAR:
                continue
            return A
    return ("OOB" if not any_in else "CROWD")


def try_side(svv, digit, t, Y, tree, side):
    face, W, H, total_w, ssx = combined_face(digit, t, side)
    vi, vj, vk = svv
    any_in = False
    for push in range(0, 60, 2):                         # push further from sphere
        for dz in (0, 2, -2, 4, -4, 6, -6):              # small vertical nudge
            if side == "left":
                ssx_target = vi - (int(round(R)) + SIDE_GAP) - push
            else:
                ssx_target = vi + (int(round(R)) + SIDE_GAP) + push
            shift = ssx_target - ssx
            kbot = vk - H // 2 + dz
            v = _voxels(face, Y, shift, kbot, vj)
            if v is None:
                continue
            any_in = True
            A = np.array(v)
            if tree is not None and tree.query(A, k=1)[0].min() < CLEAR:
                continue
            return A
    return ("OOB" if not any_in else "CROWD")


def place_three_tier(svv, digit, t, Y, occupied):
    tree = cKDTree(occupied) if len(occupied) else None
    a = try_above(svv, digit, t, Y, tree)
    if isinstance(a, np.ndarray): return a, "above", "none"
    l = try_side(svv, digit, t, Y, tree, "left")
    if isinstance(l, np.ndarray): return l, "left", "dash-right(8-)"
    r = try_side(svv, digit, t, Y, tree, "right")
    if isinstance(r, np.ndarray): return r, "right", "dash-left(-8)"
    return None, "FAIL", f"above={a},left={l if isinstance(l,str) else 'crowd'},right={r if isinstance(r,str) else 'crowd'}"


def feasibility(t=3, Y=11):
    bt = defaultdict(list)
    for row in csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"data","synthetic_phantom_geometry.csv"))):
        bt[row["target_id"]].append((int(row["point_index"]), row["type"],
                                     int(row["voxel_i"]), int(row["voxel_j"]), int(row["voxel_k"])))
    tiers = {"above": 0, "left": 0, "right": 0}
    fails = []
    side_gaps = []          # min label<->(sphere|label) for sidewise placements
    for tid in sorted(bt):
        pts = sorted(bt[tid]); typ = pts[0][1]
        centers = [(i, j, k) for _, _, i, j, k in pts]
        sph = sphere_voxels(centers); occ = sph.copy(); labs = []
        for idx, c in enumerate(centers):
            svv = (255 - c[0], 255 - c[1], c[2])
            A, tier, dash = place_three_tier(svv, str(idx + 1), t, Y, occ)
            if A is None:
                fails.append((tid, typ, idx + 1, dash)); break
            tiers[tier] += 1
            if tier in ("left", "right"):
                g = cKDTree(sph).query(A, k=1)[0].min()
                gll = min([cKDTree(L).query(A, k=1)[0].min() for L in labs], default=np.inf)
                side_gaps.append((tid, idx + 1, tier, float(g), float(gll)))
            labs.append(A); occ = np.vstack([occ, A])
    print(f"=== three-tier feasibility (t={t}, Y={Y}) over 100 targets, {sum(tiers.values())} spheres ===")
    print(f"  tier counts: above={tiers['above']}  left(8-)={tiers['left']}  right(-8)={tiers['right']}")
    print(f"  spheres failing ALL three tiers: {len(fails)}")
    for f in fails: print("     ", f)
    if side_gaps:
        gmin_s = min(g[3] for g in side_gaps); gmin_l = min(g[4] for g in side_gaps)
        print(f"  sidewise placements: n={len(side_gaps)}  min label-sphere gap={gmin_s:.2f}  "
              f"min label-label gap={gmin_l:.2f} vox (CLEAR={CLEAR})")
        worst = sorted(side_gaps, key=lambda x: min(x[3], x[4]))[:6]
        print("  tightest sidewise:", [(t_,p,ti,round(a,1),round(b,1)) for t_,p,ti,a,b in worst])
    # which targets used sidewise (boundary targets)
    return tiers, fails, side_gaps


if __name__ == "__main__":
    feasibility(3, 11)
