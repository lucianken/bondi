"""Referencia de inferencia (red.path_reference) sobre un export sintético chico.

La red ONNX se reemplaza por una red falsa determinista (ETA = metros restantes / 5 m/s + 100 s por
cada unidad de `ts_age_norm`): así se prueba lo que hace la referencia alrededor de la red
(asignación, sentido, grupos, tramos, descuentos de tiempo) sin el export real ni onnxruntime. Que
el ONNX real dé lo mismo que el modelo entrenado es de F1.6.
"""

import json
import math

import numpy as np
import pytest

from red import geo_assign as G
from red import path_reference as R
from red.geometria import ShapeGeo

from sintetico import M, ew, ns, pt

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


def _shape(sid, name, pts):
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


def _escribir_export(root, lineas, stops_feature=True):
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


@pytest.fixture
def bundle(tmp_path):
    tronco = ew(0, length_m=2000)
    lineas = {
        # ida y vuelta por la misma calle, y una paralela a 110 m
        "39": [
            _shape("ida", "IDA", ew(0)),
            _shape("vuelta", "VUELTA", ew(0, reverse=True)),
            _shape("paralela", "PARALELA", ew(110)),
        ],
        # un solo recorrido por una calle de mano única hacia el norte
        "42": [_shape("norte", "NORTE", ns(500, 0, 3000))],
        # dos ramales con tronco común hacia el este; b dobla al norte en el metro 2000
        "50": [
            _shape("a", "A", tronco + [pt(2000 + x, 0) for x in range(100, 1001, 100)]),
            _shape("b", "B", tronco + ns(2000, 100, 1000)),
        ],
    }
    _escribir_export(tmp_path / "export", lineas)
    b = R.load_bundle(tmp_path / "export")
    b._session = RedFalsa()
    return b


def _coche(east, north=2.0, ts=T, speed=8.0):
    la, lo = pt(east, north)
    return {"lat": la, "lon": lo, "speed_mps": speed, "ts": ts}


def _historial_al_este(hasta, n=4, paso=150.0, ts=T, north=2.0):
    out = []
    for i in range(n):
        la, lo = pt(hasta - paso * (n - i), north)
        out.append({"ts": ts - 60 * (n - i), "lat": la, "lon": lo})
    return out


# ── carga ────────────────────────────────────────────────────────────────────


def test_carga_el_export_con_sus_lineas_recorridos_y_paradas(bundle):
    assert set(bundle.lines) == {"39", "42", "50"}
    assert set(bundle.lines["39"]) == {"ida", "vuelta", "paralela"}
    assert bundle.const["min_rem_m"] == 100.0
    assert bundle.lines["39"]["ida"].stops_m.tolist() == [300.0, 900.0, 1500.0, 2100.0]


def test_un_export_con_paradas_por_tramo_sin_stops_m_se_rechaza(tmp_path):
    sh = _shape("ida", "IDA", ew(0))
    del sh["stops_m"]
    _escribir_export(tmp_path / "export", {"39": [sh]})
    with pytest.raises(ValueError, match="stops_m"):
        R.load_bundle(tmp_path / "export")


# ── estado y tramos ──────────────────────────────────────────────────────────


def test_vector_de_estado_normaliza_y_satura():
    v = R.state_vector(
        CONST, speed=60.0, ts_age=1200, tss=None, d0=200_000, tlb=10, lbf=True, rem=10
    )
    assert v.shape == (9,) and v.dtype == np.float32
    assert v[0] == pytest.approx(2.0)  # 60 / 30 = 2, en el tope
    assert v[1] == 0.0  # no está detenido
    assert v[2] == pytest.approx(1.5)  # 1200 / 600 = 2 -> tope 1,5
    assert v[3] == 0.0  # tss desconocido cuenta como 0
    assert v[4] == pytest.approx(2.0)
    assert v[6] == 1.0 and v[8] == 1.0
    quieto = R.state_vector(CONST, 0.1, 0, float("nan"), 0, 0, False, 0, start_unknown=False)
    assert quieto[1] == 1.0 and quieto[3] == 0.0 and quieto[8] == 0.0


def test_tramos_cubren_el_camino_alineados_a_la_grilla(bundle):
    sh = bundle.lines["39"]["ida"]
    seg = R.build_segments(CONST, sh, 130.0, 1000.0)
    assert seg["seg_len"].sum() == pytest.approx(1000.0)
    assert seg["seg_len"][0] == pytest.approx(120.0)  # primer tramo parcial: [130, 250)
    assert seg["seg_mid_m"][0] == pytest.approx(125.0)
    # paradas en 300 y 900 caen en [250, 500) y [750, 1000); la de 1500 no llega (fin en 1130)
    assert seg["seg_stop_n"].tolist() == [0, 1, 0, 1, 0]
    assert len(seg["seg_lat"]) == len(seg["seg_len"])


def test_camino_largo_agranda_el_paso_sin_pasar_el_maximo_de_tramos(bundle):
    sh = bundle.lines["39"]["ida"]
    seg = R.build_segments(CONST, sh, 0.0, 80_000.0)
    assert len(seg["seg_len"]) <= CONST["max_seg"]
    assert seg["seg_len"].sum() == pytest.approx(80_000.0)
    assert seg["seg_len"].max() % 250.0 == 0 and seg["seg_len"].max() > 250.0


def test_eta_de_varios_candidatos_juntos_es_la_misma_que_de_a_uno(bundle):
    sh = bundle.lines["39"]["ida"]
    cands = [dict(shape=sh, d0=100.0, rem=400.0), dict(shape=sh, d0=200.0, rem=2500.0)]
    juntos = R.eta_on_shapes(bundle, "39", cands, T, 8.0, 0.0)
    for k, e in zip(cands, juntos, strict=True):
        solo = R.eta_on_shape(bundle, "39", sh, k["d0"], k["rem"], T, 8.0, 0.0)
        assert e == pytest.approx(solo, abs=1e-3)
        assert solo == pytest.approx(k["rem"] / VEL, abs=1e-2)


# ── punto del usuario ────────────────────────────────────────────────────────


def test_ajuste_del_punto_del_usuario_al_recorrido(bundle):
    s = R.snap_to_route(bundle, "39", *pt(1500, 30))
    assert s["on_route"] is True and s["perp"] == pytest.approx(30.0, abs=0.1)
    assert (s["lat"], s["lon"]) == pytest.approx(pt(1500, 0))
    assert R.snap_to_route(bundle, "39", *pt(1500, 50))["on_route"] is False
    assert R.snap_to_route(bundle, "999", *pt(0, 0)) is None


def test_shapes_que_sirven_un_punto_y_una_parada(bundle):
    us = R.user_shapes(bundle, "39", pt(1500, 3))
    assert us["ida"] == (True, None) and us["vuelta"] == (True, None)
    assert us["paralela"] == (False, "usuario_fuera_del_recorrido")  # a 107 m, más que TOL_M
    lejos = R.user_shapes(bundle, "39", pt(1500, 400))
    assert all(v == (False, "usuario_fuera_del_recorrido") for v in lejos.values())
    # parada del tronco que solo sirve el ramal A (por nombre)
    par = R.user_shapes(bundle, "50", pt(1500, 5), "parada", ["A"])
    assert par == {"a": (True, None), "b": (False, "no_sirve_parada")}
    # parada sin recorridos por nombre: se asocia por cercanía (<= 25 m)
    assert R.user_shapes(bundle, "50", pt(1500, 5), "parada", [])["b"] == (True, None)
    assert R.user_shapes(bundle, "50", pt(1500, 40), "parada", [])["b"] == (
        False,
        "no_sirve_parada",
    )


# ── coche de adelante ────────────────────────────────────────────────────────


def test_coche_de_adelante_que_paso_por_el_punto_y_que_todavia_no_paso(bundle):
    sh = bundle.lines["39"]["ida"]
    # otro coche hacia el este, 150 m por minuto, cruza el metro 1500 entre los pings de 1400 y 1550
    paso = [(T - 600 + 60 * i, *pt(800 + 150 * i, 2)) for i in range(6)]
    tlb, found = R.last_bus(CONST, sh, [{"pings": paso}], 1500.0, T)
    t_cruce = T - 600 + 60 * 4 + 60 * (100 / 150)
    assert found and tlb == pytest.approx(T - t_cruce)
    atras = [(T - 600 + 60 * i, *pt(200 + 100 * i, 2)) for i in range(5)]
    assert R.last_bus(CONST, sh, [{"pings": atras}], 1500.0, T) == (R.STATE_FALLBACK_TLB_S, False)
    # un coche que va al revés no cuenta como coche de adelante
    al_reves = [(T - 600 + 60 * i, *pt(1550 - 150 * i, 2)) for i in range(6)]
    assert R.last_bus(CONST, sh, [{"pings": al_reves}], 1500.0, T)[1] is False


# ── predict_from_raw ─────────────────────────────────────────────────────────


def test_linea_fuera_del_modelo_no_predice(bundle):
    r = R.predict_from_raw(bundle, "999", _coche(1000), pt(2000, 0), T)
    assert r["status"] == "linea_fuera_del_modelo" and r["eta_s"] is None


def test_coche_con_historial_hacia_el_este_viene_seguro_por_la_ida(bundle):
    r = R.predict_from_raw(
        bundle, "39", _coche(1000), pt(2000, 2), T + 60, history=_historial_al_este(1000)
    )
    assert r["status"] == "ok" and r["shape_id"] == "ida"
    assert r["group"] == "seguro" and r["sense"] == "historial"
    motivos = {d["shape_id"]: d["reason"] for d in r["discarded"]}
    assert motivos == {"vuelta": "sentido_incoherente", "paralela": "coche_fuera_del_recorrido"}
    # red falsa: 1000 m / 5 m/s + 100 * (60 s / 600) = 210 s desde el ping; menos 60 s de antigüedad
    assert r["eta_s"] == pytest.approx(150.0, abs=0.5)
    assert r["eta0_s"] == r["eta_s"]
    (c,) = r["candidates"]
    assert c["rem_m"] == pytest.approx(1000.0, abs=0.5) and c["last_bus_found"] is False


def test_corrimiento_del_sello_y_hora_de_la_foto(bundle):
    kw = dict(history=_historial_al_este(1000))
    base = R.predict_from_raw(bundle, "39", _coche(1000), pt(2000, 2), T + 60, **kw)
    corr = R.predict_from_raw(
        bundle, "39", _coche(1000), pt(2000, 2), T + 60, ts_offset_s=30.0, **kw
    )
    assert corr["eta0_s"] == pytest.approx(base["eta_s"])
    assert corr["eta_s"] == pytest.approx(base["eta_s"] - 30.0)
    # la antigüedad que ve el modelo es la de la foto (snapshot_ts); el descuento, desde now_ts
    foto = R.predict_from_raw(bundle, "39", _coche(1000), pt(2000, 2), T + 60, snapshot_ts=T, **kw)
    assert foto["eta_s"] == pytest.approx(1000 / VEL - 60.0, abs=0.5)


def test_usuario_atras_del_coche_es_pasado_y_muy_cerca_es_llegando(bundle):
    kw = dict(history=_historial_al_este(1000))
    assert R.predict_from_raw(bundle, "39", _coche(1000), pt(500, 2), T, **kw)["status"] == "pasado"
    r = R.predict_from_raw(bundle, "39", _coche(1000), pt(1050, 2), T, **kw)
    assert r["status"] == "llegando" and r["eta_s"] == 0.0 and r["eta0_s"] == 0.0


def test_sin_historial_en_ida_y_vuelta_el_eta_es_provisional(bundle):
    r = R.predict_from_raw(bundle, "39", _coche(1000), pt(2000, 2), T)
    assert r["status"] == "provisional" and r["group"] == "provisional"
    assert r["shape_id"] == "ida" and r["sense"] is None
    assert {k["shape_id"]: k["reason"] for k in r["provisional"]} == {
        "ida": None,
        "vuelta": "ya_paso",
    }


def test_calle_de_mano_unica_da_el_sentido_sin_historial_y_marca_la_cabecera(bundle):
    r = R.predict_from_raw(bundle, "42", _coche(500, north=100, speed=0.0), pt(500, 2000), T)
    assert r["status"] == "ok" and r["sense"] == "geometria" and r["group"] == "seguro"
    assert r["en_cabecera"] is True
    lejos = R.predict_from_raw(bundle, "42", _coche(500, north=1000, speed=0.0), pt(500, 2000), T)
    assert lejos["status"] == "ok" and lejos["en_cabecera"] is False


def test_coche_en_el_tronco_y_usuario_en_un_solo_ramal_es_puede_venir(bundle):
    r = R.predict_from_raw(bundle, "50", _coche(1000), pt(2500, 2), T)
    assert r["status"] == "ok" and r["group"] == "puede_venir" and r["depends_on"] == ["a"]
    assert {k["shape_id"]: k["passes"] for k in r["compatible"]} == {"a": True, "b": False}


def test_coche_lejos_de_todo_recorrido_no_tiene_candidatos(bundle):
    r = R.predict_from_raw(bundle, "39", _coche(1000, north=500), pt(2000, 2), T)
    assert r["status"] == "sin_candidatos" and r["candidates"] == []


def test_con_coche_de_adelante_el_candidato_lo_registra(bundle):
    otro = [(T - 600 + 60 * i, *pt(1000 + 150 * i, 2)) for i in range(8)]
    r = R.predict_from_raw(
        bundle,
        "39",
        _coche(1000),
        pt(2000, 2),
        T,
        history=_historial_al_este(1000),
        others=[{"pings": otro}],
    )
    assert r["candidates"][0]["last_bus_found"] is True
