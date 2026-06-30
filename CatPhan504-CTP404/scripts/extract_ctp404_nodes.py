#!/usr/bin/env python3
"""Extract the four CatPhan504/CTP404 geometry-node coordinates and bind N1-N4 to the
actual image orientation, then cross-check the gen-script's adjacent/diagonal pairing.

WHY
    execution_list_ctp404.json labels the four square holes N1..N4. the gen script ASSUMED
    N1..N4 = top-left/top-right/bottom-left/bottom-right (pylinac node order 0..3) without
    verifying against the real data. Before any on-device VV measurement, the operator needs an objective
    answer to "when the paginator says N1-N2, which two holes in the image is that?" — otherwise
    the wrong hole-pair is measured and the ground truth is mis-assigned.

WHAT
    1. Load CTP404/data/ with pylinac, reconstruct the four node centroids from the geometry
       line endpoints (pylinac connects node pairs; shared endpoints are averaged + consistency
       checked).
    2. Sample HU at each node -> identify the Teflon-pin node (high HU) vs the three air holes
       (~ -1000, partial-volume pulled up). The Teflon pin is the orientation landmark.
    3. Describe each node's position in IMAGE pixel coordinates (col increases right, row
       increases down; this is the standard image array frame, viewed as an axial slice).
    4. Bind N1..N4 to the verified orientation (gen mapping N1=node0..N4=node3) and re-check the
       6 gen distances: adjacent {N1-N2,N3-N4,N1-N3,N2-N4} should be ~50 mm, diagonal
       {N1-N4,N2-N3} ~70.71 mm. Report MATCH / MISMATCH (does NOT edit the gen script).
    5. Save an annotated node figure to analysis/ctp404_nodes_annotated.png.

READ-ONLY w.r.t. data; writes only under CTP404/ (analysis/). pylinac 2.4.5 env.
"""
import os
import math
import warnings

import numpy as np
import certifi

os.environ.setdefault("SSL_CERT_FILE", certifi.where())
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pylinac import CatPhan504

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)

# gen-script mapping (the assumption under test): N1=node0, N2=node1, N3=node2, N4=node3.
N_OF_NODE = {0: "N1", 1: "N2", 2: "N3", 3: "N4"}
NODE_OF_N = {v: k for k, v in N_OF_NODE.items()}
# gen-script pairing to verify (distance_id -> (Na, Nb, expected_type)).
GEN_PAIRS = [
    ("N1-N2", "N1", "N2", "adjacent"),
    ("N3-N4", "N3", "N4", "adjacent"),
    ("N1-N3", "N1", "N3", "adjacent"),
    ("N2-N4", "N2", "N4", "adjacent"),
    ("N1-N4", "N1", "N4", "diagonal"),
    ("N2-N3", "N2", "N3", "diagonal"),
]
ADJ_NOMINAL, DIAG_NOMINAL = 50.0, round(50.0 * math.sqrt(2), 2)
TOL = 3.0  # mm tolerance for classifying a measured distance against its nominal


def disk_mean_hu(img, cx, cy, r=3):
    ys, xs = np.ogrid[:img.shape[0], :img.shape[1]]
    mask = (xs - cx) ** 2 + (ys - cy) ** 2 <= r * r
    return float(img[mask].mean())


def main():
    cat = CatPhan504(DATA)
    cat.analyze()
    ctp = cat.ctp404
    mmpp = float(ctp.mm_per_pixel)
    cx, cy = ctp.phan_center.x, ctp.phan_center.y
    img = ctp.image.array

    # --- 1. reconstruct node centroids from line endpoints ---
    gs = ctp.geometry_roi_settings  # name -> (nodeA_idx, nodeB_idx)
    acc = {}
    for name, line in ctp.lines.items():
        a, b = gs[name]
        for idx, p in ((a, line.point1), (b, line.point2)):
            acc.setdefault(idx, []).append((p.x, p.y))
    nodes, max_dev = {}, 0.0
    for idx, pts in acc.items():
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        nodes[idx] = (float(np.mean(xs)), float(np.mean(ys)))
        max_dev = max(max_dev, max(xs) - min(xs), max(ys) - min(ys))

    # --- 2. HU + Teflon identification ---
    hu = {idx: disk_mean_hu(img, x, y) for idx, (x, y) in nodes.items()}
    teflon_idx = max(hu, key=hu.get)

    # --- 3. orientation in image pixel frame (col right, row down) ---
    def describe(idx):
        x, y = nodes[idx]
        h = "left" if x < cx else "right"
        v = "top" if y < cy else "bottom"
        ang = math.degrees(math.atan2(-(y - cy), (x - cx)))  # math angle, y-up (0=right,90=up)
        mmx, mmy = (x - cx) * mmpp, (y - cy) * mmpp
        return h, v, ang, mmx, mmy

    print("===== CTP404 FOUR-NODE EXTRACTION =====")
    print(f"mm_per_pixel={mmpp:.6f}  phan_center=(col={cx:.2f}, row={cy:.2f})")
    print(f"node-endpoint consistency: max shared-endpoint deviation = {max_dev:.3f} px (expect ~0)")
    print(f"{'N':3s} {'node':4s} {'col':>7s} {'row':>7s} {'mm_x':>7s} {'mm_y':>7s} "
          f"{'HU':>7s} {'image-pos':14s} {'angle':>7s} role")
    for idx in sorted(nodes):
        x, y = nodes[idx]; h, v, ang, mmx, mmy = describe(idx)
        role = "TEFLON PIN" if idx == teflon_idx else "air hole"
        print(f"{N_OF_NODE[idx]:3s} {idx:<4d} {x:7.2f} {y:7.2f} {mmx:7.2f} {mmy:7.2f} "
              f"{hu[idx]:7.1f} {v+'-'+h:14s} {ang:7.1f} {role}")

    # --- 4. distances + gen pairing verification ---
    def dist_mm(i, j):
        (x1, y1), (x2, y2) = nodes[i], nodes[j]
        return math.hypot(x2 - x1, y2 - y1) * mmpp

    print("\n===== 6 PAIRWISE DISTANCES vs GEN-SCRIPT PAIRING =====")
    all_ok = True
    print(f"{'pair':7s} {'nodes':7s} {'meas_mm':>8s} {'nominal':>8s} {'exp_type':9s} "
          f"{'meas_type':9s} match")
    for did, na, nb, exp_type in GEN_PAIRS:
        i, j = NODE_OF_N[na], NODE_OF_N[nb]
        d = dist_mm(i, j)
        meas_type = ("adjacent" if abs(d - ADJ_NOMINAL) <= TOL else
                     "diagonal" if abs(d - DIAG_NOMINAL) <= TOL else "??")
        nominal = ADJ_NOMINAL if exp_type == "adjacent" else DIAG_NOMINAL
        ok = (meas_type == exp_type)
        all_ok = all_ok and ok
        print(f"{did:7s} {na+'-'+nb:7s} {d:8.3f} {nominal:8.2f} {exp_type:9s} "
              f"{meas_type:9s} {'OK' if ok else 'MISMATCH'}")
    print(f"\nGEN PAIRING CONSISTENT WITH ACTUAL GEOMETRY: {all_ok}")
    print(f"Teflon-pin landmark: {N_OF_NODE[teflon_idx]} "
          f"({describe(teflon_idx)[1]}-{describe(teflon_idx)[0]} of module center)")

    # --- 5. annotated figure ---
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.imshow(img, cmap="gray", vmin=-1000, vmax=200, origin="upper")
    ax.plot(cx, cy, "+", color="cyan", markersize=14, mew=2, label="module center")
    for did, na, nb, exp_type in GEN_PAIRS:
        i, j = NODE_OF_N[na], NODE_OF_N[nb]
        (x1, y1), (x2, y2) = nodes[i], nodes[j]
        ax.plot([x1, x2], [y1, y2],
                "-" if exp_type == "adjacent" else "--",
                color="yellow" if exp_type == "adjacent" else "orange",
                lw=1.2, alpha=0.8)
    for idx in sorted(nodes):
        x, y = nodes[idx]
        is_tef = idx == teflon_idx
        ax.plot(x, y, "o", color="red" if is_tef else "lime", markersize=11,
                markeredgecolor="black")
        ax.annotate(f"{N_OF_NODE[idx]}" + (" (Teflon)" if is_tef else ""),
                    (x, y), textcoords="offset points", xytext=(8, 8),
                    color="red" if is_tef else "white", fontsize=12, fontweight="bold")
    ax.set_title("CTP404 nodes — N1..N4 (gen mapping), Teflon pin in red\n"
                 "image frame: col->right, row->down (axial)")
    ax.set_xlabel("col (x, px)"); ax.set_ylabel("row (y, px)")
    out_png = os.path.join(ANA, "ctp404_nodes_annotated.png")
    fig.tight_layout(); fig.savefig(out_png, dpi=130); plt.close(fig)
    print(f"\n[done] annotated figure -> {out_png}")


if __name__ == "__main__":
    main()
