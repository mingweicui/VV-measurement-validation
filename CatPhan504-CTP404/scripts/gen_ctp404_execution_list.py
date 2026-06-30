#!/usr/bin/env python3
"""Generate the CTP404 execution sequence (ideal-endpoint tier).

PURPOSE
    CTP404 is the "ideal-endpoint" tier of the three-level external-validity gradient
    (methodology_decision_phantom_strategy.md section 9.4). The CTP404 module carries four
    acrylic holes arranged in a square at a precise 50 mm on-center spacing (official
    The Phantom Laboratory spec; one hole holds a Teflon pin for orientation only, which does
    not affect the inter-hole distances). The hole centers are geometrically unambiguous
    endpoints, in deliberate contrast to the RPH hollow-cylinder center ambiguity. Only
    DISTANCE is measured.

NODE NAMING
    Square nodes N1..N4 mapped to pylinac's four-node ordering (indices 0..3):
        N1 = top-left (0), N2 = top-right (1), N3 = bottom-left (2), N4 = bottom-right (3).
    pylinac side-lines: Top(0,1), Bottom(2,3), Left(0,2), Right(1,3).

DISTANCES (6 = 4 adjacent + 2 diagonal)
    adjacent (square sides, nominal 50 mm): N1-N2 (top), N3-N4 (bottom), N1-N3 (left), N2-N4 (right)
    diagonal (square diagonals, nominal 50*sqrt(2)=70.71 mm): N1-N4, N2-N3
    TRUTH NOTE: adjacent 50 mm is the official on-center spec. The diagonal 70.71 mm is a
    GEOMETRIC DERIVATION from the square (50*sqrt(2)), NOT an explicit official figure — flagged
    here and in provenance.

MATRIX (36 entries)
    2 platforms (visionOS / iOS) x 6 distances x 3 repeats = 36.

ORDER
    Per batch: 4 adjacent distances first (each x3 consecutive), then 2 diagonal (each x3).
    seq is global 1..36.

BLINDING (same timeline rule as SPH / RPH)
    nominal_mm IS written into this JSON for analysis use, but is NOT shown by the paginator
    (blinded placement). The paginator displays only the hole-pair ID, pair_type, place hint,
    platform, rep, progress.

OUTPUT
    ../execution_list_ctp404.json  (36 entries)

Standard library only. Paths resolved relative to this script (reusable).
"""
import os
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "execution_list_ctp404.json"))

BATCHES = [("CTP404-vision", "visionOS"), ("CTP404-ios", "iOS")]
REPS = [1, 2, 3]
PLACE_HINT = "Place 2 markers: hole-center -> hole-center"

DIAGONAL_MM = round(50.0 * math.sqrt(2), 2)  # 70.71 (geometric derivation, not official)

# (distance_id, pair_type, nominal_mm) — adjacent first (4), then diagonal (2).
DISTANCES = [
    ("N1-N2", "adjacent", 50.0),
    ("N3-N4", "adjacent", 50.0),
    ("N1-N3", "adjacent", 50.0),
    ("N2-N4", "adjacent", 50.0),
    ("N1-N4", "diagonal", DIAGONAL_MM),
    ("N2-N3", "diagonal", DIAGONAL_MM),
]


def build():
    rows = []
    seq = 0
    for batch, platform in BATCHES:
        for distance_id, pair_type, nominal_mm in DISTANCES:
            for rep in REPS:
                seq += 1
                rows.append({
                    "batch": batch,
                    "platform": platform,
                    "distance_id": distance_id,
                    "pair_type": pair_type,
                    "nominal_mm": nominal_mm,
                    "type": "distance",
                    "n_points": 2,
                    "connect": PLACE_HINT,
                    "rep": rep,
                    "seq": seq,
                })
    return rows


def main():
    rows = build()
    assert len(rows) == 36, len(rows)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    # console self-check
    from collections import Counter
    by_plat = Counter(r["platform"] for r in rows)
    by_type = Counter(r["pair_type"] for r in rows)
    cells = Counter((r["platform"], r["distance_id"]) for r in rows)
    print("[ctp404-gen] wrote %d entries -> %s" % (len(rows), OUT))
    print("[ctp404-gen] by platform:", dict(by_plat))
    print("[ctp404-gen] by pair_type:", dict(by_type))
    print("[ctp404-gen] every (platform,distance) has 3 reps:",
          all(v == 3 for v in cells.values()), "| cells:", len(cells))
    print("[ctp404-gen] nominal_mm values:", sorted(set(r["nominal_mm"] for r in rows)))


if __name__ == "__main__":
    main()
