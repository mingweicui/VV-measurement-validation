#!/usr/bin/env python3
"""Verify the fetched CatPhan504 / CTP404 dataset is real, complete, and parseable.

Confirms the data acquired by fetch_ctp404_demo.py is a usable real-CT distance ground truth
for the ideal-endpoint tier (methodology_decision_phantom_strategy.md section 9.4):
    - runs pylinac CatPhan504.analyze()
    - prints DICOM count, in-plane size, pixel spacing, slice thickness, modality
    - reports the CTP404 geometry: Geometric Line Average (mm), Geometry Passed, and the
      per-node-pair line distances (the multi-distance ground-truth source: four adjacent
      node spacings, nominal 50 mm)

DATA SOURCE / LICENSE: pylinac (MIT). Kerns J. (2023), JOSS 8(92):6001, DOI 10.21105/joss.06001.
DATA NATURE: CatPhan504 demo is CBCT (Varian head protocol), not diagnostic CT.

Standard library + pylinac + pydicom. Paths resolved relative to this script (reusable).
"""
import os
import warnings

import certifi

# certifi CA bundle so any (re)download by pylinac verifies on python.org framework builds.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
warnings.filterwarnings("ignore")  # silence scikit-image Futurewarnings raised inside pylinac

import pydicom
from pylinac import CatPhan504

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))


def main():
    files = sorted(f for f in os.listdir(DATA) if f.lower().endswith(".dcm"))
    if not files:
        raise SystemExit(f"No DICOM in {DATA}; run fetch_ctp404_demo.py first.")

    ds = pydicom.dcmread(os.path.join(DATA, files[0]))
    print("===== DATASET =====")
    print(f"DICOM files       : {len(files)}")
    print(f"In-plane size     : {ds.Rows} x {ds.Columns}")
    print(f"Pixel spacing     : {list(map(float, ds.PixelSpacing))} mm/pixel")
    print(f"Slice thickness   : {float(getattr(ds, 'SliceThickness', 0))} mm")
    print(f"Modality / vendor : {ds.Modality} / {getattr(ds, 'Manufacturer', '')}  (CBCT demo)")

    cat = CatPhan504(DATA)
    cat.analyze()
    ctp = cat.ctp404
    mm_per_pixel = float(ctp.mm_per_pixel)

    print("\n===== CTP404 GEOMETRY (ideal-endpoint ground truth) =====")
    print(f"Geometric Line Average : {ctp.avg_line_length:.4f} mm   (nominal 50 mm)")
    print(f"Geometry Passed        : {bool(ctp.passed_geometry)}")
    print("Per node-pair line distances (mm):")
    distances = {}
    for name, line in ctp.lines.items():
        mm = float(line.length) * mm_per_pixel
        distances[name] = round(mm, 4)
        print(f"  {name:18s}: {mm:.4f} mm")
    print(f"line_distances_mm      : {list(distances.values())}")


if __name__ == "__main__":
    main()
