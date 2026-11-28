"""Codificación del tiempo (red.tiempo y red.path_reference.encode_time)."""

import math
from datetime import UTC, datetime

import numpy as np
import pytest

from red.path_reference import encode_time
from red.tiempo import encode_time_np


def _ts(texto_utc: str) -> int:
    return int(datetime.fromisoformat(texto_utc).replace(tzinfo=UTC).timestamp())


def test_mediodia_de_buenos_aires_un_viernes():
    ts = _ts("2026-11-27T15:00:00")  # 12:00 en Buenos Aires (UTC-3), viernes
    hs, hc, dow = encode_time(ts)
    assert hs == pytest.approx(0.0, abs=1e-12) and hc == pytest.approx(-1.0)
    assert dow == 4  # 0 = lunes


def test_el_dia_cambia_a_medianoche_de_buenos_aires_y_no_de_utc():
    antes = _ts("2026-11-28T02:59:59")  # viernes 23:59:59 en Buenos Aires
    despues = _ts("2026-11-28T03:00:00")  # sábado 00:00 en Buenos Aires
    assert encode_time(antes)[2] == 4 and encode_time(despues)[2] == 5
    hs, hc, _ = encode_time(despues)
    assert (hs, hc) == pytest.approx((0.0, 1.0))


def test_la_version_vectorizada_y_la_escalar_dan_lo_mismo():
    rng = np.random.default_rng(0)
    ts = rng.integers(_ts("2026-01-01T00:00:00"), _ts("2027-01-01T00:00:00"), 2000)
    hs, hc, dow = encode_time_np(ts)
    for i, t in enumerate(ts):
        s, c, d = encode_time(int(t))
        assert hs[i] == pytest.approx(s, abs=1e-12)
        assert hc[i] == pytest.approx(c, abs=1e-12)
        assert int(dow[i]) == d
    assert dow.dtype == np.int8
    assert math.isclose(float(np.hypot(hs, hc).min()), 1.0)
