"""Tests de comportamiento de calidad_parametros (armado de calidad.json y parametros.json)."""

import pytest

from red.paquete.calidad_parametros import calidad_del_paquete, parametros


def _manifest() -> dict:
    return {
        "assignment": {
            "tol_m": 45,
            "margin_m": 20,
            "stop_max_perp_m": 100,
            "stop_fallback_perp_m": 25,
            "history_window_s": 300,
        },
        "constants": {
            "min_rem_m": 110,
            "terminal_zone_m": 310,
            "stopped_mps": 0.6,
        },
    }


# calidad_del_paquete


def test_calidad_copia_habilitada_calidad_y_nota():
    fuente = {
        "lineas": {
            "28": {
                "habilitada": True,
                "calidad": "baja",
                "nota": "el primer coche anunciado suele no ser el que llega",
            }
        }
    }
    salida = calidad_del_paquete(["28"], fuente)
    assert salida == {
        "lineas": {
            "28": {
                "habilitada": True,
                "calidad": "baja",
                "nota": "el primer coche anunciado suele no ser el que llega",
            }
        }
    }


def test_calidad_no_agrega_calidad_ni_nota_si_no_estaban():
    salida = calidad_del_paquete(["4"], {"lineas": {"4": {"habilitada": True}}})
    assert salida == {"lineas": {"4": {"habilitada": True}}}


def test_linea_del_modelo_ausente_de_la_fuente_queda_no_habilitada():
    salida = calidad_del_paquete(["4", "61"], {"lineas": {"4": {"habilitada": True}}})
    assert salida["lineas"]["61"] == {"habilitada": False}


def test_habilitada_fuera_del_modelo_falla_nombrando_todas():
    fuente = {
        "lineas": {
            "4": {"habilitada": True},
            "900": {"habilitada": True},
            "901": {"habilitada": True},
        }
    }
    with pytest.raises(ValueError) as error:
        calidad_del_paquete(["4"], fuente)
    assert "900" in str(error.value)
    assert "901" in str(error.value)


def test_deshabilitada_fuera_del_modelo_se_ignora():
    fuente = {"lineas": {"4": {"habilitada": True}, "900": {"habilitada": False}}}
    salida = calidad_del_paquete(["4"], fuente)
    assert salida == {"lineas": {"4": {"habilitada": True}}}


def test_doc_se_ignora():
    fuente = {"_doc": "texto de documentación", "lineas": {"4": {"habilitada": True}}}
    salida = calidad_del_paquete(["4"], fuente)
    assert salida == {"lineas": {"4": {"habilitada": True}}}


def test_calidad_no_incluye_metricas_de_capa_1():
    fuente = {"lineas": {"4": {"habilitada": True, "fantasma_pct": 12.5, "no_anunciado_pct": 8.0}}}
    salida = calidad_del_paquete(["4"], fuente)
    assert "fantasma_pct" not in salida["lineas"]["4"]
    assert "no_anunciado_pct" not in salida["lineas"]["4"]


# parametros


def test_parametros_toma_valores_del_manifest_y_parametros():
    salida = parametros(_manifest(), ts_offset_s=40, max_ping_age_s=500)
    assert salida == {
        "punto_usuario": {
            "tol_m": 45,
            "margin_m": 20,
            "stop_max_perp_m": 100,
            "stop_fallback_perp_m": 25,
        },
        "eta": {
            "ts_offset_s": 40,
            "min_rem_m": 110,
            "terminal_zone_m": 310,
            "stopped_mps": 0.6,
        },
        "ping": {"max_ping_age_s": 500},
    }


def test_parametros_ts_offset_por_defecto_es_30():
    salida = parametros(_manifest())
    assert salida["eta"]["ts_offset_s"] == 30


def test_parametros_no_incluye_parametros_de_asignacion_del_coche():
    salida = parametros(_manifest())
    assert "history_window_s" not in salida["punto_usuario"]


def test_parametros_falta_tol_m_falla_nombrandolo():
    manifest = _manifest()
    del manifest["assignment"]["tol_m"]
    with pytest.raises(ValueError, match="assignment.tol_m"):
        parametros(manifest)


def test_parametros_falta_constante_falla_nombrandola():
    manifest = _manifest()
    del manifest["constants"]["stopped_mps"]
    with pytest.raises(ValueError, match="constants.stopped_mps"):
        parametros(manifest)
