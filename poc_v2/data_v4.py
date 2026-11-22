"""
data_v4.py -- EuroSAT-MS splits (as v3) plus, per tile, its Sentinel-1 radar tile and its
ESA CCI Biomass 2017 above-ground biomass.

    radar   : data/sar_pairs.csv (from prepare_v4_data.py) -> EuroSAT-SAR GeoTIFF, VV/VH in dB,
              scaled per band to [0, 1] with 1st/99th percentiles of the training split
    biomass : data/biomass_cci_2017.csv -> area-weighted mean AGB and SD (Mg/ha) over the
              tile footprint; stock in tCO2e = AGB * 0.47 * 44/12 * 40.96 ha
"""
from __future__ import annotations

import csv
import os

import numpy as np

import data as D
from config_v4 import AGB_TO_TCO2E_PER_HA, TILE_AREA_HA


def _read_sar(path: str) -> np.ndarray:
    import rasterio
    with rasterio.open(path) as src:
        a = src.read().astype(np.float32)                 # (2, 64, 64) VV, VH in dB
    if a.shape != (2, 64, 64):
        raise ValueError(f"unexpected radar tile shape {a.shape}: {path}")
    if not np.isfinite(a).all():
        med = np.nanmedian(a.reshape(2, -1), axis=1).reshape(2, 1, 1)
        a = np.where(np.isfinite(a), a, med)
    return a


def stock_tco2e(agb_mg_ha) -> np.ndarray:
    return np.asarray(agb_mg_ha, dtype=np.float64) * AGB_TO_TCO2E_PER_HA * TILE_AREA_HA


def load(data_dir: str, run_seed: int, manifest: str, per_class: dict | None = None,
         sar_csv: str = "data/sar_pairs.csv", cci_csv: str = "data/biomass_cci_2017.csv",
         data_root: str = "data") -> D.Dataset:
    ds = D.load("ms", data_dir, run_seed, per_class, manifest_path=manifest)
    with open(sar_csv) as fh:
        sar = {r["member"]: r["sar_file"] for r in csv.DictReader(fh)}
    with open(cci_csv) as fh:
        cci = {r["member"]: (float(r["agb_mg_ha"]), float(r["agb_sd_mg_ha"])) for r in csv.DictReader(fh)}
    raw = {}
    for name, sp in ds.splits.items():
        sp.members = [m.replace("\\", "/") for m in sp.members]          # Windows paths -> manifest keys
        miss = [m for m in sp.members if m not in sar or m not in cci]
        if miss:
            raise SystemExit(f"{len(miss)} {name} tiles lack radar or biomass, e.g. {miss[:3]}")
        raw[name] = np.stack([_read_sar(os.path.join(data_root, *sar[m].split("/"))) for m in sp.members])
        sp.agb = np.array([cci[m][0] for m in sp.members], dtype=np.float64)
        sp.agb_sd = np.array([cci[m][1] for m in sp.members], dtype=np.float64)
        sp.stock = stock_tco2e(sp.agb)
        if not np.isfinite(sp.agb).all():
            raise SystemExit(f"non-finite biomass in split {name}")
        sp.dn = None                                      # not used in v4; frees ~0.6 GB
    flat = raw["train"].transpose(1, 0, 2, 3).reshape(2, -1)
    ds.sar_lo = np.percentile(flat, 1.0, axis=1).astype(np.float32)
    ds.sar_hi = np.maximum(np.percentile(flat, 99.0, axis=1).astype(np.float32), ds.sar_lo + 1e-3)
    for name, sp in ds.splits.items():
        z = (raw[name] - ds.sar_lo.reshape(1, 2, 1, 1)) / (ds.sar_hi - ds.sar_lo).reshape(1, 2, 1, 1)
        sp.sar = np.clip(z, 0.0, 1.0).astype(np.float32)
    return ds
