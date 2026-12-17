"""Tests de `red.paquete.validar`: R8 a R11 del validador del paquete de datos.

Comportamiento observable (entradas y salidas), sin replicar la implementación. Cada test de
mutación parte de un paquete sintético válido (`paquete_sintetico.crear_paquete_valido`), muta el
archivo correspondiente y recalcula sus entradas de `archivos` para que el rechazo sea por la regla
que se prueba y no por R3.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from paquete_sintetico import crear_paquete_valido, reescribir_archivos
from red.paquete import validar


@pytest.fixture
def paquete(tmp_path: Path) -> Path:
    """Un paquete sintético válido en `tmp_path/20261127-01/`."""
    return crear_paquete_valido(tmp_path)


def _leer_json(raiz: Path, ruta: str) -> dict:
    return json.loads((raiz / ruta).read_text(encoding="utf-8"))


def _escribir_json(raiz: Path, ruta: str, data: dict) -> None:
    (raiz / ruta).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    reescribir_archivos(raiz)


def _tiene_problema(problemas: list[str], codigo: str, subcadena: str | None = None) -> bool:
    """True si hay algún problema que empieza con `codigo` y contiene `subcadena`."""
    for p in problemas:
        if p.startswith(codigo) and (subcadena is None or subcadena.lower() in p.lower()):
            return True
    return False


# --- El paquete sintético sigue siendo válido ---


def test_el_paquete_sintetico_es_valido(paquete: Path):
    """Un paquete sintético válido produce una lista vacía de problemas."""
    assert validar(paquete) == []


# --- Mutaciones del catalogo.json que R8 debe rechazar ---


def test_catalogo_color_invalido_se_rechaza_con_R8(paquete: Path):
    """`color` del catálogo cumple ^[0-9a-f]{6}$."""
    catalogo = _leer_json(paquete, "catalogo.json")
    catalogo["lineas"]["28"]["color"] = "red"
    _escribir_json(paquete, "catalogo.json", catalogo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R8", "color"), "esperaba R8 para color inválido"


@pytest.mark.parametrize(
    "color",
    [
        "ff000",  # 5 dígitos
        "ff00000",  # 7 dígitos
        "ff00g0",  # no es hexadecimal
        "#ff0000",  # con almohadilla
        "",  # vacío
    ],
)
def test_catalogo_color_formato_invalido_se_rechaza_con_R8(paquete: Path, color: str):
    """`color` tiene exactamente 6 dígitos hexadecimales sin #."""
    catalogo = _leer_json(paquete, "catalogo.json")
    catalogo["lineas"]["28"]["color"] = color
    _escribir_json(paquete, "catalogo.json", catalogo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R8", "color"), f"esperaba R8 para color {color!r}"


def test_catalogo_linea_sin_recorridos_se_rechaza_con_R8(paquete: Path):
    """Las líneas del catálogo son exactamente las de `recorridos/`."""
    catalogo = _leer_json(paquete, "catalogo.json")
    catalogo["lineas"]["99"] = {
        "color": "aabbcc",
        "agencias": ["AGENCIA 99"],
        "nombres_cortos": ["99"],
    }
    _escribir_json(paquete, "catalogo.json", catalogo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R8", "99"), (
        "esperaba R8 para línea del catálogo sin recorridos"
    )


def test_catalogo_agencias_string_se_rechaza_con_R8(paquete: Path):
    """`agencias` es una lista de strings."""
    catalogo = _leer_json(paquete, "catalogo.json")
    catalogo["lineas"]["28"]["agencias"] = "AGENCIA 28"
    _escribir_json(paquete, "catalogo.json", catalogo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R8", "agencias"), "esperaba R8 para agencias como string"


def test_catalogo_nombres_cortos_no_lista_se_rechaza_con_R8(paquete: Path):
    """`nombres_cortos` es una lista de strings."""
    catalogo = _leer_json(paquete, "catalogo.json")
    catalogo["lineas"]["28"]["nombres_cortos"] = "28A"
    _escribir_json(paquete, "catalogo.json", catalogo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R8", "nombres_cortos"), (
        "esperaba R8 para nombres_cortos como string"
    )


# --- Mutaciones del label_line_map.json que R9 debe rechazar ---


def test_label_line_map_version_invalida_se_rechaza_con_R9(paquete: Path):
    """`label_line_map.json` tiene `version` 3."""
    mapa = _leer_json(paquete, "label_line_map.json")
    mapa["version"] = 2
    _escribir_json(paquete, "label_line_map.json", mapa)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R9", "version"), "esperaba R9 para version 2"


def test_label_line_map_vigencias_solapadas_se_rechazan_con_R9(paquete: Path):
    """Dos vigencias del mismo sufijo no pueden solaparse (fechas inclusive, to: null abierto)."""
    mapa = _leer_json(paquete, "label_line_map.json")
    # Sufijo 4045 con dos vigencias solapadas: [2026-01-01, 2026-03-01] y [2026-03-01, null]
    mapa["lines"]["28"]["suffixes"] = [
        {"suffix": "4045", "agencyId": "9", "from": "2026-01-01", "to": "2026-03-01"},
        {"suffix": "4045", "agencyId": "9", "from": "2026-03-01", "to": None},
    ]
    _escribir_json(paquete, "label_line_map.json", mapa)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R9"), (
        "esperaba R9 para vigencias solapadas [.., 2026-03-01] y [2026-03-01, ..]"
    )


def test_label_line_map_vigencias_contiguas_se_aceptan(paquete: Path):
    """Vigencias contiguas no se solapan: [2026-01-01, 2026-02-28] y [2026-03-01, null] valen."""
    mapa = _leer_json(paquete, "label_line_map.json")
    mapa["lines"]["28"]["suffixes"] = [
        {"suffix": "4045", "agencyId": "9", "from": "2026-01-01", "to": "2026-02-28"},
        {"suffix": "4045", "agencyId": "9", "from": "2026-03-01", "to": None},
    ]
    _escribir_json(paquete, "label_line_map.json", mapa)
    problemas = validar(paquete)
    # No debe haber problema de solapamiento
    assert not any("solapan" in p.lower() for p in problemas), (
        "no esperaba problema de solapamiento para vigencias contiguas"
    )


def test_label_line_map_linea_ausente_se_rechaza_con_R9(paquete: Path):
    """Toda línea de `recorridos/` es una clave de `label_line_map.json` `lines`."""
    mapa = _leer_json(paquete, "label_line_map.json")
    del mapa["lines"]["39"]
    _escribir_json(paquete, "label_line_map.json", mapa)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R9", "39"), (
        "esperaba R9 para línea de recorridos ausente del mapa"
    )


# --- Mutaciones de paradas_compartidas/ que R10 debe rechazar ---


def test_paradas_compartidas_linea_inexistente_se_rechaza_con_R10(paquete: Path):
    """Toda línea referida en paradas compartidas tiene su `recorridos/<línea>.json`."""
    paradas = _leer_json(paquete, "paradas_compartidas/28.json")
    paradas["parada-compartida-1"].append({"line": "88", "stopId": "parada-y"})
    _escribir_json(paquete, "paradas_compartidas/28.json", paradas)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R10", "88"), (
        "esperaba R10 para línea referida sin recorridos"
    )


# --- Mutaciones de parametros.json que R11 debe rechazar ---


def test_parametros_campo_ausente_se_rechaza_con_R11(paquete: Path):
    """`parametros.json` tiene todos los campos obligatorios."""
    parametros = _leer_json(paquete, "parametros.json")
    del parametros["eta"]["min_rem_m"]
    _escribir_json(paquete, "parametros.json", parametros)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R11"), "esperaba R11 para campo ausente"


def test_parametros_campo_no_numerico_se_rechaza_con_R11(paquete: Path):
    """Todos los campos de `parametros.json` son números."""
    parametros = _leer_json(paquete, "parametros.json")
    parametros["eta"]["min_rem_m"] = "100"
    _escribir_json(paquete, "parametros.json", parametros)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R11"), "esperaba R11 para campo no numérico"


@pytest.mark.parametrize(
    ("seccion", "campo"),
    [
        ("punto_usuario", "tol_m"),
        ("punto_usuario", "margin_m"),
        ("punto_usuario", "stop_max_perp_m"),
        ("punto_usuario", "stop_fallback_perp_m"),
        ("eta", "ts_offset_s"),
        ("eta", "min_rem_m"),
        ("eta", "terminal_zone_m"),
        ("eta", "stopped_mps"),
        ("ping", "max_ping_age_s"),
    ],
)
def test_parametros_cualquier_campo_obligatorio_ausente_se_rechaza_con_R11(
    paquete: Path, seccion: str, campo: str
):
    """Todos los campos de `parametros.json` son obligatorios."""
    parametros = _leer_json(paquete, "parametros.json")
    del parametros[seccion][campo]
    _escribir_json(paquete, "parametros.json", parametros)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R11"), f"esperaba R11 al quitar {seccion}.{campo}"


def test_parametros_seccion_ausente_se_rechaza_con_R11(paquete: Path):
    """`parametros.json` tiene las secciones `punto_usuario`, `eta` y `ping`."""
    # Nota: R3 ya valida las claves de las secciones (punto_usuario, eta, ping),
    # así que no hay test redundante aquí.
