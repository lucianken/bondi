"""Equivalencia de la mudanza (F1.5): `red` da lo mismo que el código original.

Local, no corre en la CI (marcador `equivalencia`, excluido por defecto). Importa en paralelo el
código original de `prediccion colectivos` (solo lectura) y el de `red`, y compara salidas
exactas, sin tolerancia:

1. Fixture de paridad (`proyectoconsola/test/fixtures/path_parity.json`): cada caso por
   `predict_from_raw` de la referencia viva (`prediccion/inference/path_reference.py`), de la
   copia fijada del replay (`prediccion/replay/pinned/`) y de `red`; cada punto por
   `snap_to_route`.
   Además, `desde_recorrido(recorrido_coche(...))` (F1.7) da lo mismo que `predict_from_raw`.
2. Un día de grabación: primitivas sobre todos los pings de las líneas (proyección exacta y
   rápida, máscaras de compatibilidad, tiempo, map de sufijos, paradas por tramo) y el replay
   completo (`replay.core.evaluate_line`, variantes base, sentido y ramal) con `red` en lugar de
   `pinned/`, incluidos los reemplazos en tiempo de ejecución de `memoized()`.
3. Identificación de recorrido del lote (F1.7) sobre el mismo día: la lectura de la grabación de
   `red.grabacion` da los mismos pings que `read_day`; `procesar_lote` (con caché, en 1 y 2
   procesos)
   da lo mismo que `recorrido_coche` coche por coche en cada lote; y `ultimos_pasos` da lo mismo que
   `last_bus` del original.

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
    from red import recorrido as red_rec

    viva = importlib.import_module("prediccion.inference.path_reference")
    fijada = importlib.import_module("prediccion.replay.pinned.path_reference")
    b_red, b_viva, b_fij = (m.load_bundle(modelo) for m in (red_pr, viva, fijada))
    t0 = time.time()
    dif_viva, dif_fij, dif_partida, eta0_distinto, contra_esperado = [], [], [], 0, 0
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
        rc = red_rec.recorrido_coche(b_red, c["line"], c["vehicle"], c["history"])
        partida = red_rec.desde_recorrido(
            b_red,
            rc,
            tuple(c["user"]),
            c["now_ts"],
            c["others"],
            c["user_kind"],
            c["stop_recorridos"],
        )
        if partida != r:
            dif_partida.append(c["name"])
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
            "dif_desde_recorrido_vs_predict_from_raw": len(dif_partida),
            "dif_vs_viva_sin_eta0": len(dif_viva),
            "eta0_distinto_de_eta_con_defaults": eta0_distinto,
            "snaps_distintos": snaps_dif,
            "fuera_de_tolerancia_vs_expected_del_fixture": contra_esperado,
            "estados": estados,
            "segundos": round(time.time() - t0, 1),
        },
    )
    assert dif_fij == [] and dif_viva == [] and dif_partida == []
    assert eta0_distinto == 0 and snaps_dif == 0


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


# ── 3. identificación de recorrido del lote (F1.7) ───────────────────────────


@pytest.fixture(scope="module")
def dia_red(pred, dia):
    from red.grabacion import leer_dia
    from red.label_map import load_label_line_map

    lm = load_label_line_map(pred / "LABEL_LINE_MAP.json", on_date=dia["dia"])
    g = _ruta(os.environ.get("RED_EQUIV_GRABACIONES")) / f"{dia['dia']}.ndjson.gz"
    t0 = time.time()
    datos = leer_dia(g, lm, set(dia["lineas"]))
    return {"datos": datos, "lectura_s": round(time.time() - t0, 1)}


def test_lectura_de_la_grabacion_da_los_mismos_pings_que_read_day(pred, dia, dia_red):
    day = importlib.import_module("prediccion.v2.day")
    sio = importlib.import_module("prediccion.pipeline.shapes_io")
    idx = sio.resolve_label_line_index(
        sio.load_label_line_data(pred / "LABEL_LINE_MAP.json"), on_date=dia["dia"]
    )
    lm = {s: v["line"] for s, v in idx.items()}
    g = _ruta(os.environ.get("RED_EQUIV_GRABACIONES")) / f"{dia['dia']}.ndjson.gz"
    vehiculos, _, _ = day.read_day(g, lm, set(dia["lineas"]), None, 30, False)
    ref = {}
    for vid, rec in vehiculos.items():
        ln = lm.get(rec["label"].split("-")[-1]) if rec["label"] else None
        if ln in dia["lineas"] and rec["obs"]:
            obs = np.array([o[:4] for o in rec["obs"]], dtype=np.float64)
            ref[vid] = (ln, rec["label"], obs)
    nuevo = dia_red["datos"]
    assert ref.keys() == nuevo.keys()
    for vid in ref:
        assert ref[vid][:2] == nuevo[vid][:2]
        np.testing.assert_array_equal(ref[vid][2], nuevo[vid][2])
    n_pings = int(sum(len(v[2]) for v in ref.values()))
    _resumen("lectura_grabacion", {"coches": len(ref), "pings": n_pings, "s": dia_red["lectura_s"]})


def test_lote_da_lo_mismo_que_coche_por_coche_en_el_dia(dia, dia_red, modelo):
    from red import path_reference as red_pr
    from red import recorrido as red_rec
    from red.grabacion import hora_ba, lote_en
    from red.lote import ProcesadorLotes, procesar_lote
    from red.proyeccion import CacheProyecciones

    bundle = red_pr.load_bundle(modelo)
    datos = {k: v for k, v in dia_red["datos"].items() if v[0] in bundle.lines}
    paso = int(os.environ.get("RED_EQUIV_LOTE_CADA_S", "600"))
    instantes = range(hora_ba(dia["dia"], "06:00"), hora_ba(dia["dia"], "23:00") + 1, paso)
    cache = CacheProyecciones()
    n_lotes = n_coches = n_cand = dif1 = dif2 = 0
    with ProcesadorLotes(modelo, procesos=2) as pl:
        for T in instantes:
            lote, hist = lote_en(datos, T, 1200)
            uno = procesar_lote(lote, hist, bundle, cache=cache)
            dos = procesar_lote(lote, hist, bundle, procesador=pl)
            for c in lote["coches"]:
                if c["id"] not in uno.internos:
                    continue
                v = {
                    "lat": c["lat"],
                    "lon": c["lon"],
                    "ts": c["ts"],
                    "speed_mps": c["speedKmh"] / 3.6,
                }
                pings = [
                    {"ts": float(a), "lat": float(b), "lon": float(x)}
                    for a, b, x, _ in hist[c["id"]]
                ]
                ref = red_rec.recorrido_coche(bundle, c["line"], v, pings)
                dif1 += uno.internos[c["id"]] != ref
                dif2 += dos.internos.get(c["id"]) != ref
                n_coches += 1
                n_cand += len(ref.candidatos)
            assert uno.recorridos == dos.recorridos
            n_lotes += 1
    resumen = {"lotes": n_lotes, "coches": n_coches, "candidatos": n_cand}
    _resumen("lote_vs_coche_por_coche", resumen | {"dif_1_proceso": dif1, "dif_2_procesos": dif2})
    assert dif1 == 0 and dif2 == 0 and n_coches > 0


def test_ultimo_paso_por_parada_da_lo_mismo_que_last_bus_del_original(pred, dia, dia_red, modelo):
    from red import path_reference as red_pr
    from red.derivados import proyectar_flota, tlb_lbf, ultimos_pasos
    from red.grabacion import hora_ba, lote_en

    viva = importlib.import_module("prediccion.inference.path_reference")
    bundle = red_pr.load_bundle(modelo)
    c = bundle.const
    rng = np.random.default_rng(0)
    n = encontrados = dif = 0
    for hhmm in ("08:00", "14:00", "18:00"):
        lote, hist = lote_en(dia_red["datos"], hora_ba(dia["dia"], hhmm), 1200)
        for ln in dia["lineas"]:
            if ln not in bundle.lines:
                continue
            ids = [x["id"] for x in lote["coches"] if x["line"] == ln]
            flota = {}
            for vid in ids:
                h = np.asarray(hist[vid], dtype=np.float64)
                flota[vid] = (h[:, 0], h[:, 1], h[:, 2])
            for sh in bundle.lines[ln].values():
                proy = proyectar_flota(sh, flota)
                for yo in rng.choice(ids, size=min(6, len(ids)), replace=False):
                    ts = float(flota[yo][0][-1])
                    otros = [
                        {
                            "pings": [
                                (float(t), float(a), float(b)) for t, a, b in zip(*f, strict=True)
                            ]
                        }
                        for v, f in flota.items()
                        if v != yo
                    ]
                    pasos = ultimos_pasos(proy, sh.stops_m, ts, excluir=yo)
                    for i, d_t in enumerate(sh.stops_m):
                        ref = viva.last_bus(c, sh, otros, float(d_t), ts)
                        dif += tlb_lbf(c, float(pasos[i]), ts) != ref
                        encontrados += ref[1]
                        n += 1
    resumen = {"filas": n, "con_coche_de_adelante": encontrados, "dif": dif}
    _resumen("ultimos_pasos_vs_last_bus", resumen)
    assert dif == 0 and encontrados > 0
