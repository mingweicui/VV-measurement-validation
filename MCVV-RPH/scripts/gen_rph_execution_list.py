#!/usr/bin/env python3
"""Generate the MCVV-RPH (Real PHantom) execution sequence.

PURPOSE
    MCVV-RPH complements MCVV-SPH. SPH (large N, internal geometric ground truth) already
    establishes precision / cross-condition equivalence / engine fidelity. RPH (small N,
    EXTERNAL caliper ground truth) does the one thing SPH structurally cannot: anchor the
    measurement to an external physical standard. RPH therefore does NOT repeat the precision
    argument — each distance is measured only 3x (to get a robust mean to compare against the
    caliper interval, not to estimate spread). Only DISTANCE is measured (the only quantity
    with an external physical truth on the airway-tree phantom).

MATRIX (36 entries)
    2 platforms (visionOS / iOS) x 2 thicknesses (T0625 / T1250) x 3 distances (L1/L2/L3)
    x 3 repeats = 36.

ORDER
    Per batch: T0625 block (L1x3, L2x3, L3x3) then T1250 block (same); the 3 repeats of a
    given distance are consecutive. seq is global 1..36.

BLINDING (same timeline rule as SPH)
    Caliper ground-truth scalars (L1=54.06, L2=47.65, L3=73.75 mm) are NOT written into this
    sequence and NOT shown by the paginator. Truth is read only at analysis time from the
    separate caliper_reference; this file stays truth-free.

OUTPUT
    ../execution_list_rph.json  (36 entries, no truth scalars)

Standard library only. Paths resolved relative to this script (reusable).
"""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "execution_list_rph.json"))

BATCHES = [("RPH-vision", "visionOS"), ("RPH-ios", "iOS")]
THICKNESSES = ["T0625", "T1250"]
DISTANCES = ["L1", "L2", "L3"]
REPS = [1, 2, 3]
PLACE_HINT = "Place 2 markers: endpoint -> endpoint"


def build():
    rows = []
    seq = 0
    for batch, platform in BATCHES:
        for thickness in THICKNESSES:
            for dist in DISTANCES:
                for rep in REPS:
                    seq += 1
                    rows.append({
                        "batch": batch,
                        "platform": platform,
                        "distance_id": dist,
                        "thickness": thickness,
                        "file": "MCVV-RPH-001-%s_CT" % thickness,
                        "rep": rep,
                        "type": "distance",
                        "n_points": 2,
                        "connect": PLACE_HINT,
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
    cells = Counter((r["platform"], r["thickness"], r["distance_id"]) for r in rows)
    print("[rph-gen] wrote %d entries -> %s" % (len(rows), OUT))
    print("[rph-gen] by platform:", dict(by_plat))
    print("[rph-gen] every (platform,thickness,distance) has 3 reps:",
          all(v == 3 for v in cells.values()), "| cells:", len(cells))


if __name__ == "__main__":
    main()
