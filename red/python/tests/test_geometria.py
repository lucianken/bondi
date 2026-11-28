"""Geometría de recorridos (red.geometria): distancias, proyección exacta y rápida, ShapeGeo."""

import numpy as np
import pytest

from red.geometria import ShapeGeo, ShapeIndex, haversine_m, polyline_length_m
from red.path_reference import Shape

from sintetico import M, ew, pt


def _curva(n=300):
    th = np.linspace(0, 6, n)
    return [
        (-34.60 + 0.02 * np.sin(t) + 0.004 * t, -58.40 + 0.01 * np.cos(2 * t) + 0.004 * t)
        for t in th
    ]


def test_haversine_buenos_aires_montevideo():
    assert 195_000 < haversine_m(-34.61, -58.37, -34.90, -56.19) < 205_000


def test_haversine_mismo_punto_es_cero():
    assert haversine_m(-34.60, -58.38, -34.60, -58.38) == pytest.approx(0.0, abs=0.01)


def test_largo_de_una_polilinea_es_la_suma_de_sus_tramos():
    pts = ew(0)
    assert polyline_length_m(pts) == pytest.approx(3000.0, rel=2e-3)
    assert polyline_length_m(pts[:1]) == 0


def test_proyectar_sobre_una_calle_recta_da_metros_desde_el_inicio_y_error_perpendicular():
    ix = ShapeIndex(ew(0))
    d, p = ix.project(*pt(1234, 30))
    assert d == pytest.approx(1234, abs=0.5)
    assert p == pytest.approx(30, abs=0.1)
    # antes del inicio y después del final se satura en los extremos
    assert ix.project(*pt(-200, 0))[0] == pytest.approx(0.0, abs=1e-6)
    assert ix.project(*pt(3500, 0))[0] == pytest.approx(ix.total_length_m)
    assert ix.total_length_m == pytest.approx(3000.0, rel=1e-6)


def test_el_shape_expone_sus_puntos_y_metros_por_grado():
    pts = ew(0)
    ix = ShapeIndex(pts)
    np.testing.assert_array_equal(ix.pts, np.array(pts))
    assert ix.mpd == M


def test_proyectar_muchos_puntos_da_lo_mismo_que_uno_por_uno():
    shape = _curva()
    ix = ShapeIndex(shape)
    rng = np.random.default_rng(1)
    k = rng.integers(0, len(shape), 100)
    lat = np.array([shape[i][0] for i in k]) + rng.normal(0, 80, 100) / 111320
    lon = np.array([shape[i][1] for i in k]) + rng.normal(0, 80, 100) / 91000
    d, p = ix.project_many(lat, lon)
    for i in range(100):
        di, pi = ix.project(lat[i], lon[i])
        assert d[i] == pytest.approx(di, abs=1e-6)
        assert p[i] == pytest.approx(pi, abs=1e-6)


def test_proyeccion_rapida_equivale_a_la_exacta_cerca_del_recorrido():
    pytest.importorskip("scipy")
    shape = _curva()
    rng = np.random.default_rng(0)
    exact, fast = ShapeIndex(shape), ShapeIndex(shape, fast=True)
    k = rng.integers(0, len(shape), 400)
    lat = np.array([shape[i][0] for i in k]) + rng.normal(0, 60, 400) / 111320
    lon = np.array([shape[i][1] for i in k]) + rng.normal(0, 60, 400) / 91000
    de, pe = exact.project_many(lat, lon)
    df, pf = fast.project_many(lat, lon)
    near = pe < 300
    assert near.sum() > 300
    assert np.abs(pe - pf)[near].max() < 1.0
    # el along coincide salvo en cruces del propio recorrido (mismo perp, otro tramo)
    assert np.mean(np.abs(de - df)[near] < 2.0) > 0.97
    # lejos: el perp sigue siendo "grande" (nunca cae bajo el umbral de 150 m)
    assert (fast.project_many(lat + 0.05, lon)[1] > 150).all()


def test_shapegeo_interpola_lat_lon_y_satura_en_los_extremos():
    pts = ew(0)
    sg = ShapeGeo(pts)
    assert sg.length_m == pytest.approx(ShapeIndex(pts).total_length_m)
    la, lo = sg.latlon_at(np.array([-50.0, 1500.0, 99999.0]))
    assert (la[0], lo[0]) == pytest.approx(pts[0])
    assert (la[1], lo[1]) == pytest.approx(pt(1500, 0))
    assert (la[2], lo[2]) == pytest.approx(pts[-1])


def test_la_referencia_de_inferencia_proyecta_los_mismos_metros_que_el_entrenamiento():
    """Shape.project (referencia del cliente) y ShapeIndex.project (pipeline): misma fórmula."""
    shape = _curva()
    flat = np.asarray(shape).reshape(-1).tolist()
    ref = Shape({"id": "s", "length_m": 0.0, "points": flat, "cells": [0.0, 0.0]}, M)
    ix = ShapeIndex(shape)
    rng = np.random.default_rng(2)
    k = rng.integers(0, len(shape), 300)
    lat = np.array([shape[i][0] for i in k]) + rng.normal(0, 60, 300) / 111320
    lon = np.array([shape[i][1] for i in k]) + rng.normal(0, 60, 300) / 91000
    for la, lo in zip(lat, lon, strict=True):
        d_ref, p_ref = ref.project(la, lo)
        d_ix, p_ix = ix.project(la, lo)
        assert p_ref == pytest.approx(p_ix, abs=1e-6)
        assert d_ref == pytest.approx(d_ix, abs=1e-6)
