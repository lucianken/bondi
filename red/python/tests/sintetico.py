"""Geometría y export sintéticos para los tests: calles rectas alrededor de un punto de Buenos
Aires.

La red ONNX del export se reemplaza por `RedFalsa` (ETA = metros restantes / 5 m/s + 100 s por
unidad de
`ts_age_norm`).
"""

import json
import math

import numpy as np

from red import geo_assign as G
from red.geometria import ShapeGeo

M = 111_320.0
LAT0 = -34.60
LON0 = -58.50
KM = 3000.0


def pt(east_m: float, north_m: float) -> tuple[float, float]:
    """Punto a `east_m` metros al este y `north_m` al norte de (LAT0, LON0)."""
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))


def ew(north_m: float, reverse: bool = False, length_m: float = KM) -> list[tuple[float, float]]:
    """Calle este-oeste a `north_m` metros al norte de LAT0, un punto cada 100 m."""
    pts = [pt(x, north_m) for x in np.arange(0, length_m + 1, 100.0)]
    return pts[::-1] if reverse else pts


def ns(east_m: float, north_from: float, north_to: float) -> list[tuple[float, float]]:
    """Calle norte-sur a `east_m` m al este de LON0, de north_from a north_to, cada 100 m."""
    step = 100.0 if north_to > north_from else -100.0
    return [pt(east_m, n) for n in np.arange(north_from, north_to + step / 2, step)]


CONST = {
    "seg_base_m": 250.0,
    "max_seg": 160,
    "stopped_mps": 0.5,
    "speed_norm_div": 30.0,
    "speed_norm_max": 2.0,
    "ts_age_div": 600.0,
    "ts_age_max": 1.5,
    "ts_age_cap_s": 600.0,
    "tss_div": 3600.0,
    "tss_max": 4.0,
    "d0_div": 50000.0,
    "d0_max": 2.0,
    "tlb_cap_s": 3600.0,
    "rem_cap_m": 80000.0,
    "min_rem_m": 100.0,
    "m_per_deg_lat": M,
    "tz_offset_s": -10800,
    "terminal_zone_m": 300.0,
}
VEL = 5.0  # m/s de la red falsa
T = 1_790_000_000  # hora del último ping del coche


class RedFalsa:
    def run(self, nombres, feed):
        assert nombres == ["eta"]
        largo = (feed["seg_len"] * feed["seg_mask"]).sum(axis=1)
        return [(largo / VEL + 100.0 * feed["state"][:, 2]).astype(np.float32)]


def shape_export(sid, name, pts):
    sg = ShapeGeo(pts)
    n = max(1, math.ceil(sg.length_m / 250.0))
    la, lo = sg.latlon_at((np.arange(n) + 0.5) * 250.0)
    return {
        "id": sid,
        "name": name,
        "short_name": name,
        "length_m": sg.length_m,
        "points": np.asarray(pts).reshape(-1).tolist(),
        "cells": np.column_stack([la, lo]).reshape(-1).tolist(),
        "stops_m": [300.0, 900.0, 1500.0, 2100.0],
    }


def escribir_export(root, lineas, stops_feature=True):
    root.mkdir(exist_ok=True)
    (root / "lines").mkdir(exist_ok=True)
    man = {
        "contract_version": "2.3",
        "constants": CONST,
        "assignment": G.manifest_params(),
        "stops_feature": stops_feature,
        "lines": {ln: i for i, ln in enumerate(lineas)},
    }
    (root / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    for ln, shapes in lineas.items():
        data = {"line": ln, "shapes": shapes}
        (root / "lines" / f"{ln}.json").write_text(json.dumps(data), encoding="utf-8")


def lineas_basicas() -> dict:
    """Export chico: ida y vuelta por la misma calle y una paralela (39); mano única al norte (42);
    dos ramales con
    tronco común al este, `b` dobla al norte en el metro 2000 (50)."""
    tronco = ew(0, length_m=2000)
    return {
        "39": [
            shape_export("ida", "IDA", ew(0)),
            shape_export("vuelta", "VUELTA", ew(0, reverse=True)),
            shape_export("paralela", "PARALELA", ew(110)),
        ],
        "42": [shape_export("norte", "NORTE", ns(500, 0, 3000))],
        "50": [
            shape_export("a", "A", tronco + [pt(2000 + x, 0) for x in range(100, 1001, 100)]),
            shape_export("b", "B", tronco + ns(2000, 100, 1000)),
        ],
    }


def cargar_export(root, lineas=None):
    """Escribe el export en `root`, lo carga y le pone la red falsa."""
    from red import path_reference as R

    escribir_export(root, lineas or lineas_basicas())
    b = R.load_bundle(root)
    b._session = RedFalsa()
    return b
