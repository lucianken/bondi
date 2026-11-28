"""Equivalencia de la mudanza (F1.5): `red` da lo mismo que el código original.

Local, no corre en la CI (marcador `equivalencia`, excluido por defecto). Importa en paralelo el
código original de `prediccion colectivos` (solo lectura) y el de `red`, y compara salidas
exactas, sin tolerancia:

1. Fixture de paridad (`proyectoconsola/test/fixtures/path_parity.json`): cada caso por
   `predict_from_raw` de la referencia viva (`prediccion/inference/path_reference.py`), de la
   copia fijada del replay (`prediccion/replay/pinned/`) y de `red`; cada punto por
   `snap_to_route`.
2. Un día de grabación: primitivas sobre todos los pings de las líneas (proyección exacta y
   rápida, máscaras de compatibilidad, tiempo, map de sufijos, paradas por tramo) y el replay
   completo (`replay.core.evaluate_line`, variantes base, sentido y ramal) con `red` en lugar de
   `pinned/`, incluidos los reemplazos en tiempo de ejecución de `memoized()`.

Variables de entorno (las que faltan saltean la parte que las necesita):
  RED_EQUIV_PREDICCION   raíz de `prediccion colectivos` (obligatoria)
  RED_EQUIV_FIXTURE      path_parity.json
  RED_EQUIV_MODELO       export; por defecto `data/ml/export/<model_version del fixture>`
  RED_EQUIV_RECORRIDOS   line_shapes/ (por defecto `../proyectoconsola/data/line_shapes`)
  RED_EQUIV_GRABACIONES  directorio de los `.ndjson.gz` (p. ej. Z:/grabaciones)
  RED_EQUIV_DIA          día a reproducir (2026-09-15)
  RED_EQUIV_LINEAS       líneas (26,39,42,168)
  RED_EQUIV_SALIDA       JSON donde se escribe el resumen (opcional)

Uso: pytest -m equivalencia -s tests/test_equivalencia.py
"""

import importlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.equivalencia

RESUMEN: dict = {}


def _ruta(v):
    return Path(v) if v else None


@pytest.fixture(scope="module")
def pred():
    raiz = _ruta(os.environ.get("RED_EQUIV_PREDICCION"))
    if raiz is None or not (raiz / "prediccion").is_dir():
        pytest.skip("RED_EQUIV_PREDICCION no apunta a prediccion colectivos")
    if str(raiz) not in sys.path:
        sys.path.insert(0, str(raiz))
    return raiz


@pytest.fixture(scope="module")
def fixture_paridad():
    p = _ruta(os.environ.get("RED_EQUIV_FIXTURE"))
    if p is None or not p.exists():
        pytest.skip("sin RED_EQUIV_FIXTURE")
    return json.loads(p.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def modelo(pred, fixture_paridad):
    m = _ruta(os.environ.get("RED_EQUIV_MODELO"))
    if m is None:
        m = pred / "data/ml/export" / fixture_paridad["model_version"]
    if not (m / "manifest.json").exists():
        pytest.skip(f"sin export en {m}")
    return m


@pytest.fixture(scope="module")
def recorridos(pred):
    d = _ruta(os.environ.get("RED_EQUIV_RECORRIDOS"))
    if d is None:
        d = pred.parent / "proyectoconsola/data/line_shapes"
    if not d.is_dir():
        pytest.skip(f"sin recorridos en {d}")
    return d


def _sin_eta0(r):
    return {k: v for k, v in r.items() if k != "eta0_s"} | {
        "candidates": [{k: v for k, v in c.items() if k != "eta0_s"} for c in r["candidates"]]
    }


def _resumen(clave, valor):
    RESUMEN[clave] = valor
    salida = _ruta(os.environ.get("RED_EQUIV_SALIDA"))
    if salida:
        salida.write_text(json.dumps(RESUMEN, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[equivalencia] {clave}: {json.dumps(valor, ensure_ascii=False)}")


# ── 1. fixture de paridad ────────────────────────────────────────────────────


def test_fixture_de_paridad_da_lo_mismo_con_red_que_con_el_original(pred, fixture_paridad, modelo):
    from red import path_reference as red_pr

    viva = importlib.import_module("prediccion.inference.path_reference")
    fijada = importlib.import_module("prediccion.replay.pinned.path_reference")
    b_red, b_viva, b_fij = (m.load_bundle(modelo) for m in (red_pr, viva, fijada))
    t0 = time.time()
    dif_viva, dif_fij, eta0_distinto, contra_esperado = [], [], 0, 0
    estados: dict[str, int] = {}
    tol = fixture_paridad["tolerance_s"]
    for c in fixture_paridad["cases"]:
        args = (c["line"], c["vehicle"], tuple(c["user"]), c["now_ts"])
        kw = dict(
            history=c["history"],
            others=c["others"],
            user_kind=c["user_kind"],
            stop_recorridos=c["stop_recorridos"],
        )
        r = red_pr.predict_from_raw(b_red, *args, **kw)
        if r != fijada.predict_from_raw(b_fij, *args, **kw):
            dif_fij.append(c["name"])
        if _sin_eta0(r) != viva.predict_from_raw(b_viva, *args, **kw):
            dif_viva.append(c["name"])
        if r.get("eta0_s", r["eta_s"]) != r["eta_s"]:
            eta0_distinto += 1
        e = c["expected"]
        if r["status"] != e["status"] or (
            e["eta_s"] is not None and abs(r["eta_s"] - e["eta_s"]) > tol
        ):
            contra_esperado += 1
        estados[r["status"]] = estados.get(r["status"], 0) + 1
    snaps_dif = 0
    for s in fixture_paridad["snaps"]:
        a = red_pr.snap_to_route(b_red, s["line"], *s["point"])
        if a != viva.snap_to_route(b_viva, s["line"], *s["point"]) or a != fijada.snap_to_route(
            b_fij, s["line"], *s["point"]
        ):
            snaps_dif += 1
    _resumen(
        "fixture",
        {
            "modelo": str(modelo),
            "casos": len(fixture_paridad["cases"]),
            "snaps": len(fixture_paridad["snaps"]),
            "dif_vs_fijada": len(dif_fij),
            "dif_vs_viva_sin_eta0": len(dif_viva),
            "eta0_distinto_de_eta_con_defaults": eta0_distinto,
            "snaps_distintos": snaps_dif,
            "fuera_de_tolerancia_vs_expected_del_fixture": contra_esperado,
            "estados": estados,
            "segundos": round(time.time() - t0, 1),
        },
    )
    assert dif_fij == [] and dif_viva == [] and eta0_distinto == 0 and snaps_dif == 0


# ── 2. un día de grabación ───────────────────────────────────────────────────


@pytest.fixture(scope="module")
def dia(pred, recorridos):
    g = _ruta(os.environ.get("RED_EQUIV_GRABACIONES"))
    d = os.environ.get("RED_EQUIV_DIA", "2026-09-15")
    if g is None or not (g / f"{d}.ndjson.gz").exists():
        pytest.skip("sin RED_EQUIV_GRABACIONES o sin el día")
    lineas = os.environ.get("RED_EQUIV_LINEAS", "26,39,42,168").split(",")
    run = importlib.import_module("prediccion.replay.run")
    t0 = time.time()
    per_line = run.load_day(d, set(lineas), g, pred / "LABEL_LINE_MAP.json", recorridos)
    return {"dia": d, "lineas": lineas, "per_line": per_line, "carga_s": round(time.time() - t0, 1)}


def test_primitivas_sobre_todos_los_pings_del_dia(pred, dia, recorridos):
    from red import geo_assign as red_g
    from red import geometria, label_map, stops, tiempo

    proj = importlib.import_module("prediccion.pipeline.projector")
    vieja_g = importlib.import_module("prediccion.v2.geo_assign")
    rows = importlib.import_module("prediccion.v2.rows")
    viejo_stops = importlib.import_module("prediccion.models.stops")
    geo = importlib.import_module("prediccion.models.geo")
    sio = importlib.import_module("prediccion.pipeline.shapes_io")

    n_pings = n_proy = 0
    for ln in dia["lineas"]:
        data = json.loads((recorridos / f"{ln}.json").read_text(encoding="utf-8"))
        ramales = [
            r for r in data["ramales"] if r.get("shapeId") is not None and len(r["points"]) >= 2
        ]
        vs = list(dia["per_line"].get(ln, {}).values())
        if not vs:
            continue
        lat = np.concatenate([v.lat for v in vs])
        lon = np.concatenate([v.lon for v in vs])
        ts = np.concatenate([v.ts for v in vs])
        n_pings += len(lat)
        perps_v, perps_n = {}, {}
        for r in ramales:
            pts = [tuple(p) for p in r["points"]]
            for fast in (False, True):
                dv, pv = proj.ShapeIndex(pts, fast=fast).project_many(lat, lon)
                dn, pn = geometria.ShapeIndex(pts, fast=fast).project_many(lat, lon)
                np.testing.assert_array_equal(dv, dn)
                np.testing.assert_array_equal(pv, pn)
                n_proy += len(lat)
            perps_v[str(r["shapeId"])], perps_n[str(r["shapeId"])] = pv, pn
            assert proj.polyline_length_m(pts) == geometria.polyline_length_m(pts)
            sv, sn = geo.ShapeGeo(pts), geometria.ShapeGeo(pts)
            np.testing.assert_array_equal(sv.cum, sn.cum)
        mv, mn = vieja_g.compat_masks(perps_v), red_g.compat_masks(perps_n)
        assert mv.keys() == mn.keys() and all(np.array_equal(mv[k], mn[k]) for k in mv)
        for a, b in zip(rows.encode_time_np(ts), tiempo.encode_time_np(ts), strict=True):
            np.testing.assert_array_equal(a, b)
        assert viejo_stops.load_shape_stops([ln], recorridos) == stops.load_shape_stops(
            [ln], recorridos
        )
    mapa = pred / "LABEL_LINE_MAP.json"
    datos_v, datos_n = sio.load_label_line_data(mapa), label_map.load_label_line_data(mapa)
    for fecha in (None, dia["dia"]):
        for otras in (False, True):
            assert sio.resolve_label_line_index(
                datos_v, fecha, otras
            ) == label_map.resolve_label_line_index(datos_n, fecha, otras)
    assert sio.load_label_line_map(mapa, dia["dia"]) == label_map.load_label_line_map(
        mapa, dia["dia"]
    )
    _resumen(
        "primitivas_dia",
        {
            "dia": dia["dia"],
            "lineas": dia["lineas"],
            "pings": n_pings,
            "proyecciones_comparadas": n_proy,
            "carga_dia_s": dia["carga_s"],
        },
    )


def test_replay_del_dia_con_red_da_lo_mismo_que_con_la_copia_fijada(pred, dia, modelo, recorridos):
    import pandas as pd

    from red import geo_assign as red_g
    from red import path_reference as red_pr

    core = importlib.import_module("prediccion.replay.core")
    variantes = ("base", "sentido", "ramal")
    insts = core.instants_for_day(dia["dia"], step_min=10)

    def correr(pr, g):
        viejo_pr, viejo_g = core.PR, core.G
        core.PR, core.G = pr, g
        try:
            bundle = pr.load_bundle(modelo)
            out, t0 = {}, time.time()
            for ln in dia["lineas"]:
                vs = list(dia["per_line"].get(ln, {}).values())
                if not vs or ln not in bundle.lines:
                    continue
                st = core.prepare_stops(bundle, ln, recorridos, 40)
                with core.memoized():
                    assert pr.Shape.project is core._project_cached  # memoized() tomó este módulo
                    rv, ri = core.evaluate_line(
                        bundle,
                        ln,
                        vs,
                        st,
                        insts,
                        variantes,
                        dia["dia"],
                        ts_offset_s=core.CABA_TS_OFFSET_S,
                    )
                    core.MEMO.clear()
                out[ln] = (pd.DataFrame(rv), pd.DataFrame(ri))
            return out, time.time() - t0
        finally:
            core.PR, core.G = viejo_pr, viejo_g

    fijada = (core.PR, core.G)
    antes, s_antes = correr(*fijada)
    despues, s_despues = correr(red_pr, red_g)
    assert core.PR is fijada[0]
    assert antes.keys() == despues.keys()
    filas = {}
    for ln in antes:
        for i in range(2):  # veh, inst
            pd.testing.assert_frame_equal(antes[ln][i], despues[ln][i], check_exact=True)
        filas[ln] = {"veh": len(antes[ln][0]), "inst": len(antes[ln][1])}
    _resumen(
        "replay_dia",
        {
            "dia": dia["dia"],
            "variantes": list(variantes),
            "filas": filas,
            "segundos_fijada": round(s_antes, 1),
            "segundos_red": round(s_despues, 1),
        },
    )
