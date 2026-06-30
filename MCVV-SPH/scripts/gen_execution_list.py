#!/usr/bin/env python3
"""Generate the 570 formal execution list (+ fatigue sentinels) for MCVV-SPH.

3-round execution design (terminal form; resolves the legacy 6/7-session split):
  * Each target's 3 repeats are SPREAD across 3 rounds (rep r measured in round r) ->
    inter-round washout, independent intra-observer ICC; "delete-to-zero" after each.
  * Cross-condition pairing measured CONSECUTIVELY on the SAME iso file: per paired
    target, import {NNN}-ISO once -> C1 baseline then C4 (same-file re-entry) back-to-back;
    then {NNN}-ANI -> C2. C3 (iPhone) is a separate platform block.
  * Iron law: cross-condition pairing = consecutive; same-condition repeat = spread.
  * Anti-fatigue batching (each batch 30-90); fatigue sentinels = re-test of each batch's
    first 2 entries at batch end (flagged is_sentinel, NOT part of the 570 formal count).

Per round (1 rep of every unit): C1=100 (70 non-paired + 30 paired baseline), C2/C3/C4=30
each -> 190 formal; x3 rounds = 570 (C1 300 / C2 90 / C3 90 / C4 90).

No coordinates / no scalar truth (localization via baked labels). Output execution_list.json
to MCVV-SPH/. Deterministic. Reads frozen geometry only; does not touch 130 data files.
"""
from __future__ import annotations
import os, sys, csv, json, random
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "..", "tools", "phantom_toolkit", "data"))
OUT = os.path.abspath(os.path.join(HERE, ".."))   # MCVV-SPH/
SEG = {"distance": 1, "angle": 41, "path": 71, "perimeter": 86}
ORDER_SEED, POINT_SEED = 20260615, 20260616
COND_LABEL = {"C1": "C1 · visionOS tracked · iso (main / paired baseline)",
              "C2": "C2 · visionOS tracked · ANISO", "C3": "C3 · iPhone tracked · iso",
              "C4": "C4 · visionOS tracked · iso · re-entry"}
CONNECT = {"distance": "Place 2 markers in order — the segment between them.",
           "angle": "Place 3 markers in order; point 2 is the VERTEX, points 1 & 3 the ray ends.",
           "path": "Place markers in order — OPEN polyline (do NOT close last→first).",
           "perimeter": "Place markers in order around a CLOSED loop (last connects to point 1)."}

# ---- load frozen defs + naming ----
gt = {r["target_id"]: r for r in csv.DictReader(open(os.path.join(SRC, "synthetic_ground_truth.csv")))}
order = [r["target_id"] for r in csv.DictReader(open(os.path.join(SRC, "synthetic_ground_truth.csv")))]
npts = {}
for r in csv.DictReader(open(os.path.join(SRC, "synthetic_phantom_geometry.csv"))):
    npts[r["target_id"]] = npts.get(r["target_id"], 0) + 1
by_type = defaultdict(list)
for tid in order:
    by_type[gt[tid]["type"]].append(tid)
nnn = {}
for typ, lo in SEG.items():
    for off, tid in enumerate(by_type[typ]):
        nnn[tid] = lo + off
did = {tid: f"MCVV-SPH-{nnn[tid]:03d}" for tid in order}
paired = [tid for tid in order if gt[tid]["in_paired_subset"] == "1"]
nonpaired = [tid for tid in order if gt[tid]["in_paired_subset"] == "0"]
assert len(paired) == 30 and len(nonpaired) == 70


def layer2_order(typ, n, rng):
    if typ == "distance":
        return [1, 0] if rng.random() < 0.5 else [0, 1]
    if typ == "angle":
        arms = [2, 1] if rng.random() < 0.5 else [1, 2]
        return [arms[0], 0, arms[1]]
    seq = list(range(n))
    if typ == "path":
        return seq[::-1] if rng.random() < 0.5 else seq
    s = rng.randrange(n); seq = [(s + k) % n for k in range(n)]
    return [seq[0]] + seq[1:][::-1] if rng.random() < 0.5 else seq


def points_payload(tid, rng):
    typ = gt[tid]["type"]; n = npts[tid]
    od = layer2_order(typ, n, rng)
    out = []
    for pos, idx in enumerate(od):
        if typ == "angle":
            role = "vertex" if idx == 0 else ""
        elif typ in ("path", "perimeter"):
            role = "start" if pos == 0 else ""
        else:
            role = ""
        out.append({"n": pos + 1, "label": f"P{idx+1}", "role": role})
    return out


def entry(tid, cond, variant, rep, rnd, batch, platform, p2rng, sentinel=False):
    typ = gt[tid]["type"]
    return {"round": rnd, "batch": batch, "platform": platform,
            "id": did[tid], "type": typ, "condition": cond,
            "condition_label": COND_LABEL[cond],
            "file": f"{did[tid]}-{variant}.nii.gz", "n_points": npts[tid],
            "rep": ("S" if sentinel else rep), "is_sentinel": sentinel,
            "connect": CONNECT[typ], "points": points_payload(tid, p2rng)}


def main():
    p2 = random.Random(POINT_SEED)
    seq = []
    for rnd in (1, 2, 3):
        ro = random.Random(ORDER_SEED + rnd)
        npo = nonpaired[:]; ro.shuffle(npo)
        pao = paired[:]; ro.shuffle(pao)
        c3o = paired[:]; ro.shuffle(c3o)
        # visionOS batches
        batches = []
        batches.append((f"R{rnd}-vB1", "visionOS",
                        [(t, "C1", "ISO") for t in npo[:35]]))
        batches.append((f"R{rnd}-vB2", "visionOS",
                        [(t, "C1", "ISO") for t in npo[35:]]))
        for bi, grp in ((3, pao[:15]), (4, pao[15:])):
            rows = []
            for t in grp:                       # per paired target: C1 + C4 (same ISO) then C2 (ANI)
                rows += [(t, "C1", "ISO"), (t, "C4", "ISO"), (t, "C2", "ANI")]
            batches.append((f"R{rnd}-vB{bi}", "visionOS", rows))
        # iPhone batch
        batches.append((f"R{rnd}-iB1", "iPhone", [(t, "C3", "ISO") for t in c3o]))
        # emit with fatigue sentinels (re-test first 2 of each batch at its end)
        for bname, plat, rows in batches:
            formal = [entry(t, c, v, rnd, rnd, bname, plat, p2) for (t, c, v) in rows]
            seq += formal
            for (t, c, v) in rows[:2]:           # 2 sentinels per batch (not in 570 count)
                seq.append(entry(t, c, v, rnd, rnd, bname, plat, p2, sentinel=True))
    for i, e in enumerate(seq):
        e["seq"] = i + 1
    json.dump(seq, open(os.path.join(OUT, "execution_list.json"), "w"),
              ensure_ascii=False, separators=(",", ":"))

    # ---- self-check ----
    formal = [e for e in seq if not e["is_sentinel"]]
    sent = [e for e in seq if e["is_sentinel"]]
    cc = defaultdict(int)
    for e in formal: cc[e["condition"]] += 1
    print(f"formal entries = {len(formal)} (expect 570); sentinels = {len(sent)}")
    print(f"condition dist = {dict(sorted(cc.items()))} (expect C1 300/C2 90/C3 90/C4 90)")
    # reps spread across rounds: each (id,cond) appears once per round
    rr = defaultdict(set)
    for e in formal: rr[(e["id"], e["condition"])].add(e["round"])
    spread_ok = all(v == {1, 2, 3} for v in rr.values())
    print(f"every (target,condition) has reps in rounds 1,2,3 (spread): {spread_ok}")
    # pairing: per round, each paired target's C1 immediately followed by C4 on same ISO file
    pair_ok, bad = True, []
    for i, e in enumerate(formal):
        if e["condition"] == "C1" and e["id"] in [did[t] for t in paired] and e["file"].endswith("ISO.nii.gz"):
            nxt = formal[i+1] if i+1 < len(formal) else None
            if not (nxt and nxt["id"] == e["id"] and nxt["condition"] == "C4" and nxt["file"] == e["file"]):
                # only required for paired baseline C1 (not non-paired C1)
                if e["round"] == formal[i]["round"]:
                    pair_ok = False; bad.append(e["id"])
    print(f"paired C1→C4 consecutive on same ISO file: {pair_ok}" + (f" (bad {bad[:5]})" if bad else ""))
    print(f"counts: rounds=3, batches/round=5, total list={len(seq)} (570 formal + {len(sent)} sentinel)")
    print(f"wrote execution_list.json to {OUT}")


if __name__ == "__main__":
    main()
