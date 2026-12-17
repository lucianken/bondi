"""Publicación del paquete (`publicar`): copia un paquete armado a un destino, atómica e inmutable.

El destino es una interfaz pequeña (`existe`, `preparar`, `confirmar`, `descartar`). Hoy existe
`DestinoCarpeta` (`<base>/paquetes/<id>/`); el de almacenamiento de objetos usará la misma interfaz.
Publicar no activa nada: la versión activa la decide el servidor (F2.1).
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from red.paquete import validar


class ErrorPublicacion(Exception):
    """El paquete no se pudo publicar: el mensaje dice qué regla o qué copia falló."""


class DestinoCarpeta:
    """Destino en una carpeta local: publica en `<base>/paquetes/<id>/`.

    Las carpetas temporales viven dentro de `paquetes/`, con nombre que empieza con `.`: ningún
    lector las considera.
    """

    def __init__(self, base: Path | str) -> None:
        self.paquetes = Path(base) / "paquetes"

    def existe(self, identificador: str) -> bool:
        """Indica si ya hay una versión `identificador`, con o sin manifest."""
        return (self.paquetes / identificador).exists()

    def preparar(self, identificador: str) -> Path:
        """Crea una carpeta temporal y devuelve `<temporal>/<id>/`, donde se copian los archivos."""
        self.paquetes.mkdir(parents=True, exist_ok=True)
        temporal = Path(tempfile.mkdtemp(prefix=".publicar-", dir=self.paquetes))
        raiz = temporal / identificador
        raiz.mkdir()
        return raiz

    def confirmar(self, raiz: Path) -> Path:
        """Renombra `<temporal>/<id>/` a `paquetes/<id>/` (la hace visible) y devuelve ese path."""
        publicado = self.paquetes / raiz.name
        raiz.rename(publicado)
        shutil.rmtree(raiz.parent, ignore_errors=True)
        return publicado

    def descartar(self, raiz: Path | None) -> None:
        """Borra la carpeta temporal de `raiz`, si la hay."""
        if raiz is not None:
            shutil.rmtree(raiz.parent, ignore_errors=True)


def publicar(paquete: Path | str, destino: DestinoCarpeta | Path | str) -> Path:
    """Publica el paquete armado en `destino` y devuelve la carpeta publicada.

    `destino` es una `DestinoCarpeta` o la carpeta base (se usa `DestinoCarpeta`). Lanza
    ErrorPublicacion si el paquete no pasa `validar`, si la versión ya está publicada o si la copia
    falla o no pasa `validar`. En esos casos el destino queda como estaba.
    """
    paquete = Path(paquete)
    if not isinstance(destino, DestinoCarpeta):
        destino = DestinoCarpeta(destino)

    problemas = validar(paquete)
    if problemas:
        raise ErrorPublicacion("el paquete no pasa el validador: " + "; ".join(problemas))
    identificador = json.loads((paquete / "manifest.json").read_text(encoding="utf-8"))["paquete"]
    if destino.existe(identificador):
        raise ErrorPublicacion(f"el paquete {identificador} ya está publicado; no se pisa")

    raiz = None
    try:
        raiz = destino.preparar(identificador)
        for relativa in _archivos_en_orden(paquete):
            (raiz / relativa).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(paquete / relativa, raiz / relativa)
        problemas = validar(raiz)
        if problemas:
            raise ErrorPublicacion("la copia no pasa el validador: " + "; ".join(problemas))
        return destino.confirmar(raiz)
    except OSError as error:
        destino.descartar(raiz)
        raise ErrorPublicacion(f"no se pudo publicar {identificador}: {error}") from error
    except BaseException:
        destino.descartar(raiz)
        raise


def _archivos_en_orden(paquete: Path) -> list[Path]:
    """Rutas relativas de los archivos del paquete, con `manifest.json` al final."""
    relativas = [ruta.relative_to(paquete) for ruta in paquete.rglob("*") if ruta.is_file()]
    return sorted(relativas, key=lambda r: (r.as_posix() == "manifest.json", r.as_posix()))
