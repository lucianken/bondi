"""Identificación de recorrido (red.recorrido, red.lote, red.ramal) sobre el export sintético.

Reglas de `docs/contratos/recorrido.md` ejercidas a través de `procesar_lote` (el lote entero, como
lo pide el caché),
y equivalencias: `procesar_lote` contra `recorrido_coche` coche por coche, con caché o sin ella, en
uno o dos procesos.
"""

import time

import numpy as np
import pytest

from red import path_reference as R
from red import recorrido as REC
from red.lote import ErrorProcesador, ProcesadorLotes, procesar_lote, recorridos_de_coches
from red.proyeccion import CacheProyecciones, proyectar
from red.ramal import PriorTabla, ReglaV0, cargar_identificador

from sintetico import T, cargar_export, pt


@pytest.fixture
def bundle(tmp_path):
    return cargar_export(tmp_path / "export")


def _pings_al_este(desde, n, paso=150.0, ts=T, north=2.0):
    """n pings hacia el este que terminan en `desde + paso*(n-1)` a la hora ts (uno por minuto)."""
    return [[ts - 60 * (n - 1 - i), *pt(desde + paso * i, north), 30.0] for i in range(n)]


def _lote(coches_hist: dict, snap=T):
    """{id: (línea, historial [[ts, lat, lon, speedKmh], ...])} -> (lote, historial) del pedido."""
    coches, hist = [], {}
    for vid, (line, h) in coches_hist.items():
        ts, la, lo, v = h[-1]
        coches.append({"id": vid, "line": line, "lat": la, "lon": lo, "ts": ts, "speedKmh": v})
        hist[vid] = h
    return {"snapshotTs": snap, "serverTime": snap + 30, "coches": coches}, hist


def _candidatos(rec):
    return [(c["shape_id"], c["p"], c["sentido"]) for c in rec["candidatos"]]


# ── reglas a través del lote ─────────────────────────────────────────────────


def test_reglas_del_recorrido_por_lote(bundle):
    lote, hist = _lote(
        {
            "este": ("39", _pings_al_este(600, 4)),  # ida y vuelta: sentido por historial
            "solo": ("39", [[T, *pt(1000, 2), 0.0]]),  # sin historial: provisional
            "quieto": ("39", [[T - 120, *pt(1000, 2), 0], [T, *pt(1005, 2), 0]]),
            "atras": (
                "39",
                _pings_al_este(600, 4, paso=-150.0),
            ),  # hacia el oeste: va por la vuelta
            "paralela": ("39", [[T, *pt(1000, 110), 0.0]]),
            "ruido": ("39", [[T - 60, *pt(850, 12), 0], [T, *pt(1000, -8), 0]]),
            "norte": ("42", [[T, *pt(500, 1000), 0.0]]),  # mano única: sentido por geometría
            "tronco": ("50", _pings_al_este(600, 4)),  # dos ramales compatibles con sentido
            "lejos": ("39", [[T, *pt(1000, 500), 0.0]]),
            "sin_modelo": ("999", [[T, *pt(1000, 2), 0.0]]),
            "viejo": ("39", [[T - 900, *pt(1000, 2), 0.0]]),
        }
    )
    lote["coches"].append(
        {"id": "sin_ts", "line": "39", "lat": pt(1000, 2)[0], "lon": pt(1000, 2)[1]}
    )
    r = procesar_lote(lote, hist, bundle, diag=True).recorridos
    assert _candidatos(r["este"]) == [("ida", 1.0, "adelante")]
    assert r["este"]["diag"]["fuente_sentido"] == "historial"
    assert _candidatos(r["solo"]) == [
        ("ida", 0.5, "sin_confirmar"),
        ("vuelta", 0.5, "sin_confirmar"),
    ]
    assert _candidatos(r["quieto"]) == _candidatos(r["solo"])
    assert _candidatos(r["atras"]) == [("vuelta", 1.0, "adelante")]
    ev = {e["shape_id"]: e for e in r["atras"]["diag"]["evaluados"]}
    assert ev["ida"]["descartado"] == "sentido_incoherente" and "descartado" not in ev["vuelta"]
    assert ev["paralela"]["descartado"] == "coche_fuera_del_recorrido"
    assert _candidatos(r["paralela"]) == [
        ("paralela", 1.0, "adelante")
    ]  # un solo compatible: p = 1
    assert [c[0] for c in _candidatos(r["ruido"])] == ["ida"]
    assert _candidatos(r["norte"]) == [("norte", 1.0, "adelante")]
    assert r["norte"]["diag"]["fuente_sentido"] == "geometria"
    assert _candidatos(r["tronco"]) == [("a", 0.5, "adelante"), ("b", 0.5, "adelante")]
    assert (
        r["lejos"]["candidatos"] == []
        and r["lejos"]["diag"]["motivo"] == "coche_fuera_del_recorrido"
    )
    assert "sin_modelo" not in r
    assert r["viejo"]["candidatos"] == [] and r["viejo"]["diag"]["motivo"] == "ping_viejo"
    assert r["sin_ts"]["candidatos"] == [] and r["sin_ts"]["diag"]["motivo"] == "sin_ts"
    assert all(rec["version"] == 1 for rec in r.values())


def test_d_m_es_la_proyeccion_del_ping_y_va_con_un_decimal(bundle):
    lote, hist = _lote({"c": ("39", _pings_al_este(600, 4))})
    rec = procesar_lote(lote, hist, bundle).recorridos["c"]
    d, _ = bundle.lines["39"]["ida"].project(*pt(1050, 2))
    assert rec["candidatos"][0]["d_m"] == round(d, 1)


def test_sin_diag_el_recorrido_no_lo_trae(bundle):
    lote, hist = _lote({"c": ("39", _pings_al_este(600, 4))})
    assert "diag" not in procesar_lote(lote, hist, bundle).recorridos["c"]


# ── equivalencias ────────────────────────────────────────────────────────────


def _flota_al_azar(seed=0, n=40):
    rng = np.random.default_rng(seed)
    out = {}
    for k in range(n):
        line = ["39", "42", "50"][k % 3]
        x0, paso = rng.uniform(0, 2500), rng.choice([-150.0, -40.0, 0.0, 60.0, 150.0])
        north = rng.choice([2.0, 30.0, 60.0, 110.0]) if line != "42" else 0.0
        h = []
        for i in range(int(rng.integers(1, 12))):
            e, nn = x0 + paso * i + rng.normal(0, 8), north + rng.normal(0, 8)
            la, lo = pt(e, nn) if line != "42" else pt(500 + rng.normal(0, 8), 200 + 120 * i)
            h.append([T - 60 * 12 + 60 * i, la, lo, 20.0])
        out[f"v{k}"] = (line, h)
    return out


def _por_coche(bundle, lote, hist):
    out = {}
    for c in lote["coches"]:
        if c["line"] in bundle.lines:
            v = {"lat": c["lat"], "lon": c["lon"], "ts": c["ts"], "speed_mps": c["speedKmh"] / 3.6}
            pings = [
                {"ts": float(a), "lat": float(b), "lon": float(cc)} for a, b, cc, _ in hist[c["id"]]
            ]
            out[c["id"]] = REC.recorrido_coche(bundle, c["line"], v, pings)
    return out


def test_proyeccion_vectorizada_igual_a_la_de_a_un_punto(bundle):
    rng = np.random.default_rng(1)
    pts = [pt(rng.uniform(-200, 3200), rng.uniform(-150, 300)) for _ in range(300)]
    for sh in bundle.lines["50"].values():
        d, p = proyectar(sh, [a for a, _ in pts], [b for _, b in pts])
        assert [sh.project(a, b) for a, b in pts] == list(zip(d.tolist(), p.tolist(), strict=True))


def test_el_lote_da_lo_mismo_que_coche_por_coche_con_y_sin_cache(bundle):
    lote, hist = _lote(_flota_al_azar())
    lote["snapshotTs"] = max(c["ts"] for c in lote["coches"])
    ref = _por_coche(bundle, lote, hist)
    cache = CacheProyecciones()
    assert procesar_lote(lote, hist, bundle, cache=cache).internos == ref
    # segundo lote: un ping nuevo por coche; solo esos se proyectan
    antes = cache.proyectados
    for c in lote["coches"]:
        h = hist[c["id"]]
        ts, la, lo, v = h[-1]
        nuevo = [ts + 60, la + 0.0005, lo + 0.001, v]
        hist[c["id"]] = h[1:] + [nuevo]
        c.update(ts=nuevo[0], lat=nuevo[1], lon=nuevo[2])
    lote["snapshotTs"] += 60
    ref2 = _por_coche(bundle, lote, hist)
    assert procesar_lote(lote, hist, bundle, cache=cache).internos == ref2
    assert cache.proyectados - antes == len(lote["coches"])
    # recién arrancado (caché vacía) da lo mismo
    assert (
        procesar_lote(lote, hist, bundle).recorridos
        == procesar_lote(lote, hist, bundle, cache=cache).recorridos
    )


def test_desde_recorrido_de_recorrido_coche_es_predict_from_raw(bundle):
    lote, hist = _lote(_flota_al_azar(seed=3))
    for c in lote["coches"]:
        v = {"lat": c["lat"], "lon": c["lon"], "ts": c["ts"], "speed_mps": 3.0}
        pings = [{"ts": a, "lat": b, "lon": cc} for a, b, cc, _ in hist[c["id"]][:-1]]
        for user in (pt(1500, 2), pt(2500, 5), pt(2000, 600)):
            rc = REC.recorrido_coche(bundle, c["line"], v, pings)
            a = REC.desde_recorrido(bundle, rc, user, T + 30, snapshot_ts=T, ts_offset_s=60.0)
            assert a == R.predict_from_raw(
                bundle, c["line"], v, user, T + 30, history=pings, snapshot_ts=T, ts_offset_s=60.0
            )


def test_dos_procesos_dan_lo_mismo_que_uno(bundle):
    lote, hist = _lote(_flota_al_azar(seed=5, n=30))
    uno = procesar_lote(lote, hist, bundle)
    with ProcesadorLotes(bundle.root, procesos=2) as pl:
        dos = procesar_lote(lote, hist, bundle, procesador=pl)
        dos_b = procesar_lote(lote, hist, bundle, procesador=pl)
    assert dos.internos == uno.internos and dos.recorridos == uno.recorridos == dos_b.recorridos


def _flota_grande(n, pings):
    rng = np.random.default_rng(1)
    out = {}
    for k in range(n):
        x0 = rng.uniform(0, 2500)
        out[f"g{k}"] = (
            ["39", "42", "50"][k % 3],
            [[T - 60 * (pings - 1 - i), *pt(x0 + 90 * i, 2.0), 20.0] for i in range(pings)],
        )
    return out


def test_lote_de_flota_completa_con_dos_procesos_termina_y_da_lo_mismo_que_uno(bundle):
    # ~7.000 coches con 17 pings: el tamaño de la flota real (mensajes de varios MB en las dos
    # direcciones). Con timeout, para que un cuelgue sea un fallo y no una espera eterna.
    lote, hist = _lote(_flota_grande(7000, 17))
    uno = procesar_lote(lote, hist, bundle)
    with ProcesadorLotes(bundle.root, procesos=2, timeout_s=120) as pl:
        for _ in range(3):
            dos = procesar_lote(lote, hist, bundle, procesador=pl)
            assert dos.recorridos == uno.recorridos


def test_un_trabajador_muerto_da_error_claro_y_el_procesador_se_recupera(bundle):
    lote, hist = _lote(_flota_al_azar(seed=7, n=30))
    uno = procesar_lote(lote, hist, bundle)
    with ProcesadorLotes(bundle.root, procesos=2, timeout_s=60) as pl:
        assert procesar_lote(lote, hist, bundle, procesador=pl).recorridos == uno.recorridos
        pl._procs[1].kill()
        t = time.monotonic()
        with pytest.raises(ErrorProcesador, match="murió|comunicación"):
            procesar_lote(lote, hist, bundle, procesador=pl)
        assert time.monotonic() - t < 30  # no esperó al timeout
        assert procesar_lote(lote, hist, bundle, procesador=pl).recorridos == uno.recorridos


def test_si_los_trabajadores_no_responden_a_tiempo_falla_con_error_claro(bundle):
    lote, hist = _lote(_flota_grande(3000, 17))
    with ProcesadorLotes(bundle.root, procesos=2, timeout_s=0.05) as pl:
        t = time.monotonic()
        with pytest.raises(ErrorProcesador, match="no respondieron"):
            procesar_lote(lote, hist, bundle, procesador=pl)
        assert time.monotonic() - t < 30


# ── enchufe del identificador de ramal ───────────────────────────────────────


def test_un_prior_de_tabla_cambia_solo_la_p(bundle, tmp_path):
    lote, hist = _lote(
        {"tronco": ("50", _pings_al_este(600, 4)), "este": ("39", _pings_al_este(600, 4))}
    )
    tabla = tmp_path / "prior.json"
    tabla.write_text('{"nombre": "fijo", "lineas": {"50": {"a": 3, "b": 1}}}', encoding="utf-8")
    v0 = procesar_lote(lote, hist, bundle).recorridos
    pr = procesar_lote(
        lote, hist, bundle, identificador=cargar_identificador(f"tabla:{tabla}")
    ).recorridos
    assert _candidatos(pr["tronco"]) == [("a", 0.75, "adelante"), ("b", 0.25, "adelante")]
    assert [c["d_m"] for c in pr["tronco"]["candidatos"]] == [
        c["d_m"] for c in v0["tronco"]["candidatos"]
    ]
    assert pr["este"] == v0["este"]  # línea fuera de la tabla: regla v0


def test_peso_cero_saca_el_candidato_y_todo_cero_vuelve_a_v0(bundle):
    lote, hist = _lote({"tronco": ("50", _pings_al_este(600, 4))})
    solo_b = PriorTabla({"lineas": {"50": {"b": 2.0}}})
    assert _candidatos(procesar_lote(lote, hist, bundle, solo_b).recorridos["tronco"]) == [
        ("b", 1.0, "adelante")
    ]
    nada = PriorTabla({"lineas": {"50": {}}})
    assert _candidatos(procesar_lote(lote, hist, bundle, nada).recorridos["tronco"]) == [
        ("a", 0.5, "adelante"),
        ("b", 0.5, "adelante"),
    ]


class _Roto:
    nombre, historial_s = "roto", 900.0

    def __init__(self, pesos):
        self.pesos = pesos

    def asignar(self, ctx):
        return {vid: self.pesos for vid in ctx.recorridos}


def test_un_identificador_que_pesa_recorridos_que_no_son_candidatos_es_un_error(bundle):
    lote, hist = _lote({"tronco": ("50", _pings_al_este(600, 4))})
    with pytest.raises(ValueError, match="no son candidatos"):
        procesar_lote(lote, hist, bundle, _Roto({"norte": 1.0}))
    with pytest.raises(ValueError, match="negativos"):
        procesar_lote(lote, hist, bundle, _Roto({"a": -1.0}))


def test_el_identificador_ve_la_flota_la_hora_y_los_candidatos(bundle):
    visto = {}

    class Espia(ReglaV0):
        def asignar(self, ctx):
            visto.update(
                coches=set(ctx.coches),
                rec=set(ctx.recorridos),
                hora=ctx.hora_local(),
                dow=ctx.dia_semana(),
            )
            return super().asignar(ctx)

    lote, hist = _lote(
        {"tronco": ("50", _pings_al_este(600, 4)), "lejos": ("39", [[T, *pt(1000, 500), 0.0]])}
    )
    procesar_lote(lote, hist, bundle, Espia())
    assert visto["coches"] == {"tronco", "lejos"} and visto["rec"] == {"tronco"}
    assert visto["hora"].hour == (T % 86400 // 3600 - 3) % 24 and 0 <= visto["dow"] <= 6


def test_recorridos_de_coches_sin_coches_es_vacio(bundle):
    assert recorridos_de_coches(bundle, []) == {}
