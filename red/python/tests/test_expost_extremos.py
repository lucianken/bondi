"""Recorrido ex post del viaje (red.geo_assign.best_trip_shape): entre recorridos que ajustan igual decide la extensión."""

import numpy as np

from red import geo_assign as G
from red.geometria import ShapeIndex

from sintetico import LAT0, ew, pt

KM = 1000.0


def _tramo(x0, x1, north=0.0, reverse=False):
    """Calle este-oeste entre x0 y x1 metros, un punto cada 100 m."""
    pts = [pt(x, north) for x in np.arange(x0, x1 + 1, 100.0)]
    return pts[::-1] if reverse else pts


def _viaje(x0, x1, north=3.0, step=100.0, reverse=False):
    xs = np.arange(x0, x1 + 1, step)
    if reverse:
        xs = xs[::-1]
    pts = [pt(x, north) for x in xs]
    return [p[0] for p in pts], [p[1] for p in pts]


def _linea():
    return {
        "madre": ShapeIndex(_tramo(0, 20 * KM)),
        "fraccionado": ShapeIndex(_tramo(5 * KM, 15 * KM)),  # tramo de la madre
    }


def _elige(x0, x1, shapes=None, **kw):
    la, lo = _viaje(x0, x1, **kw)
    return G.best_trip_shape(la, lo, shapes or _linea())[0]


def test_viaje_que_hace_solo_el_tramo_es_el_fraccionado():
    assert _elige(5 * KM, 15 * KM) == "fraccionado"


def test_viaje_que_recorre_toda_la_madre_es_la_madre():
    assert _elige(0, 20 * KM) == "madre"


def test_viaje_que_sobra_por_un_extremo_del_fraccionado_es_la_madre():
    assert _elige(0, 15 * KM) == "madre"
    assert _elige(5 * KM, 20 * KM) == "madre"


def test_viaje_cortado_poco_antes_de_la_cabecera_es_el_fraccionado():
    # termina a 1,5 km del fin del fraccionado (hueco de datos antes de llegar): sigue siendo el tramo, no la madre
    assert _elige(5 * KM, 13.5 * KM) == "fraccionado"


def test_sin_extension_el_fraccionado_no_se_distingue():
    la, lo = _viaje(5 * KM, 15 * KM)
    sid, info = G.best_trip_shape(la, lo, _linea(), use_extent=False)
    assert info["n_equiv"] == 1
    assert sid in {"madre", "fraccionado"}


def test_dos_recorridos_que_difieren_dos_cuadras_en_el_final():
    corto = ShapeIndex(_tramo(0, 9.8 * KM))
    largo = ShapeIndex(_tramo(0, 10 * KM))
    sh = {"largo": largo, "corto": corto}
    assert _elige(0, 9.8 * KM, sh) == "corto"
    assert _elige(0, 10 * KM, sh) == "largo"


def test_sentido_inverso_elige_el_recorrido_de_vuelta_y_la_extension_sigue_valiendo():
    sh = {"ida": ShapeIndex(ew(0, length_m=20 * KM)), "vuelta": ShapeIndex(ew(0, reverse=True, length_m=20 * KM)),
          "vuelta_corta": ShapeIndex(_tramo(5 * KM, 15 * KM, reverse=True))}
    assert _elige(0, 20 * KM, sh, reverse=True) == "vuelta"
    assert _elige(5 * KM, 15 * KM, sh, reverse=True) == "vuelta_corta"
    assert _elige(5 * KM, 15 * KM, sh) != "vuelta_corta"


def test_la_extension_no_pisa_al_ajuste_cuando_los_recorridos_no_ajustan_igual():
    # el viaje va por la calle paralela a 110 m: la extensión no puede preferir a la madre por ser más larga
    sh = {"madre": ShapeIndex(_tramo(0, 20 * KM)), "paralela_corta": ShapeIndex(_tramo(5 * KM, 15 * KM, north=110))}
    assert _elige(5 * KM, 15 * KM, sh, north=112) == "paralela_corta"


def test_viaje_y_recorrido_vacios():
    assert G.best_trip_shape([], [], _linea()) == (None, {})
    assert G.best_trip_shape([LAT0], [0.0], {}) == (None, {})


def test_un_solo_recorrido_es_el_elegido():
    assert _elige(100, 900, {"unico": ShapeIndex(ew(0))}) == "unico"


def test_viaje_cortado_a_mitad_de_camino_no_se_decide_por_extension():
    # el viaje arranca y termina a más de TERMINAL_M de todo origen y fin de recorrido (hueco de datos): los extremos no informan
    la, lo = _viaje(8 * KM, 11 * KM)
    sid, info = G.best_trip_shape(la, lo, _linea())
    assert info["n_equiv"] == 2
    assert sid == G.best_trip_shape(la, lo, _linea(), use_extent=False)[0]


def test_un_extremo_que_informa_alcanza_aunque_el_otro_no():
    # termina en el fin del fraccionado aunque arrancó a mitad de camino: el fraccionado explica el fin
    assert _elige(8 * KM, 15 * KM) == "fraccionado"


def test_un_extremo_no_anula_al_recorrido_que_explica_el_otro():
    # el viaje termina exactamente en el fin del corto pero arranca cerca del origen del largo: cada uno falla en un extremo, empatan
    # y decide el ajuste; el corto no se descarta por el orden en que se miran los extremos
    corto = ShapeIndex(_tramo(3 * KM, 8 * KM))       # termina donde termina el viaje, que arrancó 1,5 km antes de su origen
    largo = ShapeIndex(_tramo(1.5 * KM, 30 * KM))    # empieza donde empieza el viaje, pero sigue 22 km de largo
    sh = {"corto": corto, "largo": largo}
    la, lo = _viaje(1.5 * KM, 8 * KM)
    sid, info = G.best_trip_shape(la, lo, sh)
    assert info["n_equiv"] == 2
    assert sid == G.best_trip_shape(la, lo, sh, use_extent=False)[0]
