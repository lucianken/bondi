"""Tests de `red.geometria.celdas_de_recorrido`: puntos medios de las celdas de un recorrido.

Comportamiento observable (entradas y salidas), sin replicar la implementación.
"""

import math

import numpy as np
import pytest

from red.geometria import ShapeGeo, ShapeIndex, celdas_de_recorrido, haversine_m

M = 111_320.0
LAT0 = -34.60
LON0 = -58.40


def pt(east_m: float, north_m: float) -> tuple[float, float]:
    """Punto a `east_m` metros al este y `north_m` al norte de (LAT0, LON0)."""
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))


def recto(length_m: float, paso_m: float = 50.0) -> list[tuple[float, float]]:
    """Recorrido recto este-oeste de `length_m` metros, con un punto cada `paso_m`."""
    n = int(round(length_m / paso_m))
    return [pt(x * paso_m, 0.0) for x in range(n + 1)]


def _medir_distancias(pts, lat, lon) -> list[float]:
    """Distancia haversine de cada punto al inicio del recorrido."""
    return [haversine_m(pts[0][0], pts[0][1], la, lo) for la, lo in zip(lat, lon, strict=True)]


def test_recorrido_de_600_m_tiene_tres_celdas_con_sus_puntos_medios():
    """Un recorrido recto de 600 m tiene 3 celdas; los puntos medios quedan a 125, 375 y 600 m.

    La tercera es la celda parcial y su punto queda clavado en el final del recorrido (600 m).
    """
    pts = recto(600.0)
    celdas = celdas_de_recorrido(pts, base_m=250.0)

    # formato plano [lat0, lon0, lat1, lon1, ...]: una celda cada dos valores
    assert len(celdas) == 6
    lat = celdas[0::2]
    lon = celdas[1::2]

    distancias = _medir_distancias(pts, lat, lon)
    esperado = [125.0, 375.0, 600.0]
    for d, e in zip(distancias, esperado, strict=True):
        assert d == pytest.approx(e, abs=1.0)

    # la celda parcial queda en el final del recorrido
    assert (lat[-1], lon[-1]) == pytest.approx(pts[-1], abs=1e-5)


def test_recorrido_mas_corto_que_una_celda_produce_una_sola_celda():
    """Un recorrido de 100 m (menos de una celda de 250 m): 1 celda, con su punto en el final."""
    pts = recto(100.0)
    celdas = celdas_de_recorrido(pts, base_m=250.0)

    assert len(celdas) == 2
    lat, lon = celdas[0], celdas[1]
    # min(125, 100) = 100: el punto de la única celda queda en el final del recorrido
    dist = haversine_m(pts[0][0], pts[0][1], lat, lon)
    assert dist == pytest.approx(100.0, abs=1.0)


def test_el_resultado_es_par_y_sus_valores_son_float_redondeados_a_seis_decimales():
    """El resultado tiene largo par y cada valor es un float con <= 6 decimales."""
    pts = recto(
        1490.0, paso_m=10.0
    )  # lejos del borde: un largo múltiplo exacto depende del redondeo
    celdas = celdas_de_recorrido(pts, base_m=250.0)

    # largo par
    assert len(celdas) % 2 == 0

    # cantidad de celdas correcta: ceil(1490 / 250) = 6
    assert len(celdas) == 12

    # todos los valores son float redondeados a <= 6 decimales
    for v in celdas:
        assert isinstance(v, float)
        # al multiplicar por 10^6 debe quedar un entero (o muy cercano)
        escalado = v * 1_000_000
        assert abs(escalado - round(escalado)) < 0.5


def test_base_m_personalizado_cambia_la_cantidad_de_celdas():
    """Con `base_m` distinto, la cantidad de celdas se calcula con esa base."""
    pts = recto(990.0, paso_m=10.0)  # lejos del borde, como arriba

    # con base 500 m: ceil(990/500) = 2 celdas
    celdas_500 = celdas_de_recorrido(pts, base_m=500.0)
    assert len(celdas_500) == 4

    # con base 100 m: ceil(990/100) = 10 celdas
    celdas_100 = celdas_de_recorrido(pts, base_m=100.0)
    assert len(celdas_100) == 20


def test_el_valor_por_defecto_de_base_m_es_250():
    """Si no se pasa `base_m`, se usa 250 m (el valor por defecto)."""
    pts = recto(600.0)
    celdas_default = celdas_de_recorrido(pts)
    celdas_explicitas = celdas_de_recorrido(pts, base_m=250.0)
    assert celdas_default == celdas_explicitas


def test_recorrido_con_pocos_puntos_tambien_funciona():
    """Un recorrido con solo 2 puntos (segmento directo) también genera celdas."""
    pts = [pt(0.0, 0.0), pt(500.0, 0.0)]
    celdas = celdas_de_recorrido(pts, base_m=250.0)

    # ceil(500/250) = 2 celdas
    assert len(celdas) == 4
    lat = celdas[0::2]
    lon = celdas[1::2]
    distancias = _medir_distancias(pts, lat, lon)
    esperado = [125.0, 375.0]
    for d, e in zip(distancias, esperado, strict=True):
        assert d == pytest.approx(e, abs=1.0)


def test_los_puntos_medios_sobre_una_curva_quedan_cerca_del_recorrido():
    """En un recorrido curvo, los puntos medios deben estar próximos a la línea del recorrido."""
    # curva senoidal simple
    th = np.linspace(0, 3, 100)
    pts = [
        (
            LAT0 + 0.01 * np.sin(t),
            LON0 + 0.01 * t + 0.005 * np.cos(2 * t),
        )
        for t in th
    ]

    celdas = celdas_de_recorrido(pts, base_m=250.0)
    assert len(celdas) > 0
    assert len(celdas) % 2 == 0

    lat = celdas[0::2]
    lon = celdas[1::2]

    # cada punto medio está sobre el recorrido (a menos de 1 m de la línea, no de sus vértices)
    # y a (k + 0.5) * 250 m del inicio medidos a lo largo, salvo el último (en el final)
    si = ShapeIndex(pts)
    largo = ShapeGeo(pts).length_m
    for k, (lat_m, lon_m) in enumerate(zip(lat, lon, strict=True)):
        a_lo_largo, perp = si.project(lat_m, lon_m)
        assert perp < 1.0
        assert a_lo_largo == pytest.approx(min((k + 0.5) * 250.0, largo), abs=1.0)
