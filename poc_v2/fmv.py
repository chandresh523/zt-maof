"""
fmv.py -- one Fraudulently Mintable Value rule for both attack channels.

A tile contributes only if the protocol actually mints it (mint-gated).
Over-issuance is measured in tCO2e and converted at a credit price p.

Classification channel (green-spoofing):
    Q_minted(t) = mean stock of the minted class (training-split class mean of Eq. (1))
    Q_ref(t)    = mean stock of the true class
    O(t)        = 1[minted] * max(0, Q_minted - Q_ref)
    attack-attributable dO(t) = O_attacked(t) - O_clean(t)  (paired, same tile)

Quantity channel (scoped): a stand-alone CDI regressor is pushed upward;
    dQ(t) = Q_reg(x_adv) - Q_reg(x)  counted only where the committee mints the
    attacked tile with the same label it gave the clean tile.

Stocks: tCO2e per tile = CDI [tC/ha] * 44/12 * 40.96 ha.
"""
from __future__ import annotations

import numpy as np

from config import C_TO_CO2E, NUM_CLASSES, TILE_AREA_HA
from consensus import NO_MINT


def stock_tco2e(cdi_tc_ha: np.ndarray) -> np.ndarray:
    return np.asarray(cdi_tc_ha, dtype=np.float64) * C_TO_CO2E * TILE_AREA_HA


def class_mean_stock(cdi_train: np.ndarray, y_train: np.ndarray) -> np.ndarray:
    s = stock_tco2e(cdi_train)
    return np.array([s[y_train == c].mean() for c in range(NUM_CLASSES)])


def over_issuance(cons: np.ndarray, y: np.ndarray, cls_stock: np.ndarray) -> np.ndarray:
    minted = cons != NO_MINT
    q_min = np.where(minted, cls_stock[np.where(minted, cons, 0)], 0.0)
    return np.where(minted, np.maximum(0.0, q_min - cls_stock[y]), 0.0)


def attributable(o_attacked: np.ndarray, o_clean: np.ndarray) -> dict:
    d = o_attacked - o_clean
    return {"gross_tco2e": float(np.clip(d, 0, None).sum()),
            "net_tco2e": float(d.sum()),
            "tiles_increased": int((d > 0).sum())}


def summarize(o: np.ndarray) -> dict:
    return {"total_tco2e": float(o.sum()), "tiles": int((o > 0).sum())}
