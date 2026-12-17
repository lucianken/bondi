"""Tests de `publicar` (F1.6): publicación atómica e inmutable en una carpeta local, y su CLI.

Se parte de un paquete sintético válido (`paquete_sintetico.crear_paquete_valido`) en `tmp_path`.
La CLI se llama con `main([...])` y `capsys`; no hay subprocesos ni cambios de directorio.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

import pytest

from paquete_sintetico import PAQUETE, crear_paquete_valido
from red.paquete import ErrorPublicacion, publicar, validar
from red.paquete.__main__ import main


@pytest.fixture
def paquete(tmp_path: Path) -> Path:
    return crear_paquete_valido(tmp_path / "armado")


@pytest.fixture
def destino(tmp_path: Path) -> Path:
    return tmp_path / "destino"


def _hashes(carpeta: Path) -> dict[str, str]:
    """sha256 de cada archivo de `carpeta`, por ruta relativa."""
    return {
        ruta.relative_to(carpeta).as_posix(): hashlib.sha256(ruta.read_bytes()).hexdigest()
        for ruta in carpeta.rglob("*")
        if ruta.is_file()
    }


def _estado(carpeta: Path) -> dict[str, tuple[bytes, int]]:
    """Contenido y fecha de modificación de cada archivo de `carpeta`."""
    return {
        ruta.relative_to(carpeta).as_posix(): (ruta.read_bytes(), ruta.stat().st_mtime_ns)
        for ruta in carpeta.rglob("*")
        if ruta.is_file()
    }


def _arbol(carpeta: Path) -> list[str]:
    """Todas las entradas (carpetas y archivos) bajo `carpeta`, por ruta relativa."""
    if not carpeta.exists():
        return []
    return sorted(ruta.relative_to(carpeta).as_posix() for ruta in carpeta.rglob("*"))


def _romper_un_byte(paquete: Path) -> None:
    """Cambia el último byte del ONNX sin tocar el manifest: el sha256 deja de coincidir."""
    ruta = paquete / "modelo" / "path_eta.onnx"
    datos = bytearray(ruta.read_bytes())
    datos[-1] ^= 1
    ruta.write_bytes(bytes(datos))


def _falla_al_copiar(monkeypatch: pytest.MonkeyPatch, nombre: str) -> None:
    """Hace que copiar el archivo `nombre` falle como lo haría un disco lleno."""
    original = shutil.copyfile

    def copia(origen, destino, *args, **kwargs):
        if Path(origen).name == nombre:
            raise OSError("disco lleno (simulado)")
        return original(origen, destino, *args, **kwargs)

    monkeypatch.setattr(shutil, "copyfile", copia)


def test_publica_en_paquetes_con_su_id_y_los_mismos_hashes(paquete: Path, destino: Path):
    publicado = publicar(paquete, destino)

    assert publicado == destino / "paquetes" / PAQUETE
    assert validar(publicado) == []
    assert _hashes(publicado) == _hashes(paquete)


def test_no_queda_ninguna_carpeta_temporal_al_publicar(paquete: Path, destino: Path):
    publicar(paquete, destino)

    assert [p.name for p in (destino / "paquetes").iterdir()] == [PAQUETE]


def test_publicar_dos_veces_falla_y_la_primera_queda_intacta(paquete: Path, destino: Path):
    publicado = publicar(paquete, destino)
    antes = _estado(publicado)

    with pytest.raises(ErrorPublicacion):
        publicar(paquete, destino)

    assert _estado(publicado) == antes


def test_paquete_invalido_no_toca_el_destino(paquete: Path, destino: Path):
    destino.mkdir()
    (destino / "otro.txt").write_text("previo", encoding="utf-8")
    antes = _arbol(destino)
    _romper_un_byte(paquete)

    with pytest.raises(ErrorPublicacion, match="validador"):
        publicar(paquete, destino)

    assert _arbol(destino) == antes


def test_copia_interrumpida_no_deja_version_visible(
    paquete: Path, destino: Path, monkeypatch: pytest.MonkeyPatch
):
    _falla_al_copiar(monkeypatch, "calidad.json")

    with pytest.raises(ErrorPublicacion):
        publicar(paquete, destino)

    assert not (destino / "paquetes" / PAQUETE).exists()
    visibles = [p for p in (destino / "paquetes").iterdir() if not p.name.startswith(".")]
    assert visibles == []


def test_cli_publicar_devuelve_0_y_luego_1(
    paquete: Path, destino: Path, capsys: pytest.CaptureFixture[str]
):
    argumentos = ["publicar", str(paquete), "--destino", str(destino)]

    assert main(argumentos) == 0
    assert capsys.readouterr().out.strip() == str(destino / "paquetes" / PAQUETE)

    assert main(argumentos) == 1
    assert capsys.readouterr().err.strip() != ""


def test_cli_publicar_paquete_invalido_devuelve_1(
    paquete: Path, destino: Path, capsys: pytest.CaptureFixture[str]
):
    _romper_un_byte(paquete)

    assert main(["publicar", str(paquete), "--destino", str(destino)]) == 1
    assert capsys.readouterr().err.strip() != ""
    assert not (destino / "paquetes" / PAQUETE).exists()


def test_cli_publicar_copia_interrumpida_devuelve_1(
    paquete: Path,
    destino: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
):
    _falla_al_copiar(monkeypatch, "calidad.json")

    assert main(["publicar", str(paquete), "--destino", str(destino)]) == 1
    assert capsys.readouterr().err.strip() != ""
