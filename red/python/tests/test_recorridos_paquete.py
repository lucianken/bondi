"""Comportamiento de `recorridos_de_linea`: unión del export con el dibujo y verificación."""

import pytest

from red.paquete.recorridos_paquete import recorridos_de_linea

LINEA = "42"

PUNTOS_A = [[-34.6, -58.4], [-34.601, -58.401], [-34.602, -58.402], [-34.603, -58.403]]
PUNTOS_B = [
    [-34.61, -58.41],
    [-34.611, -58.411],
    [-34.612, -58.412],
    [-34.613, -58.413],
    [-34.614, -58.414],
]


def _aplanar(puntos):
    return [valor for par in puntos for valor in par]


def _parada(id_, lng):
    return {"id": id_, "name": f"Parada {id_}", "lat": -34.6, "lng": lng}


def _export():
    return {
        "line": LINEA,
        "shapes": [
            {
                "id": "A",
                "name": "Línea 42 - Ramal 1",
                "short_name": "R1",
                "length_m": 1500.0,
                "n_cells": 6,
                "points": _aplanar(PUNTOS_A),
                "cells": [-34.6, -58.4, -34.602, -58.402],
                "stops_m": [0.0, 800.5],
            },
            {
                "id": "B",
                "name": "Línea 42 - Ramal 2",
                "short_name": "R2",
                "length_m": 2100.0,
                "n_cells": 8,
                "points": _aplanar(PUNTOS_B),
                "cells": [-34.61, -58.41],
            },
        ],
    }


def _dibujo():
    return {
        "color": "#123456",
        "ramales": [
            {
                "name": "Línea 42 - Ramal 1",
                "shortName": "R1",
                "officialRef": "42-1",
                "shapeId": "A",
                "points": [list(par) for par in PUNTOS_A],
                "stops": [_parada("p1", -58.4), _parada("p2", -58.402)],
            },
            {
                "name": "Línea 42 - Ramal 2",
                "shortName": "R2",
                "shapeId": "B",
                "points": [list(par) for par in PUNTOS_B],
                "stops": [_parada("p3", -58.41)],
            },
        ],
    }


def test_parada_sin_nombre_en_osm_queda_con_nombre_vacio():
    dibujo = _dibujo()
    del dibujo["ramales"][0]["stops"][0]["name"]

    paradas = recorridos_de_linea(LINEA, _export(), dibujo)["shapes"][0]["stops"]

    assert paradas[0] == {"id": "p1", "name": "", "lat": -34.6, "lon": -58.4}


def test_une_export_y_dibujo_por_shape_id():
    resultado = recorridos_de_linea(LINEA, _export(), _dibujo())

    assert resultado["line"] == LINEA
    assert [s["id"] for s in resultado["shapes"]] == ["A", "B"]
    primero = resultado["shapes"][0]
    assert primero["name"] == "Línea 42 - Ramal 1"
    assert primero["short_name"] == "R1"
    assert primero["length_m"] == 1500.0
    assert primero["n_cells"] == 6
    assert primero["points"] == _aplanar(PUNTOS_A)
    assert primero["cells"] == [-34.6, -58.4, -34.602, -58.402]


def test_paradas_salen_con_lon_en_el_orden_del_ramal():
    resultado = recorridos_de_linea(LINEA, _export(), _dibujo())

    assert resultado["shapes"][0]["stops"] == [
        {"id": "p1", "name": "Parada p1", "lat": -34.6, "lon": -58.4},
        {"id": "p2", "name": "Parada p2", "lat": -34.6, "lon": -58.402},
    ]


def test_official_ref_solo_aparece_si_el_ramal_lo_tiene():
    resultado = recorridos_de_linea(LINEA, _export(), _dibujo())

    assert resultado["shapes"][0]["official_ref"] == "42-1"
    assert "official_ref" not in resultado["shapes"][1]


def test_stops_m_se_conserva_solo_si_el_export_lo_trae():
    resultado = recorridos_de_linea(LINEA, _export(), _dibujo())

    assert resultado["shapes"][0]["stops_m"] == [0.0, 800.5]
    assert "stops_m" not in resultado["shapes"][1]


def test_punto_movido_es_error_con_linea_y_shape():
    dibujo = _dibujo()
    dibujo["ramales"][1]["points"][2] = [-34.9, -58.412]

    with pytest.raises(ValueError, match="línea 42") as info:
        recorridos_de_linea(LINEA, _export(), dibujo)
    assert "shape B" in str(info.value)


def test_shape_extra_en_el_dibujo_es_error():
    dibujo = _dibujo()
    dibujo["ramales"].append(
        {"name": "Ramal 3", "shortName": "R3", "shapeId": "C", "points": PUNTOS_A, "stops": []}
    )

    with pytest.raises(ValueError, match="línea 42") as info:
        recorridos_de_linea(LINEA, _export(), dibujo)
    assert "shape C" in str(info.value)


def test_shape_extra_en_el_export_es_error():
    export = _export()
    export["shapes"].append(
        {
            "id": "C",
            "name": "Ramal 3",
            "short_name": "R3",
            "length_m": 900.0,
            "n_cells": 3,
            "points": _aplanar(PUNTOS_A),
            "cells": [],
        }
    )

    with pytest.raises(ValueError, match="línea 42") as info:
        recorridos_de_linea(LINEA, export, _dibujo())
    assert "shape C" in str(info.value)


def test_orden_distinto_es_error():
    export = _export()
    export["shapes"].reverse()

    with pytest.raises(ValueError, match="línea 42") as info:
        recorridos_de_linea(LINEA, export, _dibujo())
    assert "shape B" in str(info.value)


def test_puntos_con_mas_decimales_que_redondean_a_los_del_export_se_aceptan():
    puntos_largos = [[-34.6000004, -58.4000003], [-34.6010002, -58.4010001]]
    dibujo = _dibujo()
    dibujo["ramales"][0]["points"] = puntos_largos
    export = _export()
    export["shapes"][0]["points"] = [-34.6, -58.4, -34.601, -58.401]

    resultado = recorridos_de_linea(LINEA, export, dibujo)

    assert resultado["shapes"][0]["points"] == [-34.6, -58.4, -34.601, -58.401]
