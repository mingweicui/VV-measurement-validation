#!/usr/bin/env python3
"""Fetch the pylinac CatPhan504 demo CT series (contains the CTP404 geometry module).

PURPOSE
    Acquire an open-source, real-scan CT phantom dataset for the "ideal-endpoint" tier of
    the three-level external-validity gradient (see methodology_decision_phantom_strategy.md
    section 9.4). CTP404 carries four acrylic nodes at a precise nominal 50 mm spacing; their
    node-centroid distances serve as an unambiguous, multi-distance real-CT ground truth that
    complements the anatomical-feature RPH airway phantom.

DATA SOURCE & LICENSE
    pylinac (MIT License) -- https://github.com/jrkerns/pylinac
    Demo data is fetched via pylinac's own demo-file mechanism (Google Cloud Storage bucket
    storage.googleapis.com/pylinac_demo_files/CatPhan504.zip). pylinac is free to use,
    publish, and open-source under MIT.
    Citation: Kerns J. (2023). pylinac. Journal of Open Source Software, 8(92), 6001.
              DOI: 10.21105/joss.06001

DATA NATURE
    The CatPhan504 demo scan is a CBCT acquisition (Varian head protocol), NOT a diagnostic CT.
    It is sufficient as an ideal-endpoint trueness baseline (node geometry is modality-independent),
    but differs in modality from the RPH diagnostic-CT data -- documented honestly in provenance.

GROUND TRUTH
    CTP404 four-node nominal in-plane spacing = 50 mm (pylinac measures node centroids; the demo
    typically reports ~49.95 mm). Derivable multi-distances: adjacent 50 mm, diagonal ~70.7 mm.

WHAT THIS SCRIPT DOES (read/write only inside CTP404/)
    1. Trigger pylinac's demo download (cached under the pylinac package's demo_files/).
    2. Extract the actual DICOM slices from the demo ZIP into CTP404/data/ (real copies,
       not a cache reference), so the dataset is self-contained in this project.

Standard library + pylinac. Paths resolved relative to this script (reusable).
"""
import os
import zipfile
import shutil

# Ensure HTTPS certificate verification works on python.org framework builds, which ship
# without the system CA bundle wired in. Point the SSL default context at certifi's bundle
# (verification stays ON; we are not disabling it). Must be set before pylinac downloads.
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except ImportError:
    pass

from pylinac.core.io import retrieve_demo_file

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
DEMO_NAME = "CatPhan504.zip"


def is_dicom(name: str) -> bool:
    """Heuristic: keep DICOM slices, skip directories and macOS/zip cruft."""
    base = os.path.basename(name)
    if not base or name.endswith("/"):
        return False
    if base.startswith(".") or "__MACOSX" in name:
        return False
    return base.lower().endswith(".dcm") or base.lower().endswith(".dicom")


def main():
    os.makedirs(DATA, exist_ok=True)

    # 1. Download (lazy-cached inside the pylinac package) and get the local ZIP path.
    zip_path = retrieve_demo_file(name=DEMO_NAME)
    print(f"[fetch] demo ZIP: {zip_path}")

    # 2. Extract the DICOM slices into CTP404/data/ as real files (flattened).
    extracted = 0
    with zipfile.ZipFile(zip_path) as zf:
        members = zf.namelist()
        dcm_members = [m for m in members if is_dicom(m)]
        if not dcm_members:
            # Some demo ZIPs store slices without a .dcm suffix; fall back to all real files.
            dcm_members = [
                m for m in members
                if not m.endswith("/") and not os.path.basename(m).startswith(".")
                and "__MACOSX" not in m
            ]
        for m in dcm_members:
            dst = os.path.join(DATA, os.path.basename(m))
            with zf.open(m) as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out)
            extracted += 1

    print(f"[fetch] extracted {extracted} DICOM file(s) -> {DATA}")
    print("[fetch] done.")


if __name__ == "__main__":
    main()
