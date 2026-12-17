"""Catálogo de líneas (red.paquete.catalogo): color, agencias vigentes y catalogo.json."""

import pytest

from red.paquete.catalogo import agencias_vigentes, catalogo, normalizar_color


def _agencia(agency_id, nombre, desde, hasta=None):
    return {"agencyId": agency_id, "agencyName": nombre, "from": desde, "to": hasta}


def _mapa(*agencias):
    return {"lines": {"39": {"agencies": list(agencias), "suffixes": []}}}


def test_normalizar_color_acepta_hex_con_o_sin_numeral_y_cualquier_caso():
    assert normalizar_color("#A52A2A") == "a52a2a"
    assert normalizar_color("a52a2a") == "a52a2a"


def test_normalizar_color_traduce_nombre_sin_importar_caso():
    assert normalizar_color("brown") == "a52a2a"
    assert normalizar_color("Teal") == "008080"


def test_normalizar_color_rechaza_valor_desconocido():
    with pytest.raises(ValueError, match="magenta"):
        normalizar_color("magenta")


def test_normalizar_color_rechaza_hex_de_longitud_incorrecta():
    with pytest.raises(ValueError):
        normalizar_color("#abc")


def test_agencias_vigentes_excluye_vencida_e_incluye_la_que_vence_ese_dia():
    mapa = _mapa(
        _agencia("1", "VENCIDA", "2026-01-01", "2026-03-31"),
        _agencia("2", "VENCE HOY", "2026-01-01", "2026-06-15"),
    )
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["VENCE HOY"]


def test_agencias_vigentes_excluye_la_que_empieza_despues_de_la_fecha():
    mapa = _mapa(
        _agencia("1", "FUTURA", "2026-07-01"),
        _agencia("2", "ACTUAL", "2026-06-01", None),
    )
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["ACTUAL"]


def test_agencias_vigentes_incluye_la_que_empieza_ese_dia():
    mapa = _mapa(_agencia("1", "EMPIEZA HOY", "2026-06-15", None))
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["EMPIEZA HOY"]


def test_agencias_vigentes_repetida_aparece_una_vez_con_el_from_mas_reciente():
    mapa = _mapa(
        _agencia("1", "NOMBRE VIEJO", "2026-01-01", None),
        _agencia("1", "NOMBRE NUEVO", "2026-03-01", None),
    )
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["NOMBRE NUEVO"]


def test_agencias_vigentes_ordena_por_from_descendente():
    mapa = _mapa(
        _agencia("1", "A", "2026-01-01", None),
        _agencia("2", "C", "2026-05-01", None),
        _agencia("3", "B", "2026-03-01", None),
    )
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["C", "B", "A"]


def test_agencias_vigentes_excluye_entrada_sin_agency_id():
    mapa = _mapa(
        _agencia("", "SIN ID", "2026-01-01", None),
        _agencia("2", "CON ID", "2026-01-01", None),
    )
    assert agencias_vigentes(mapa, "39", "2026-06-15") == ["CON ID"]


def test_agencias_vigentes_linea_desconocida_da_lista_vacia():
    assert agencias_vigentes(_mapa(), "999", "2026-06-15") == []


def test_catalogo_arma_color_agencias_y_nombres_cortos():
    mapa = _mapa(_agencia("1", "AGENCIA 39", "2026-01-01", None))
    colores = {"39": "brown"}
    indice = {"lines": {"39": {"shortNames": ["39A", "39B"]}}}

    assert catalogo(["39"], colores, indice, mapa, "2026-06-15") == {
        "lineas": {
            "39": {
                "color": "a52a2a",
                "agencias": ["AGENCIA 39"],
                "nombres_cortos": ["39A", "39B"],
            }
        }
    }


def test_catalogo_linea_ausente_del_indice_tiene_nombres_cortos_vacios():
    mapa = _mapa(_agencia("1", "AGENCIA 39", "2026-01-01", None))
    colores = {"39": "#00FF00"}

    resultado = catalogo(["39"], colores, {"lines": {}}, mapa, "2026-06-15")

    assert resultado["lineas"]["39"]["nombres_cortos"] == []
    assert resultado["lineas"]["39"]["color"] == "00ff00"
