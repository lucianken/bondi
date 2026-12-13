"""Tests de `red.paquete.validar`: R1 (manifest) del validador del paquete de datos.

Comportamiento observable (entradas y salidas), sin replicar la implementación. Cada test de
mutación parte de un paquete sintético válido (`paquete_sintetico.crear_paquete_valido`), muta el
manifest y recalcula sus entradas de `archivos` para que el rechazo sea por R1 y no por R3.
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


# --- El paquete sintético pasa ---


def test_el_paquete_sintetico_es_valido(paquete: Path):
    """Un paquete sintético válido produce una lista vacía de problemas."""
    assert validar(paquete) == []


def test_validar_acepta_un_str_como_ruta(paquete: Path):
    """`validar` acepta `Path` o `str` indistintamente."""
    assert validar(str(paquete)) == []


# --- Mutaciones del manifest que R1 debe rechazar ---


def test_manifest_borrado_se_rechaza_con_R1(tmp_path: Path):
    """Si falta `manifest.json`, el problema empieza con R1."""
    raiz = crear_paquete_valido(tmp_path)
    (raiz / "manifest.json").unlink()
    problemas = validar(raiz)
    assert len(problemas) >= 1
    assert problemas[0].startswith("R1")


def test_manifest_con_json_roto_se_rechaza_con_R1(paquete: Path):
    """Un `manifest.json` que no es JSON produce un problema R1."""
    (paquete / "manifest.json").write_text("{no es json", encoding="utf-8")
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("contrato", 2),
        ("contrato", "1"),
        ("paquete", "20261127"),  # sin -NN
        ("paquete", "20261127-1"),  # un dígito
        ("paquete", "paquete-uno"),  # no es AAAAMMDD-NN
        ("creado", "2026-11-27T12:00:00"),  # sin Z
        ("creado", 20261127),  # no es string
        ("red", ""),  # vacío
        ("red", 1),  # no es string
    ],
)
def test_campos_invalidos_del_manifest_se_rechazan_con_R1(paquete: Path, campo: str, valor):
    """Cualquier campo del manifest con tipo o formato inválido produce un problema R1."""
    manifest = _leer_manifest(paquete)
    manifest[campo] = valor
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas), f"esperaba R1 para {campo}={valor!r}"


def test_paquete_distinto_al_nombre_de_la_carpeta_se_rechaza_con_R1(tmp_path: Path):
    """El campo `paquete` debe coincidir con el nombre de la carpeta."""
    raiz = crear_paquete_valido(tmp_path)
    manifest = _leer_manifest(raiz)
    manifest["paquete"] = "20991231-09"
    _escribir_manifest(raiz, manifest)
    problemas = validar(raiz)
    assert any(p.startswith("R1") for p in problemas)


@pytest.mark.parametrize("campo", ["contratos", "modelo", "fuentes", "lineas", "archivos"])
def test_campo_objetivo_ausente_se_rechaza_con_R1(paquete: Path, campo: str):
    """Si falta un campo obligatorio del manifest, el problema empieza con R1."""
    manifest = _leer_manifest(paquete)
    del manifest[campo]
    # Se escribe sin recalcular `archivos`: si el campo borrado fuera `archivos`,
    # `reescribir_archivos` lo restauraría y la mutación no se observaría.
    (paquete / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas), f"esperaba R1 al quitar {campo}"


def test_modelo_sin_version_se_rechaza_con_R1(paquete: Path):
    """El objeto `modelo` del manifest necesita `version`, `contrato` y `lineas`."""
    manifest = _leer_manifest(paquete)
    del manifest["modelo"]["version"]
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas)


def test_lineas_total_como_string_se_rechaza_con_R1(paquete: Path):
    """`lineas.total` y `lineas.habilitadas` tienen que ser enteros."""
    manifest = _leer_manifest(paquete)
    manifest["lineas"]["total"] = "2"
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas)


def test_lineas_habilitadas_faltante_se_rechaza_con_R1(paquete: Path):
    """`lineas` necesita `total` y `habilitadas`."""
    manifest = _leer_manifest(paquete)
    del manifest["lineas"]["habilitadas"]
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas)


def test_contrato_distinto_de_uno_se_rechaza_con_R1(paquete: Path):
    """`contrato` es un entero igual a 1."""
    manifest = _leer_manifest(paquete)
    manifest["contrato"] = 2
    _escribir_manifest(paquete, manifest)
    problemas = validar(paquete)
    assert any(p.startswith("R1") for p in problemas)


def test_validar_no_lanza_excepciones_por_contenido_invalido(tmp_path: Path):
    """`validar` devuelve la lista de problemas; nunca lanza por contenido del paquete."""
    # Carpeta vacía: ni manifest ni nada.
    vacia = tmp_path / "20261127-01"
    vacia.mkdir()
    problemas = validar(vacia)
    assert isinstance(problemas, list)
    assert any(p.startswith("R1") for p in problemas)


def test_carpeta_inexistente_no_lanza_excepciones(tmp_path: Path):
    """Una carpeta que no existe produce un problema de la lista, no una excepción."""
    problemas = validar(tmp_path / "no-existe")
    assert isinstance(problemas, list)
    assert len(problemas) >= 1
