"""Armado del paquete de datos (`armar`): une las fuentes en una carpeta `<salida>/<paquete>/`.

Lee el export del modelo, el dibujo de recorridos, las paradas, el LABEL_LINE_MAP y la fuente de
calidad; arma los archivos del contrato `docs/contratos/paquete.md`, valida la carpeta con
`validar` y la publica con el nombre final. Si algo falla no queda ninguna carpeta en `salida`.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import red
from red.paquete import validar
from red.paquete.calidad_parametros import calidad_del_paquete, parametros
from red.paquete.catalogo import catalogo
from red.paquete.recorridos_paquete import recorridos_de_linea

CONTRATO_PAQUETE = 1
DESFASE_BUENOS_AIRES = timedelta(hours=-3)


class ErrorArmado(Exception):
    """El paquete no se pudo armar: el mensaje dice qué fuente o qué regla falló."""


def armar(
    *,
    export: Path,
    line_shapes: Path,
    paradas: Path,
    label_map: Path,
    calidad: Path,
    salida: Path,
    paquete: str | None = None,
    ahora: datetime | None = None,
    fecha_agencias: str | None = None,
    checkpoint: Path | None = None,
    ts_offset_s: float = 30,
    max_ping_age_s: float = 600,
) -> Path:
    """Arma `<salida>/<paquete>/` desde las fuentes y devuelve su carpeta.

    Lanza ErrorArmado si una fuente falta o no cumple, si el paquete pedido ya existe o si el
    resultado no pasa `validar`. En ese caso no queda carpeta alguna en `salida`.
    """
    export, line_shapes, paradas = Path(export), Path(line_shapes), Path(paradas)
    label_map, calidad, salida = Path(label_map), Path(calidad), Path(salida)
    ahora_utc = (datetime.now(UTC) if ahora is None else ahora).astimezone(UTC)
    if fecha_agencias is None:
        fecha_agencias = (ahora_utc + DESFASE_BUENOS_AIRES).strftime("%Y-%m-%d")
    salida.mkdir(parents=True, exist_ok=True)
    identificador = _elegir_identificador(salida, paquete, ahora_utc)
    destino = salida / identificador

    tmp = Path(tempfile.mkdtemp(prefix=".armado-", dir=salida))
    try:
        raiz = tmp / identificador
        raiz.mkdir()
        _construir(
            raiz,
            export=export,
            line_shapes=line_shapes,
            paradas=paradas,
            label_map=label_map,
            calidad=calidad,
            fecha_agencias=fecha_agencias,
            checkpoint=checkpoint,
            ts_offset_s=ts_offset_s,
            max_ping_age_s=max_ping_age_s,
        )
        _escribir_json(
            raiz / "manifest.json", _manifest(raiz, identificador, ahora_utc, export, checkpoint)
        )
        problemas = validar(raiz)
        if problemas:
            raise ErrorArmado("el paquete no pasa el validador: " + "; ".join(problemas))
        raiz.rename(destino)
    except BaseException as error:
        shutil.rmtree(tmp, ignore_errors=True)
        if isinstance(error, ValueError):
            raise ErrorArmado(str(error)) from error
        if isinstance(error, KeyError):
            raise ErrorArmado(f"falta el campo {error} en una fuente") from error
        raise
    shutil.rmtree(tmp, ignore_errors=True)
    return destino


def _elegir_identificador(salida: Path, paquete: str | None, ahora_utc: datetime) -> str:
    """Devuelve `AAAAMMDD-NN` (el primero libre) o valida el `paquete` pedido."""
    if paquete is not None:
        if not re.fullmatch(r"\d{8}-\d{2}", paquete):
            raise ErrorArmado(f"identificador de paquete inválido: {paquete!r}")
        if (salida / paquete).exists():
            raise ErrorArmado(f"el paquete {paquete} ya existe en {salida}")
        return paquete
    dia = ahora_utc.strftime("%Y%m%d")
    for numero in range(1, 100):
        identificador = f"{dia}-{numero:02d}"
        if not (salida / identificador).exists():
            return identificador
    raise ErrorArmado(f"no quedan números de armado para el día {dia}")


def _construir(
    raiz: Path,
    *,
    export: Path,
    line_shapes: Path,
    paradas: Path,
    label_map: Path,
    calidad: Path,
    fecha_agencias: str,
    checkpoint: Path | None,
    ts_offset_s: float,
    max_ping_age_s: float,
) -> None:
    """Escribe todos los archivos del paquete en `raiz` salvo `manifest.json`."""
    manifest_export = _leer_json(export / "manifest.json")
    lineas = list(manifest_export["lines"])
    indice = _leer_json(line_shapes / "index.json")
    mapa = _leer_json(label_map)
    colores: dict[str, str] = {}

    for subcarpeta in ("recorridos", "paradas_compartidas", "modelo"):
        (raiz / subcarpeta).mkdir()
    for linea in lineas:
        dibujo = _leer_json(line_shapes / f"{linea}.json")
        export_linea = _leer_json(export / "lines" / f"{linea}.json")
        try:
            recorridos = recorridos_de_linea(linea, export_linea, dibujo)
        except KeyError as error:
            raise ErrorArmado(
                f"línea {linea}: falta el campo {error} en el export o el dibujo"
            ) from error
        _escribir_json(raiz / "recorridos" / f"{linea}.json", recorridos)
        _copiar(paradas / f"{linea}.json", raiz / "paradas_compartidas" / f"{linea}.json")
        colores[linea] = dibujo["color"]

    _copiar(label_map, raiz / "label_line_map.json")
    _escribir_json(raiz / "catalogo.json", catalogo(lineas, colores, indice, mapa, fecha_agencias))
    fuente_calidad = _leer_json(calidad)
    calidad_pkg = calidad_del_paquete(lineas, fuente_calidad)
    _escribir_json(raiz / "calidad.json", calidad_pkg)
    _escribir_json(
        raiz / "parametros.json",
        parametros(manifest_export, ts_offset_s=ts_offset_s, max_ping_age_s=max_ping_age_s),
    )
    _copiar(export / "path_eta.onnx", raiz / "modelo" / "path_eta.onnx")
    manifest_modelo = {k: v for k, v in manifest_export.items() if k != "files"}
    _escribir_json(raiz / "modelo" / "manifest.json", manifest_modelo)


def _manifest(
    raiz: Path,
    identificador: str,
    ahora_utc: datetime,
    export: Path,
    checkpoint: Path | None,
) -> dict[str, Any]:
    """Arma el manifest.json con los archivos ya escritos en `raiz`."""
    manifest_export = _leer_json(export / "manifest.json")
    modelo_lineas = manifest_export["lines"]
    calidad = _leer_json(raiz / "calidad.json")["lineas"]
    reshaped = manifest_export.get("reshaped_from") or {}
    ruta_checkpoint = (manifest_export.get("checkpoint") or {}).get("path")
    sha_checkpoint = _sha256(checkpoint) if checkpoint is not None else None
    archivos = {
        ruta.relative_to(raiz).as_posix(): {"sha256": _sha256(ruta), "bytes": ruta.stat().st_size}
        for ruta in sorted(raiz.rglob("*"))
        if ruta.is_file()
    }
    return {
        "contrato": CONTRATO_PAQUETE,
        "paquete": identificador,
        "creado": ahora_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "red": f"red-v{red.__version__}",
        "contratos": {
            "paquete": CONTRATO_PAQUETE,
            "lote": 1,
            "recorrido": 1,
            "modelo": manifest_export["contract_version"],
        },
        "modelo": {
            "version": manifest_export["model_version"],
            "contrato": manifest_export["contract_version"],
            "lineas": len(modelo_lineas),
        },
        "fuentes": {
            "label_line_map": {"sha256": _sha256(raiz / "label_line_map.json")},
            "recorridos": {
                "commit": reshaped.get("shapes_repo_commit"),
                "fecha": reshaped.get("date"),
            },
            "checkpoint": {"path": ruta_checkpoint, "sha256": sha_checkpoint},
        },
        "lineas": {
            "total": len(modelo_lineas),
            "habilitadas": sum(1 for datos in calidad.values() if datos["habilitada"] is True),
        },
        "archivos": archivos,
    }


def _leer_json(ruta: Path) -> Any:
    """Lee un JSON UTF-8; un archivo ausente o inválido es ErrorArmado."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except OSError as error:
        raise ErrorArmado(f"no se pudo leer {ruta}: {error}") from error
    except json.JSONDecodeError as error:
        raise ErrorArmado(f"{ruta} no es JSON válido: {error}") from error


def _escribir_json(ruta: Path, datos: Any) -> None:
    """Escribe `datos` como JSON UTF-8 sin escapar caracteres no ASCII."""
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _copiar(origen: Path, destino: Path) -> None:
    """Copia byte a byte; un archivo ausente es ErrorArmado."""
    try:
        shutil.copyfile(origen, destino)
    except OSError as error:
        raise ErrorArmado(f"no se pudo copiar {origen}: {error}") from error


def _sha256(ruta: Path) -> str:
    """Devuelve el sha256 hexadecimal del contenido de `ruta`."""
    try:
        return hashlib.sha256(ruta.read_bytes()).hexdigest()
    except OSError as error:
        raise ErrorArmado(f"no se pudo leer {ruta}: {error}") from error
