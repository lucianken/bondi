"""Tests de `red.paquete.validar`: R2 a R6 del validador del paquete de datos.

Comportamiento observable (entradas y salidas), sin replicar la implementación. Cada test de
mutación parte de un paquete sintético válido (`paquete_sintetico.crear_paquete_valido`), muta el
archivo correspondiente y recalcula sus entradas de `archivos` para que el rechazo sea por la regla
que se prueba y no por R3 (salvo en los casos de R3).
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


def _leer_manifest(raiz: Path) -> dict:
    return json.loads((raiz / "manifest.json").read_text(encoding="utf-8"))


def _escribir_manifest(raiz: Path, manifest: dict) -> None:
    (raiz / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    reescribir_archivos(raiz)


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


# --- Mutaciones del manifest que R2 debe rechazar ---


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("lote", 2),
        ("lote", "1"),
        ("recorrido", 2),
        ("recorrido", "1"),
        ("paquete", 2),
    ],
)
def test_contratos_version_invalida_se_rechaza_con_R2(paquete: Path, campo: str, valor):
    """`contratos.paquete`, `contratos.lote` y `contratos.recorrido` tienen que ser 1."""
    manifest = _leer_manifest(paquete)
    manifest["contratos"][campo] = valor
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R2", campo), f"esperaba R2 para contratos.{campo}={valor!r}"


@pytest.mark.parametrize(
    ("campo_manifest", "valor"),
    [
        ("modelo", "3.0"),  # M != 2
        ("modelo", "2.0"),  # m < 3
        ("modelo", "1.5"),  # M != 2
        ("modelo", 2.3),  # no es string
        ("modelo", "2"),  # falta .m
    ],
)
def test_contratos_modelo_version_invalida_se_rechaza_con_R2(
    paquete: Path, campo_manifest: str, valor
):
    """`contratos.modelo` y `modelo.contrato` son strings "M.m" con M == 2 y m >= 3."""
    manifest = _leer_manifest(paquete)
    manifest["contratos"][campo_manifest] = valor
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R2", "modelo"), (
        f"esperaba R2 para contratos.{campo_manifest}={valor!r}"
    )


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("contrato", "3.0"),  # M != 2
        ("contrato", "2.0"),  # m < 3
        ("contrato", 2.3),  # no es string
    ],
)
def test_modelo_contrato_version_invalida_se_rechaza_con_R2(paquete: Path, campo: str, valor):
    """`modelo.contrato` es un string "M.m" con M == 2 y m >= 3."""
    manifest = _leer_manifest(paquete)
    manifest["modelo"][campo] = valor
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R2", "modelo.contrato"), (
        f"esperaba R2 para modelo.{campo}={valor!r}"
    )


# --- Mutaciones de archivos que R3 debe rechazar ---


def test_un_byte_cambiado_en_un_archivo_de_contenido_se_rechaza_con_R3(paquete: Path):
    """Si cambia un solo byte en un archivo de contenido (no en manifest), R3 lo rechaza."""
    raiz = paquete
    # Cambiamos un solo byte en parametros.json
    ruta = raiz / "parametros.json"
    contenido = ruta.read_bytes()
    # Cambiar un byte en el medio del contenido
    nuevo_contenido = contenido[:10] + b"X" + contenido[11:]
    ruta.write_bytes(nuevo_contenido)
    # Recalcular archivos para que R3 sea la regla que rechace (no R1)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R3"), "esperaba R3 por cambio en archivo de contenido"


def test_archivo_nuevo_sin_declarar_se_rechaza_con_R3(paquete: Path):
    """Si aparece un archivo nuevo en la carpeta sin estar en `archivos`, R3 lo rechaza."""
    raiz = paquete
    # Creamos un archivo nuevo sin declararlo en `archivos`
    (raiz / "archivo_nuevo.txt").write_text("sorpresa", encoding="utf-8")
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R3", "archivo_nuevo.txt"), (
        "esperaba R3 por archivo no declarado"
    )


def test_archivo_declarado_que_no_existe_se_rechaza_con_R3(paquete: Path):
    """Si un archivo figura en `archivos` pero no existe en la carpeta, R3 lo rechaza."""
    raiz = paquete
    _leer_manifest(raiz)
    # Borramos un archivo que figura en `archivos`
    ruta_borrada = "parametros.json"
    (raiz / ruta_borrada).unlink()
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R3", ruta_borrada), (
        "esperaba R3 por archivo declarado que no existe"
    )


@pytest.mark.parametrize(
    ("ruta", "nombre_esperado"),
    [
        ("label_line_map.json", "label_line_map.json"),
        ("catalogo.json", "catalogo.json"),
        ("parametros.json", "parametros.json"),
        ("calidad.json", "calidad.json"),
        ("modelo/manifest.json", "modelo/manifest.json"),
        ("modelo/path_eta.onnx", "modelo/path_eta.onnx"),
        ("recorridos/28.json", "recorridos/28.json"),
        ("recorridos/39.json", "recorridos/39.json"),
        ("paradas_compartidas/28.json", "paradas_compartidas/28.json"),
        ("paradas_compartidas/39.json", "paradas_compartidas/39.json"),
    ],
)
def test_archivo_obligatorio_ausente_se_rechaza_con_R3(
    paquete: Path, ruta: str, nombre_esperado: str
):
    """Cada archivo obligatorio del contrato tiene que existir; si falta, R3 lo informa."""
    raiz = paquete
    (raiz / ruta).unlink()
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R3", nombre_esperado), (
        f"esperaba R3 por falta de {nombre_esperado}"
    )


# --- Mutaciones de líneas que R4 debe rechazar ---


@pytest.mark.parametrize(
    ("nombre_archivo", "linea_invalida"),
    [
        ("recorridos/200.json", "200"),
        ("recorridos/0.json", "0"),
        ("recorridos/012.json", "012"),
        ("recorridos/12a.json", "12a"),
        ("paradas_compartidas/200.json", "200"),
        ("paradas_compartidas/0.json", "0"),
        ("paradas_compartidas/012.json", "012"),
        ("paradas_compartidas/12a.json", "12a"),
    ],
)
def test_linea_invalida_en_nombre_de_archivo_se_rechaza_con_R4(
    paquete: Path, nombre_archivo: str, linea_invalida: str
):
    """En `recorridos/` y `paradas_compartidas/`, las líneas son 1–199 sin ceros a la izquierda."""
    raiz = paquete
    # Creamos el archivo inválido
    (raiz / nombre_archivo).write_text(json.dumps({}), encoding="utf-8")
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R4", linea_invalida), (
        f"esperaba R4 para línea {linea_invalida!r} en {nombre_archivo}"
    )


def test_linea_invalida_en_catalogo_se_rechaza_con_R4(paquete: Path):
    """Las claves de `catalogo.json` `lineas` son líneas 1–199."""
    raiz = paquete
    catalogo = _leer_json(raiz, "catalogo.json")
    catalogo["lineas"]["200"] = {"color": "ff0000", "agencias": [], "nombres_cortos": []}
    _escribir_json(raiz, "catalogo.json", catalogo)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R4", "200"), "esperaba R4 para línea 200 en catalogo"


def test_linea_invalida_en_calidad_se_rechaza_con_R4(paquete: Path):
    """Las claves de `calidad.json` `lineas` son líneas 1–199."""
    raiz = paquete
    calidad = _leer_json(raiz, "calidad.json")
    calidad["lineas"]["0"] = {"habilitada": True}
    _escribir_json(raiz, "calidad.json", calidad)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R4", "0"), "esperaba R4 para línea 0 en calidad"


def test_linea_invalida_en_modelo_manifest_se_rechaza_con_R4(paquete: Path):
    """Las claves de `modelo/manifest.json` `lines` son líneas 1–199."""
    raiz = paquete
    manifest_modelo = _leer_json(raiz, "modelo/manifest.json")
    manifest_modelo["lines"]["12a"] = 99
    _escribir_json(raiz, "modelo/manifest.json", manifest_modelo)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R4", "12a"), "esperaba R4 para línea 12a en modelo/manifest"


# --- Mutaciones de calidad que R5 debe rechazar ---


def test_calidad_baja_sin_nota_se_rechaza_con_R5(paquete: Path):
    """Si `calidad` es "baja", `nota` es obligatorio."""
    raiz = paquete
    calidad = _leer_json(raiz, "calidad.json")
    # La línea 39 tiene calidad "baja" y nota; le sacamos la nota
    del calidad["lineas"]["39"]["nota"]
    _escribir_json(raiz, "calidad.json", calidad)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R5", "39"), "esperaba R5 por calidad 'baja' sin nota"


def test_linea_habilitada_que_no_esta_en_modelo_se_rechaza_con_R5(paquete: Path):
    """Una línea con `habilitada: true` tiene que estar en `lines` del modelo."""
    raiz = paquete
    calidad = _leer_json(raiz, "calidad.json")
    # Agregamos una línea 100 habilitada que no está en el modelo
    calidad["lineas"]["100"] = {"habilitada": True}
    _escribir_json(raiz, "calidad.json", calidad)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R5", "100"), (
        "esperaba R5 por línea habilitada fuera del modelo"
    )


def test_linea_habilitada_sin_recorridos_se_rechaza_con_R5(paquete: Path):
    """Una línea con `habilitada: true` tiene que tener `recorridos/<N>.json`."""
    raiz = paquete
    calidad = _leer_json(raiz, "calidad.json")
    # Agregamos una línea 101 habilitada sin recorridos
    calidad["lineas"]["101"] = {"habilitada": True}
    _escribir_json(raiz, "calidad.json", calidad)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R5", "101"), (
        "esperaba R5 por línea habilitada sin recorridos"
    )


# --- Mutaciones de conteos que R6 debe rechazar ---


def test_lineas_habilitadas_mal_contado_se_rechaza_con_R6(paquete: Path):
    """`lineas.habilitadas` tiene que ser la cantidad de líneas con `habilitada: true`."""
    raiz = paquete
    manifest = _leer_manifest(raiz)
    # Cambiamos `lineas.habilitadas` a un valor incorrecto
    manifest["lineas"]["habilitadas"] = 99
    _escribir_manifest(raiz, manifest)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R6", "habilitadas"), (
        "esperaba R6 por habilitadas mal contado"
    )


def test_lineas_total_mal_contado_se_rechaza_con_R6(paquete: Path):
    """`lineas.total` tiene que ser la cantidad de líneas de `lines` del modelo."""
    raiz = paquete
    manifest = _leer_manifest(raiz)
    # Cambiamos `lineas.total` a un valor incorrecto
    manifest["lineas"]["total"] = 99
    _escribir_manifest(raiz, manifest)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R6", "total"), "esperaba R6 por total mal contado"


def test_modelo_lineas_mal_contado_se_rechaza_con_R6(paquete: Path):
    """`modelo.lineas` tiene que ser la cantidad de líneas del modelo."""
    raiz = paquete
    manifest = _leer_manifest(raiz)
    # Cambiamos `modelo.lineas` a un valor incorrecto
    manifest["modelo"]["lineas"] = 99
    _escribir_manifest(raiz, manifest)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R6", "lineas"), "esperaba R6 por modelo.lineas mal contado"


def test_modelo_version_distinta_a_model_manifest_se_rechaza_con_R6(paquete: Path):
    """`modelo.version` tiene que ser igual a `model_version` de `modelo/manifest.json`."""
    raiz = paquete
    manifest_modelo = _leer_json(raiz, "modelo/manifest.json")
    manifest_modelo["model_version"] = "otra_version"
    _escribir_json(raiz, "modelo/manifest.json", manifest_modelo)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R6", "version"), "esperaba R6 por modelo.version distinto"


def test_modelo_contrato_distinto_a_contract_version_se_rechaza_con_R6(paquete: Path):
    """`modelo.contrato` tiene que ser igual a `contract_version` de `modelo/manifest.json`."""
    raiz = paquete
    manifest_modelo = _leer_json(raiz, "modelo/manifest.json")
    manifest_modelo["contract_version"] = "2.4"
    _escribir_json(raiz, "modelo/manifest.json", manifest_modelo)
    reescribir_archivos(raiz)
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R6", "contrato"), "esperaba R6 por modelo.contrato distinto"


@pytest.mark.parametrize("campo", ["paquete", "lote", "recorrido"])
def test_contrato_faltante_se_rechaza_con_R2(paquete: Path, campo: str):
    """`contratos.paquete`, `contratos.lote` y `contratos.recorrido` son obligatorios (valen 1)."""
    manifest = _leer_manifest(paquete)
    del manifest["contratos"][campo]
    _escribir_manifest(paquete, manifest)
    assert _tiene_problema(validar(paquete), "R2", campo)
