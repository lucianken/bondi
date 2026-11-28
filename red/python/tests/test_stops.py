"""Paradas por tramo (red.stops): conteo y metros a la próxima parada, proyección y carga."""

import json

import numpy as np
import pytest

from red.stops import STOP_NEXT_CAP_M, load_shape_stops, project_stops, stop_features_np

from sintetico import ew, pt

STOPS_M = [300.0, 420.0, 1010.0, 1500.0]


def test_tramo_con_dos_paradas_cuenta_dos_y_sin_paradas_cuenta_cero():
    c, _ = stop_features_np(STOPS_M, [250.0, 500.0, 0.0], [500.0, 750.0, 250.0])
    assert c.tolist() == [2, 0, 0]


def test_parada_justo_en_el_limite_pertenece_al_tramo_que_empieza_ahi():
    c, _ = stop_features_np([250.0], [0.0, 250.0], [250.0, 500.0])
    assert c.tolist() == [0, 1]


def test_metros_a_la_proxima_parada_con_tope():
    _, n = stop_features_np(STOPS_M, [0.0, 301.0, 1600.0], [250.0, 500.0, 1800.0])
    assert n.tolist() == pytest.approx([300.0, 119.0, STOP_NEXT_CAP_M])
    # la próxima parada está más lejos que el tope
    _, n = stop_features_np([5000.0], [0.0], [250.0])
    assert n.tolist() == [STOP_NEXT_CAP_M]


def test_shape_sin_paradas_cuenta_cero_y_la_proxima_es_el_tope():
    c, n = stop_features_np([], np.array([0.0, 300.0]), np.array([300.0, 600.0]))
    assert c.tolist() == [0, 0] and n.tolist() == [STOP_NEXT_CAP_M, STOP_NEXT_CAP_M]


def test_conteo_por_tramos_suma_las_paradas_del_camino():
    rng = np.random.default_rng(0)
    stops = sorted(rng.uniform(0, 5000, 20).round(2).tolist())
    edges = np.arange(0.0, 5250.0, 250.0)
    c, _ = stop_features_np(stops, edges[:-1], edges[1:])
    assert c.sum() == 20


def test_project_stops_da_metros_sobre_el_shape_ordenados():
    shape = [[-34.60, -58.40], [-34.59, -58.40]]  # ~1112 m al norte
    stops = [{"lat": -34.595, "lng": -58.4001}, {"lat": -34.598, "lng": -58.40}]
    d = project_stops(shape, stops)
    assert d == sorted(d)
    assert d[0] == pytest.approx(222.6, abs=1.0) and d[1] == pytest.approx(556.6, abs=1.0)
    assert project_stops(shape, []) == []


def test_load_shape_stops_lee_las_paradas_de_cada_ramal_del_directorio_dado(tmp_path):
    ida = ew(0)
    parada = lambda e: {"lat": pt(e, 5)[0], "lng": pt(e, 5)[1]}  # noqa: E731
    data = {
        "ramales": [
            {"shapeId": 11, "points": ida, "stops": [parada(1500), parada(250)]},
            {"shapeId": 12, "points": ida[::-1], "stops": []},
            {"shapeId": None, "points": ida, "stops": [parada(100)]},  # sin id: no cuenta
            {"shapeId": 13, "points": ida[:1], "stops": [parada(0)]},  # un solo punto: no cuenta
        ]
    }
    (tmp_path / "39.json").write_text(json.dumps(data), encoding="utf-8")
    out = load_shape_stops(["39", "999"], tmp_path)  # la 999 no tiene archivo: se ignora
    assert set(out) == {"11", "12"}
    assert out["11"] == pytest.approx([250.0, 1500.0], abs=0.5)
    assert out["12"] == []
