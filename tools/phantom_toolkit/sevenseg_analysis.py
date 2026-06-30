#!/usr/bin/env python3
"""7-segment baked-label static analysis for the ±30deg double-oblique cone.

Three products (analysis + sample renders; frozen phantom untouched, deterministic):
  (1) Y-thickness geometry: how deep (in j) must the glyph slab be so a flat 7-seg digit
      is fully captured by slice planes anywhere in the +-30deg solid cone, INCLUDING
      double-oblique (yaw+pitch composite) directions. Is Y = sphere-diameter (~5) enough?
  (2) Readability renders across the cone (single-axis edges + double-oblique interior).
  (3) Contact accounting over ALL frozen targets at the chosen font/Y (label<->sphere,
      label<->label zero-contact), flagging violators.

Geometry of capture (slab extruded along +-Y/2 in j; glyph face in (i,k)):
  A glyph face point (x,z) lies on a slice plane with unit normal n iff its required
  depth y0 = -(n_i x + n_k z)/n_j is within [-Y/2, Y/2]. Worst over the glyph half-
  extents (a in i, b in k):  Y_req = 2*(a*|n_i| + b*|n_k|)/n_j.
  For a tilt of combined angle theta from coronal (n_j = cos theta), the worst azimuth
  gives Y_req = 2*tan(theta)*sqrt(a^2+b^2) = (glyph bbox diagonal)*tan(theta).
"""
from __future__ import annotations
import os, csv
import numpy as np

R = 2.5                      # sphere radius vox  -> diameter 5
SP = 0.5                     # mm/vox

# ---- 7-segment voxel font (stroke thickness t; digit face = 3t wide x 5t tall) ----
SEGMENTS = {  # which of a,b,c,d,e,f,g are lit
 "0":"abcdef","1":"bc","2":"abged","3":"abgcd","4":"fgbc",
 "5":"afgcd","6":"afgecd","7":"abc","8":"abcdefg","9":"abcdfg"}

def seg_offsets(digit, t):
    """Return set of (dx,dz) face voxels for a 7-seg digit at stroke t. x in [0,3t),
    z in [0,5t), z up. Segments: a top, g middle, d bottom, f upper-left, b upper-right,
    e lower-left, c lower-right."""
    W, H = 3 * t, 5 * t
    on = set(SEGMENTS[digit])
    px = set()
    def fill(x0, x1, z0, z1):
        for x in range(x0, x1):
            for z in range(z0, z1):
                px.add((x, z))
    if "a" in on: fill(0, W, H - t, H)
    if "g" in on: fill(0, W, 2 * t, 3 * t)
    if "d" in on: fill(0, W, 0, t)
    if "f" in on: fill(0, t, 2 * t, H)
    if "b" in on: fill(W - t, W, 2 * t, H)
    if "e" in on: fill(0, t, 0, 3 * t)
    if "c" in on: fill(W - t, W, 0, 3 * t)
    return px, W, H


# ---- (1) depth-offset geometry -------------------------------------------------
def yreq_for_normal(a, b, n):
    return 2 * (a * abs(n[0]) + b * abs(n[2])) / n[1]

def normal(yaw, pitch):
    a, p = np.radians(yaw), np.radians(pitch)
    # Rz(yaw) then Rx(pitch) applied to coronal normal (0,1,0)
    return np.array([-np.sin(a), np.cos(a) * np.cos(p), np.cos(a) * np.sin(p)])

def geometry_report(t):
    W, H = 3 * t, 5 * t
    a, b = W / 2, H / 2
    diag = np.hypot(W, H)
    print(f"\n=== (1) Y-thickness geometry  (7-seg stroke t={t}: face {W}x{H} vox, "
          f"half-extents a={a}, b={b}, bbox-diagonal={diag:.2f}) ===")
    print("  Y_req = 2*(a|n_i|+b|n_k|)/n_j   (full-capture: every face extreme stays in slab)")
    cases = [("coronal", 0, 0), ("yaw30 (edge)", 30, 0), ("pitch30 (edge)", 0, 30),
             ("yaw20+pitch20 (theta=27.9)", 20, 20), ("yaw25+pitch15", 25, 15),
             ("yaw15+pitch25", 15, 25), ("diagonal theta=30 (yaw21.4+pitch21.4)", 21.4, 21.4)]
    worst = 0.0
    for name, y, p in cases:
        n = normal(y, p); th = np.degrees(np.arccos(n[1]))
        yr = yreq_for_normal(a, b, n)
        worst = max(worst, yr)
        print(f"    {name:<42} theta={th:5.1f}deg  Y_req={yr:5.2f} vox")
    yfull = diag * np.tan(np.radians(30))
    print(f"  --> worst over these = {worst:.2f} vox; closed-form full +-30 cone "
          f"(diagonal*tan30) = {yfull:.2f} vox")
    print(f"  --> Y = sphere-diameter (5 vox) covers full-capture only up to:")
    for lbl, comp in (("yaw-only", np.array([1,0,0])), ("pitch-only", np.array([0,0,1])),
                      ("diagonal", np.array([1,0,1])/np.hypot(1,1))):
        # solve 2*(a|ni|+b|nk|)/cos = 5 with (ni,nk)=sin*comp
        ext = a*abs(comp[0]) + b*abs(comp[2])
        # 2*ext*sin/cos = 5 -> tan = 5/(2*ext)
        th = np.degrees(np.arctan(5.0/(2*ext)))
        print(f"        {lbl:<10}: theta_max(Y=5) = {th:4.1f} deg")
    return yfull


# ---- (3) contact accounting over all frozen targets ----------------------------
def sphere_voxels(centers):
    rr = int(np.ceil(R)) + 1; r2 = R * R; out = []
    for ci, cj, ck in centers:
        for ii in range(ci-rr, ci+rr+1):
            for jj in range(cj-rr, cj+rr+1):
                for kk in range(ck-rr, ck+rr+1):
                    if (ii-ci)**2+(jj-cj)**2+(kk-ck)**2 <= r2: out.append((ii,jj,kk))
    return np.array(out)

def place_label(svv, face_px, W, H, Y, occupied, gap0=6, clear=2.0, dirs=(+1,)):
    """Place 7-seg face ABOVE sphere (VV +k Superior; rule: text always above so it
    never overlaps the VV marker label that sits below the sphere). Allowed adjustments:
    raise higher in +k and/or lateral (+-i) offset. dirs=(+1,) enforces +k-only; (+1,-1)
    would also try Inferior (kept for comparison only). Returns (array_voxels,(di,dk,dir))
    or ("OOB"/"CROWD", None). svv=(vi,vj,vk) VV coords."""
    from scipy.spatial import cKDTree
    tree = cKDTree(occupied) if len(occupied) else None
    vi, vj, vk = svv
    any_in_bounds = False
    for sgn in dirs:                                       # rule: (+1,) = Superior only
        for dk in range(0, 90, 2):
            for di in (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10, 12, -12):
                arr = []; oob = False
                kbase = vk + sgn * (int(round(R)) + gap0 + dk)   # glyph anchor vv_k
                ic = vi + di
                for (dx, dz) in face_px:
                    gx = ic - W // 2 + dx
                    gz = kbase + (dz if sgn > 0 else -(H - 1 - dz))  # keep glyph upright
                    for jt in range(-(Y // 2), Y // 2 + 1):
                        a_i, a_j, a_k = (255 - gx, 255 - (vj + jt), gz)
                        if not (0 <= a_i < 256 and 0 <= a_j < 256 and 0 <= a_k < 256):
                            oob = True; break
                        arr.append((a_i, a_j, a_k))
                    if oob: break
                if oob:
                    continue
                any_in_bounds = True
                A = np.array(arr)
                if tree is not None and tree.query(A, k=1)[0].min() < clear:
                    continue
                return A, (di, sgn * dk, "+k" if sgn > 0 else "-k")
    return ("CROWD" if any_in_bounds else "OOB"), None

def contact_report(t, Y, samples_only=None):
    from scipy.spatial import cKDTree
    from collections import defaultdict
    bt = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"data","synthetic_phantom_geometry.csv"))):
        bt[r["target_id"]].append((int(r["point_index"]), r["type"],
                                   int(r["voxel_i"]), int(r["voxel_j"]), int(r["voxel_k"])))
    print(f"\n=== (3) contact accounting  (7-seg t={t}, Y={Y}) over "
          f"{len(bt)} frozen targets ===")
    faces = {d: seg_offsets(d, t) for d in "0123456789"}
    violations = []; tight = []; min_gaps = []
    order = samples_only or sorted(bt)
    for tid in order:
        pts = sorted(bt[tid]); typ = pts[0][1]
        centers = [(i,j,k) for _,_,i,j,k in pts]
        sph = sphere_voxels(centers)
        occ = sph.copy(); labs = []; placed_ok = True
        for idx, c in enumerate(centers):
            digit = str(idx+1)
            fpx, W, H = faces[digit if len(digit)==1 else digit[-1]]
            svv = (255-c[0], 255-c[1], c[2])
            res = place_label(svv, fpx, W, H, Y, occ)
            if res[1] is None:
                placed_ok = res[0]; break          # 'OOB' or 'CROWD'
            A, off = res; labs.append(A); occ = np.vstack([occ, A])
        if placed_ok is not True:
            violations.append((tid, typ, f"FAIL:{placed_ok}")); continue
        allL = np.vstack(labs)
        g_ls = cKDTree(sph).query(allL, k=1)[0].min()
        g_ll = np.inf
        for x in range(len(labs)):
            for y in range(x+1, len(labs)):
                g_ll = min(g_ll, cKDTree(labs[x]).query(labs[y], k=1)[0].min())
        min_gaps.append((tid, typ, g_ls, float(g_ll), len(centers)))
        if g_ls < 1.0 or g_ll < 1.0:
            violations.append((tid, typ, f"contact g_ls={g_ls:.1f} g_ll={g_ll:.1f}"))
        elif g_ls < 2.0 or (g_ll < 2.0):
            tight.append((tid, typ, g_ls, g_ll))
    # summarize
    by_type = defaultdict(list)
    for tid, typ, gls, gll, n in min_gaps:
        by_type[typ].append((gll, tid))
    for typ in ("distance","angle","path","perimeter"):
        if by_type[typ]:
            worst = min(by_type[typ])
            print(f"  {typ:<10}: n={len(by_type[typ])} worst label-label gap={worst[0]:.1f} vox ({worst[1]})")
    print(f"  zero-contact VIOLATIONS (gap<1 or placement-fail): {len(violations)}")
    for v in violations: print("     ", v)
    print(f"  TIGHT (1<=gap<2, clears but close): {len(tight)}")
    for v in tight[:12]: print("     ", v)
    return violations, tight, min_gaps


if __name__ == "__main__":
    for t in (2, 3):
        geometry_report(t)
    contact_report(3, 11)
    contact_report(2, 7)
    contact_report(3, 5)
