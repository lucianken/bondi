"""Tests de la CLI `python -m red.paquete` (subtarea 08-cli de F1.1).

La CLI tiene un subcomando `validar`: `python -m red.paquete validar <carpeta>`. Se prueba
llamando a `main(argv)` directo (sin subprocess) y capturando stdout/stderr con `capsys`.

Comportamiento observable, sin replicar la implementación:
  - paquete válido -> `main(["validar", carpeta])` devuelve 0 e imprime `paquete válido: <nombre>`
    (solo el nombre de la carpeta, no la ruta completa);
  - paquete inválido -> devuelve 1 e imprime una línea por problema, cada una con su código
    de regla al principio (R1, R2, ...);
  - sin argumentos o subcomando desconocido -> `SystemExit` de argparse (código 2), sin
    excepciones propias.

Las mutaciones del paquete inválido reusan `paquete_sintetico.reescribir_archivos` para que el
rechazo venga de la regla mutada y no de R3 (archivos con hashes desactualizados).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from paquete_sintetico import crear_paquete_valido, reescribir_archivos
from red.paquete.__main__ import main


@pytest.fixture
def paquete(tmp_path: Path) -> Path:
    """Un paquete sintético válido en `tmp_path/20261127-01/`."""
    return crear_paquete_valido(tmp_path)


def _mutar_manifest(raiz: Path, campo: str, valor: object) -> None:
    """Cambia `campo` en el manifest y recalcula las entradas de `archivos`."""
    ruta_manifest = raiz / "manifest.json"
    manifest = json.loads(ruta_manifest.read_text(encoding="utf-8"))
    manifest[campo] = valor
    ruta_manifest.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    reescribir_archivos(raiz)


# --- El paquete sintético válido sale con 0 y un solo mensaje -------------------------------


def test_validar_paquete_valido_sale_con_cero(
    paquete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["validar", str(paquete)]) == 0
    salida = capsys.readouterr().out
    lineas = [linea.strip() for linea in salida.splitlines() if linea.strip()]
    assert len(lineas) == 1
    assert lineas[0] == f"paquete válido: {paquete.name}"


def test_validar_imprime_solo_el_nombre_de_la_carpeta(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """El mensaje dice el nombre de la carpeta, no la ruta completa."""
    carpeta = crear_paquete_valido(tmp_path)
    assert main(["validar", str(carpeta)]) == 0
    salida = capsys.readouterr().out
    assert str(carpeta) not in salida
    assert carpeta.name in salida


# --- El paquete inválido sale con 1 y una línea por problema -------------------------------


def test_validar_contratos_lote_desconocido_sale_con_uno(
    paquete: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`contratos.lote = 2` (versión que el código no conoce) es problema de R2."""
    _mutar_manifest(
        paquete, "contratos", {"paquete": 1, "lote": 2, "recorrido": 1, "modelo": "2.3"}
    )
    assert main(["validar", str(paquete)]) == 1
    salida = capsys.readouterr().out
    lineas = [linea.strip() for linea in salida.splitlines() if linea.strip()]
    assert len(lineas) == 1
    assert lineas[0].startswith("R2")
    assert "lote" in lineas[0]


def test_validar_sin_manifest_sale_con_uno(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Una carpeta sin `manifest.json` no es un paquete: R1."""
    vacia = tmp_path / "20261127-02"
    vacia.mkdir()
    assert main(["validar", str(vacia)]) == 1
    lineas = [linea.strip() for linea in capsys.readouterr().out.splitlines() if linea.strip()]
    assert len(lineas) == 1
    assert lineas[0].startswith("R1")


def test_validar_problemas_multiples_imprime_una_linea_por_problema(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Dos problemas a la vez (R1 y R2): dos líneas, cada una con su código al principio."""
    carpeta = crear_paquete_valido(tmp_path)
    ruta_manifest = carpeta / "manifest.json"
    manifest = json.loads(ruta_manifest.read_text(encoding="utf-8"))
    manifest["paquete"] = "99999999-99"  # R1: el id no coincide con el nombre de la carpeta
    manifest["contratos"] = {"paquete": 1, "lote": 2, "recorrido": 1, "modelo": "2.3"}  # R2
    ruta_manifest.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    reescribir_archivos(carpeta)

    assert main(["validar", str(carpeta)]) == 1
    lineas = [linea.strip() for linea in capsys.readouterr().out.splitlines() if linea.strip()]
    assert len(lineas) == 2
    codigos = sorted(linea[:2] for linea in lineas)
    assert codigos == ["R1", "R2"]


# --- Sin subcomando o subcomando desconocido: SystemExit de argparse ------------------------


def test_sin_argumentos_sale_con_systemexit_de_argparse(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as salida:
        main([])
    assert salida.value.code == 2


def test_subcomando_desconocido_sale_con_systemexit_de_argparse(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as salida:
        main(["publicar", "/alguna/carpeta"])
    assert salida.value.code == 2


def test_validar_sin_carpeta_sale_con_systemexit_de_argparse(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as salida:
        main(["validar"])
    assert salida.value.code == 2
