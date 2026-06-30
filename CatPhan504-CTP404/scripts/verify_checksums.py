#!/usr/bin/env python3
"""Generate / verify SHA-256 checksums for the CatPhan504-CTP404 DICOM series.

WHY
    This is third-party open-source data (pylinac CatPhan504 demo; The Phantom Laboratory
    Catphan(R) 504 / Varian CBCT). The pylinac CODE is MIT, but redistribution rights for the
    externally hosted DICOM data are not clearly established, so the 64 DICOM files are NOT
    bundled into this (potentially GitHub-published) repository. Instead, reproducible acquisition
    is provided via:
        scripts/fetch_ctp404_demo.py   -> downloads the data into data/
        scripts/verify_checksums.py    -> confirms a fetched copy is bit-identical (this file)
    Anyone can fetch the data, then run `--check` to confirm they obtained exactly the same bytes.

USAGE
    python3 scripts/verify_checksums.py            # generate ../checksums.txt from data/
    python3 scripts/verify_checksums.py --check     # verify data/ against ../checksums.txt

FORMAT (../checksums.txt)
    Leading `#` comment lines (file count + geometry truth anchor), then one
    `<sha256>  <filename>` line per DICOM (GNU `sha256sum`-compatible for the hash lines).

GEOMETRY TRUTH ANCHOR (recorded, not recomputed here)
    pylinac CTP404 Geometric Line Average = 49.96 mm (nominal 50 mm), Geometry Passed = True.
    Source: scripts/verify_ctp404_geometry.py (kept separate; this script is std-lib only).

Standard library only. Paths resolved relative to this script (reusable).
"""
import os
import sys
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
CHECKSUMS = os.path.abspath(os.path.join(HERE, "..", "checksums.txt"))

GEOMETRY_ANCHOR_MM = 49.96  # pylinac CTP404 Geometric Line Average (nominal 50 mm)


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def dicom_files():
    return sorted(f for f in os.listdir(DATA) if f.lower().endswith(".dcm"))


def header_lines(n):
    return [
        "# CatPhan504-CTP404 DICOM checksums (SHA-256)",
        f"# files: {n}",
        f"# geometry truth anchor: pylinac CTP404 Geometric Line Average = {GEOMETRY_ANCHOR_MM} mm "
        "(nominal 50 mm), Geometry Passed = True; see scripts/verify_ctp404_geometry.py",
        "# data not redistributed with the repo; fetch via scripts/fetch_ctp404_demo.py, then "
        "verify with: python3 scripts/verify_checksums.py --check",
    ]


def generate():
    files = dicom_files()
    if not files:
        raise SystemExit(f"No DICOM in {DATA}; run fetch_ctp404_demo.py first.")
    lines = header_lines(len(files))
    for f in files:
        lines.append(f"{sha256(os.path.join(DATA, f))}  {f}")
    with open(CHECKSUMS, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[checksums] wrote {len(files)} SHA-256 entries -> {CHECKSUMS}")
    print(f"[checksums] geometry truth anchor recorded: {GEOMETRY_ANCHOR_MM} mm")


def check():
    if not os.path.exists(CHECKSUMS):
        raise SystemExit(f"{CHECKSUMS} not found; generate it first (run with no args).")
    expected = {}
    for line in open(CHECKSUMS, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        h, name = line.split("  ", 1)
        expected[name] = h
    present = set(dicom_files())
    ok = missing = mismatched = extra = 0
    for name, h in expected.items():
        path = os.path.join(DATA, name)
        if not os.path.exists(path):
            print(f"  MISSING: {name}"); missing += 1; continue
        if sha256(path) == h:
            ok += 1
        else:
            print(f"  MISMATCH: {name}"); mismatched += 1
    for name in present - set(expected):
        print(f"  EXTRA (not in manifest): {name}"); extra += 1
    print(f"[check] expected {len(expected)} | ok {ok} | missing {missing} | "
          f"mismatched {mismatched} | extra {extra}")
    all_good = (missing == mismatched == extra == 0 and ok == len(expected))
    print("[check] BIT-IDENTICAL: " + ("YES" if all_good else "NO"))
    sys.exit(0 if all_good else 1)


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        check()
    else:
        generate()
