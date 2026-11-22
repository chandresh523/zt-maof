"""
pack_v4_bundle.py -- one zip with everything a second machine needs to run PoC v4 seeds:
code, the 12,000-tile pool, the paired radar tiles, the biomass table and the pretrained weights.

    .venv/bin/python pack_v4_bundle.py        # writes ../zt_maof_v4_bundle.zip (about 2.5-3 GB)
"""
from __future__ import annotations

import csv
import glob
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "zt_maof_v4_bundle.zip")


def main():
    rel = []
    rel += [os.path.basename(f) for f in sorted(glob.glob(os.path.join(ROOT, "*.py")))]
    rel += [os.path.basename(f) for f in sorted(glob.glob(os.path.join(ROOT, "*.sh")))]
    rel += [os.path.basename(f) for f in sorted(glob.glob(os.path.join(ROOT, "*.ipynb")))]
    rel += [f for f in ("SETUP_WINDOWS.md", "SETUP_SECOND_MAC.md", "PREREGISTRATION_v4.md", "PREREGISTRATION_v4.sha256",
                        "results_v4/_stale/pre_amend3/attacks_v4.py")       # the last one: verify_hybrid_v4.py
            if os.path.exists(os.path.join(ROOT, f))]
    rel += ["data/eurosat_ms_pool_manifest.txt", "data/sar_pairs.csv", "data/biomass_cci_2017.csv"]
    with open(os.path.join(ROOT, "data/eurosat_ms_pool_manifest.txt")) as fh:
        rel += ["data/ms_pool/" + ln.strip() for ln in fh if ln.strip()]
    with open(os.path.join(ROOT, "data/sar_pairs.csv")) as fh:
        rel += ["data/" + r["sar_file"] for r in csv.DictReader(fh)]
    rel += [os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(ROOT, "models/torch/hub/checkpoints/*.pth"))]
    for repo in glob.glob(os.path.join(ROOT, "models/hf/hub/models--timm--*")):
        rel += [os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(repo, "refs", "*"))]
        rel += [os.path.relpath(f, ROOT) for f in glob.glob(os.path.join(repo, "snapshots", "*", "*"))]
    missing = [r for r in rel if not os.path.exists(os.path.join(ROOT, r))]
    if missing:
        raise SystemExit(f"{len(missing)} files missing, e.g. {missing[:3]}")
    total = sum(os.path.getsize(os.path.join(ROOT, r)) for r in rel)
    print(f"packing {len(rel)} files, {total / 1e9:.2f} GB -> {OUT}", flush=True)
    with zipfile.ZipFile(OUT + ".tmp", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for i, r in enumerate(rel, 1):
            z.write(os.path.join(ROOT, r), arcname="zt_maof_v4/" + r.replace(os.sep, "/"))   # follows symlinks
            if i % 5000 == 0:
                print(f"  {i}/{len(rel)}", flush=True)
    os.replace(OUT + ".tmp", OUT)
    print(f"done: {OUT} ({os.path.getsize(OUT) / 1e9:.2f} GB)")


if __name__ == "__main__":
    main()
