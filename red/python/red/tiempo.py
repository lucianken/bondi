"""Codificación del tiempo para el modelo: hora de Buenos Aires (UTC-3 fijo) y día de la semana.

`encode_time_np` movido tal cual desde `prediccion colectivos/prediccion/v2/rows.py` (versión vectorizada del
entrenamiento). La versión escalar de la referencia de inferencia es `red.path_reference.encode_time`; las dos dan lo
mismo para el mismo `ts` (lo verifica un test).
"""

from __future__ import annotations

import math

import numpy as np

_BA_OFFSET_S = 3 * 3600  # Buenos Aires = UTC-3 fijo, sin DST


def encode_time_np(ts: np.ndarray):
    """Equivalente vectorizado de features.encode_time (hora local BA, dow 0=lunes)."""
    local = ts.astype(np.int64) - _BA_OFFSET_S
    sec_of_day = local % 86400
    hour = sec_of_day / 3600.0
    angle = 2.0 * math.pi * hour / 24.0
    dow = ((local // 86400) + 3) % 7  # 1970-01-01 fue jueves (3)
    return np.sin(angle), np.cos(angle), dow.astype(np.int8)
