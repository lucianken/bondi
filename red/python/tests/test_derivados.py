"""Derivados del historial (red.derivados): rumbo, velocidad observada y último paso por parada.

Los casos de rumbo son los de `proyectoconsola/test/backend/rumbo.test.js`.
"""

import math

import numpy as np
import pytest

from red import path_reference as R
from red.derivados import (
    proyectar_flota,
    rumbo,
    rumbo_lote,
    tlb_lbf,
    ultimos_pasos,
    vel_obs,
)
from red.lote import procesar_lote

from sintetico import CONST, T, cargar_export, pt

LAT, LON = -34.6, -58.45
M_LAT = 1 / 111195
M_LON = 1 / (111195 * math.cos(math.radians(LAT)))


def at(ts, n, e):
    """Ping a (n, e) metros del origen, a `ts` segundos."""
    return [ts, LAT + n * M_LAT, LON + e * M_LON, 20]


def cerca(a, b, tol=1.0):
    assert abs(((a - b + 540) % 360) - 180) <= tol, f"{a} != {b}"


def test_rumbo_norte_este_sur_oeste_y_diagonal():
    cerca(rumbo([at(0, 0, 0), at(60, 100, 0)]), 0)
    cerca(rumbo([at(0, 0, 0), at(60, 0, 100)]), 90)
    cerca(rumbo([at(0, 0, 0), at(60, -100, 0)]), 180)
    cerca(rumbo([at(0, 0, 0), at(60, 0, -100)]), 270)
    cerca(rumbo([at(0, 0, 0), at(60, 100, 100)]), 45)


def test_detenido_conserva_el_ultimo_rumbo_y_la_deriva_lenta_suma():
    cerca(
        rumbo([at(0, 0, 0), at(60, 0, 100), at(120, 0, 105), at(180, 3, 103), at(240, 0, 104)]), 90
    )
    cerca(rumbo([at(0, 0, 0), at(60, 0, 10), at(120, 0, 20), at(180, 0, 30)]), 90)


def test_salto_de_gps_se_ignora_y_vale_el_ultimo_tramo():
    cerca(rumbo([at(0, 0, 0), at(60, 0, 100), at(70, 5000, 100), at(120, 0, 200)]), 90)
    cerca(rumbo([at(0, 0, 0), at(60, 0, 100), at(120, 100, 100)]), 0)


def test_sin_traslacion_o_fuera_de_la_ventana_no_hay_rumbo():
    assert rumbo([at(0, 0, 0)]) is None
    assert rumbo([]) is None
    assert rumbo([at(0, 0, 0), at(60, 5, 5), at(120, 0, 8)]) is None
    assert rumbo([at(0, 0, 0), at(60, 0, 100), at(2000, 0, 101), at(2060, 0, 100)]) is None


def test_acepta_dicts_y_el_campo_del_lote_es_entero():
    a, b = ({"ts": p[0], "lat": p[1], "lon": p[2]} for p in (at(0, 0, 0), at(60, 100, 0)))
    cerca(rumbo([a, b]), 0)
    assert rumbo_lote([at(0, 0, 0), at(60, 100, -0.5)]) == 0  # 359,7 redondea a 0, no a 360
    assert rumbo_lote([at(0, 0, 0), at(60, 0, 100)]) == 90


@pytest.fixture
def bundle(tmp_path):
    return cargar_export(tmp_path / "export")


def test_velocidad_observada_sobre_el_recorrido(bundle):
    sh = bundle.lines["39"]["ida"]
    a, b = (T - 60, *pt(1000, 2)), (T, *pt(1300, 2))
    assert vel_obs(sh, a, b) == 5.0
    assert vel_obs(bundle.lines["39"]["vuelta"], a, b) == 0.0  # al revés: no negativa
    assert vel_obs(sh, (T - 300, *pt(1000, 2)), b) is None  # más de 180 s entre pings
    assert vel_obs(sh, (T - 60, *pt(1000, 80)), b) is None  # un ping lejos del recorrido
    assert vel_obs(sh, (T - 10, *pt(1000, 2)), b) == 15.0  # acotada


def test_lote_trae_rumbo_y_vel_obs_solo_con_sentido_conocido(bundle):
    h = [[T - 60 * (3 - i), *pt(600 + 150 * i, 2), 30] for i in range(4)]
    lote = {
        "snapshotTs": T,
        "coches": [
            {"id": "c", "line": "39", "lat": h[-1][1], "lon": h[-1][2], "ts": T, "speedKmh": 30},
            {"id": "solo", "line": "39", "lat": h[-1][1], "lon": h[-1][2], "ts": T, "speedKmh": 0},
        ],
    }
    der = procesar_lote(lote, {"c": h, "solo": [h[-1]]}, bundle).derivados
    assert der["c"] == {"rumbo": 90, "velObs": 2.5}
    assert "solo" not in der


def test_ultimo_paso_por_parada_da_lo_mismo_que_last_bus(bundle):
    rng = np.random.default_rng(7)
    sh = bundle.lines["50"]["a"]
    flota = {}
    for k in range(25):
        x0, paso = rng.uniform(-300, 2500), rng.choice([-120.0, 0.0, 90.0, 160.0, 300.0])
        n = int(rng.integers(1, 15))
        pts = [pt(x0 + paso * i + rng.normal(0, 10), rng.normal(0, 25)) for i in range(n)]
        ts = T - 1200 + 60 * np.arange(n) + rng.integers(0, 30)
        flota[f"v{k}"] = (
            ts.astype(float),
            np.array([p[0] for p in pts]),
            np.array([p[1] for p in pts]),
        )
    proy = proyectar_flota(sh, flota)
    d_t = np.concatenate([sh.stops_m, rng.uniform(0, sh.length_m, 40)])
    encontrados = 0
    for yo in list(flota)[:8]:
        ts_ping = float(flota[yo][0][-1]) + float(rng.integers(-200, 200))
        otros = [
            {"pings": list(zip(*(x.tolist() for x in f), strict=True))}
            for v, f in flota.items()
            if v != yo
        ]
        pasos = ultimos_pasos(proy, d_t, ts_ping, excluir=yo)
        for i, dt in enumerate(d_t):
            ref = R.last_bus(CONST, sh, otros, float(dt), ts_ping)
            assert tlb_lbf(CONST, float(pasos[i]), ts_ping) == ref
            encontrados += ref[1]
    assert encontrados > 20  # el caso no es trivial


def test_ultimos_pasos_de_la_linea_con_y_sin_cache_dan_lo_mismo(bundle):
    from red.derivados import ultimos_pasos_linea
    from red.proyeccion import CacheProyecciones

    flota = {}
    for k, x0 in enumerate((0.0, 700.0, 1400.0)):
        pts = [pt(x0 + 150 * i, 2) for i in range(8)]
        flota[f"v{k}"] = (
            T - 600 + 60 * np.arange(8.0),
            np.array([p[0] for p in pts]),
            np.array([p[1] for p in pts]),
        )
    sin = ultimos_pasos_linea(bundle, "50", flota, T)
    con = ultimos_pasos_linea(bundle, "50", flota, T, cache=CacheProyecciones())
    assert sin.keys() == con.keys() == {"a", "b"}
    for sid in sin:
        np.testing.assert_array_equal(sin[sid], con[sid])
    assert np.isfinite(sin["a"]).sum() >= 3  # las paradas del tronco ya tuvieron un paso
