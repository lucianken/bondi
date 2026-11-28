"""Asignación geo3 (red.geo_assign): compatibilidad, sentido por historial y por geometría."""

import json

import numpy as np
import pytest

from red import geo_assign as G
from red.geometria import ShapeIndex
from red.path_reference import load_bundle

from sintetico import M, ew, ns, pt


def _line():
    return {
        "ida": ShapeIndex(ew(0)),
        "vuelta": ShapeIndex(ew(0, reverse=True)),
        "paralela": ShapeIndex(ew(110)),
    }


def _ids(res):
    return {r[0] for r in res}


def test_calle_paralela_a_100_m_no_es_compatible():
    la, lo = pt(1000, 3)
    assert _ids(G.compatible_shapes(la, lo, _line())) == {"ida", "vuelta"}
    la, lo = pt(1000, 107)  # el coche va por la calle paralela
    assert _ids(G.compatible_shapes(la, lo, _line())) == {"paralela"}


def test_el_margen_descarta_la_paralela_aunque_la_tolerancia_la_admita():
    la, lo = pt(1000, 30)
    assert _ids(G.compatible_shapes(la, lo, _line(), tol_m=150.0)) == {"ida", "vuelta"}
    # sin margen efectivo la paralela, a 80 m, vuelve a ser compatible: el margen es lo que la saca
    assert "paralela" in _ids(G.compatible_shapes(la, lo, _line(), tol_m=150.0, margin_m=500.0))


def test_ruido_gps_de_10_m_sigue_siendo_compatible():
    for north in (-10, 10):
        la, lo = pt(1500, north)
        res = G.compatible_shapes(la, lo, _line())
        assert {"ida", "vuelta"} <= _ids(res)
        assert all(p <= 10.5 for _, p, _ in res)


def test_compatibles_vienen_ordenados_por_error_perpendicular_creciente():
    la, lo = pt(1000, 60)  # a 60 m de la calle de abajo y a 50 m de la paralela
    res = G.compatible_shapes(la, lo, _line(), tol_m=150.0, margin_m=500.0)
    perps = [p for _, p, _ in res]
    assert perps == sorted(perps) and res[0][0] == "paralela"


def test_sin_shapes_no_hay_compatibles():
    la, lo = pt(1000, 0)
    assert G.compatible_shapes(la, lo, {}) == []
    assert G.compat_masks({}) == {}


def test_ida_y_vuelta_por_la_misma_calle_son_compatibles_y_el_sentido_sale_del_historial():
    shapes = _line()
    pings = [(1000 + 60 * i, *pt(500 + 150 * i, 2)) for i in range(5)]
    la, lo = pings[-1][1:]
    assert _ids(G.compatible_shapes(la, lo, shapes)) >= {"ida", "vuelta"}
    assert G.direction_from_history(pings, shapes["ida"]) == (True, None)
    ok, why = G.direction_from_history(pings, shapes["vuelta"])
    assert not ok and why == "sentido_incoherente"


def test_sin_historial_o_coche_quieto_no_hay_sentido():
    shapes = _line()
    p = (1000, *pt(800, 0))
    assert G.direction_from_history([p], shapes["ida"]) == (False, "sin_sentido")
    assert G.direction_from_history([], shapes["ida"]) == (False, "sin_sentido")
    quieto = [(1000 + 60 * i, *pt(800 + i, 0)) for i in range(5)]
    assert G.direction_from_history(quieto, shapes["ida"]) == (False, "sin_sentido")


def test_coche_recien_salido_de_cabecera_con_pings_viejos_fuera_del_shape_va_hacia_adelante():
    shapes = _line()
    fuera = [(1000 + 60 * i, *pt(100, 300)) for i in range(4)]  # esperando a 300 m del shape
    sobre = [(1240 + 60 * i, *pt(150 + 150 * i, 2)) for i in range(3)]  # ya sobre el shape
    assert G.direction_from_history(fuera + sobre, shapes["ida"]) == (True, None)
    ok, why = G.direction_from_history(fuera + sobre, shapes["vuelta"])
    assert not ok and why == "sentido_incoherente"


def test_coche_que_retrocede_es_incoherente():
    shapes = _line()
    atras = [(1000 + 60 * i, *pt(1500 - 150 * i, 2)) for i in range(5)]
    assert G.direction_from_history(atras, shapes["ida"]) == (False, "sentido_incoherente")
    assert G.direction_from_history(atras, shapes["vuelta"]) == (True, None)


def test_un_solo_ping_sobre_el_shape_no_alcanza_aunque_haya_pings_lejos():
    shapes = _line()
    lejos = [(1000 + 60 * i, *pt(500 + 150 * i, 300)) for i in range(4)]
    pings = lejos + [(1240, *pt(1100, 2))]
    assert G.direction_from_history(pings, shapes["ida"]) == (False, "sin_sentido")


def test_ping_actual_fuera_del_shape_no_tiene_sentido_sobre_ese_shape():
    shapes = _line()
    sobre = [(1000 + 60 * i, *pt(500 + 150 * i, 2)) for i in range(4)]
    pings = sobre + [(1240, *pt(1100, 300))]
    assert G.direction_from_history(pings, shapes["ida"]) == (False, "sin_sentido")


def test_mas_pings_consecutivos_validos_no_vuelven_incoherente_a_un_coche_que_avanza():
    shapes = _line()
    todos = [(1000 + 60 * i, *pt(300 + 120 * i, 2 + (i % 3))) for i in range(12)]
    for n in range(2, 13):
        assert G.direction_from_history(todos[-n:], shapes["ida"]) == (True, None), n


def test_retroceso_real_tras_avanzar_se_detecta_con_mas_historial():
    shapes = _line()
    ida = [(1000 + 60 * i, *pt(300 + 150 * i, 2)) for i in range(4)]
    vuelta = [(1240 + 60 * i, *pt(750 - 150 * i, 2)) for i in range(1, 5)]
    assert G.direction_from_history(ida + vuelta, shapes["ida"]) == (False, "sentido_incoherente")


def test_el_historial_viejo_no_cuenta():
    shapes = _line()
    viejo = [(0, *pt(100, 0)), (60, *pt(250, 0)), (120, *pt(400, 0))]
    actual = (5000, *pt(405, 0))  # 80 min después: los pings viejos quedan fuera de la ventana
    assert G.direction_from_history(viejo + [actual], shapes["ida"]) == (False, "sin_sentido")


def test_aceptar_pings_como_dict_o_tupla_da_lo_mismo():
    shapes = _line()
    t = [(60 * i, *pt(500 + 150 * i, 0)) for i in range(5)]
    d = [{"ts": a, "lat": b, "lon": c} for a, b, c in t]
    assert G.direction_from_history(t, shapes["ida"]) == G.direction_from_history(d, shapes["ida"])


def test_mascaras_vectorizadas_coinciden_con_la_version_por_ping():
    shapes = _line()
    rng = np.random.default_rng(0)
    east = rng.uniform(100, 2800, 200)
    north = rng.uniform(-30, 140, 200)
    pts = [pt(e, n) for e, n in zip(east, north, strict=True)]
    lats = np.array([p[0] for p in pts])
    lons = np.array([p[1] for p in pts])
    perps = {sid: ix.project_many(lats, lons)[1] for sid, ix in shapes.items()}
    masks = G.compat_masks(perps)
    for i, (la, lo) in enumerate(pts):
        scalar = _ids(G.compatible_shapes(la, lo, shapes))
        assert scalar == {s for s, m in masks.items() if m[i]}


def test_avance_hacia_adelante_y_hacia_atras():
    assert G.forward_fraction([0, 100, 200, 300], [1, 1, 1, 1]) == 1.0
    assert G.forward_fraction([300, 200, 100, 0], [1, 1, 1, 1]) == 0.0
    # pings lejos del shape o un solo ping cercano: sin información
    assert G.forward_fraction([300, 200, 100], [1, 100, 100]) == 1.0
    # pasos chicos (ruido) y saltos enormes (bucles) no cuentan
    assert G.forward_fraction([0, 10, 0, 10, 9000], [1] * 5) == 1.0
    assert G.forward_fraction([0, 100, 50], [1, 1, 1]) == pytest.approx(100 / 150)


def test_diferencia_de_rumbos_es_el_angulo_menor():
    assert G.angle_diff_deg(10, 350) == 20
    assert G.angle_diff_deg(0, 180) == 180
    assert G.angle_diff_deg(90, 90) == 0


# ── sentido por geometría (sin historial) ───────────────────────────────────


def test_calle_de_un_solo_sentido_da_el_sentido_por_geometria_sin_historial():
    # par de calles de mano única: la ida por una calle, la vuelta por la paralela a 110 m
    shapes = {"ida": ShapeIndex(ew(0)), "vuelta": ShapeIndex(ew(110, reverse=True))}
    la, lo = pt(1500, 4)
    assert _ids(G.compatible_shapes(la, lo, shapes)) == {"ida"}
    assert G.direction_from_geometry(la, lo, shapes) is True
    la, lo = pt(1500, 106)
    assert G.direction_from_geometry(la, lo, shapes) is True


def test_ida_y_vuelta_por_la_misma_calle_requiere_historial():
    shapes = _line()
    la, lo = pt(1500, 2)
    assert G.direction_from_geometry(la, lo, shapes) is False
    assert G.direction_from_history([(1000, la, lo)], shapes["ida"]) == (False, "sin_sentido")


def test_tronco_compartido_en_un_solo_sentido_da_el_sentido_aunque_despues_se_bifurquen():
    tronco = ew(0, length_m=2000)
    a = ShapeIndex(tronco + [pt(2000 + x, 0) for x in (100.0, 200.0, 300.0)])
    b = ShapeIndex(tronco + ns(2000, 100, 1000))
    shapes = {"a": a, "b": b}
    la, lo = pt(1000, 3)
    assert _ids(G.compatible_shapes(la, lo, shapes)) == {"a", "b"}
    assert G.direction_from_geometry(la, lo, shapes) is True


def test_recorrido_que_pasa_dos_veces_por_la_misma_calle_en_sentidos_opuestos_requiere_historial():
    loop = ShapeIndex(ew(0, length_m=2000) + ew(5, reverse=True, length_m=2000))
    la, lo = pt(1000, 2)
    assert G.direction_from_geometry(la, lo, {"x": loop}) is False


def test_recorridos_cruzados_no_dan_sentido_por_geometria():
    shapes = {"este": ShapeIndex(ew(0)), "norte": ShapeIndex(ns(1500, -1500, 1500))}
    la, lo = pt(1500, 0)
    assert _ids(G.compatible_shapes(la, lo, shapes)) == {"este", "norte"}
    assert G.direction_from_geometry(la, lo, shapes) is False


def test_coche_lejos_de_todo_recorrido_no_tiene_sentido_por_geometria():
    la, lo = pt(1500, 400)
    assert G.direction_from_geometry(la, lo, _line()) is False
    assert G.direction_from_geometry(la, lo, {}) is False


def test_rumbo_local_de_una_calle_hacia_el_este_y_hacia_el_norte():
    la, lo = pt(1000, 0)
    h, doble = G.shape_heading(ShapeIndex(ew(0)), la, lo, 45.0)
    assert h == pytest.approx(90.0, abs=0.5) and doble is False
    h, _ = G.shape_heading(ShapeIndex(ns(1000, -1000, 1000)), la, lo, 45.0)
    assert min(h, 360.0 - h) == pytest.approx(0.0, abs=0.5)


# ── contrato de inferencia ──────────────────────────────────────────────────


def test_los_parametros_del_manifest_son_los_de_la_regla():
    p = G.manifest_params()
    assert p["tol_m"] == G.TOL_M and p["margin_m"] == G.MARGIN_M
    assert p["direction_rule"] == "trailing_run"


def test_un_export_con_otros_parametros_de_asignacion_se_rechaza(tmp_path):
    man = {
        "contract_version": "2.0",
        "constants": {"m_per_deg_lat": M},
        "lines": {},
        "assignment": {**G.manifest_params(), "tol_m": G.TOL_M + 100.0},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    with pytest.raises(ValueError, match="asignación"):
        load_bundle(tmp_path)
