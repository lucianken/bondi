"""Rearmado de un paquete sin reentrenar (`rearmar`, F1.8).

Toma un paquete válido (`base`) y arma uno nuevo con los mismos pesos (`modelo/path_eta.onnx`
copiado byte a byte) y los recorridos nuevos de `line_shapes/`. La geometría (`recorridos/<N>.json`,
`paradas_compartidas/<N>.json`) se regenera desde las fuentes; el resto se reusa o se recalcula como
en `armar`. Contrato: docs/contratos/paquete.md ("Regla de los recorridos").
"""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import red
from red.geometria import ShapeGeo, celdas_de_recorrido
from red.paquete import validar
from red.paquete.armado import (
    CONTRATO_PAQUETE,
    DESFASE_BUENOS_AIRES,
    ErrorArmado,
    _copiar,
    _elegir_identificador,
    _escribir_json,
    _leer_json,
    _sha256,
)
from red.paquete.calidad_parametros import calidad_del_paquete
from red.paquete.catalogo import catalogo
from red.stops import project_stops


def rearmar(
    *,
    base: Path,
    line_shapes: Path,
    paradas: Path,
    salida: Path,
    calidad: Path | None = None,
    label_map: Path | None = None,
    paquete: str | None = None,
    ahora: datetime | None = None,
    fecha_agencias: str | None = None,
) -> Path | None:
    """Arma `<salida>/<paquete>/` desde `base` y los recorridos nuevos; devuelve su carpeta.

    Devuelve None (y no crea nada) si los recorridos generados son idénticos a los del `base` y no
    se pasó otra `calidad` ni otro `label_map`. Lanza ErrorArmado si `base` no pasa `validar`, si
    falta una fuente, si una línea habilitada no tiene recorridos o si el resultado no valida.
    """
    base, line_shapes, paradas, salida = Path(base), Path(line_shapes), Path(paradas), Path(salida)
    ahora_utc = (datetime.now(UTC) if ahora is None else ahora).astimezone(UTC)
    if fecha_agencias is None:
        fecha_agencias = (ahora_utc + DESFASE_BUENOS_AIRES).strftime("%Y-%m-%d")

    problemas = validar(base)
    if problemas:
        raise ErrorArmado("el paquete base no pasa el validador: " + "; ".join(problemas))
    manifest_base = _leer_json(base / "manifest.json")
    modelo_base = _leer_json(base / "modelo" / "manifest.json")
    lineas = list(modelo_base["lines"])

    recorridos, colores, sin_shapes = _recorridos_nuevos(
        lineas, line_shapes, paradas, modelo_base.get("stops_feature", False)
    )
    calidad_pkg, cambio_calidad = _calidad(lineas, base, calidad)
    habilitadas = [
        linea
        for linea in sin_shapes
        if calidad_pkg.get("lineas", {}).get(linea, {}).get("habilitada") is True
    ]
    if habilitadas:
        raise ErrorArmado(
            "líneas habilitadas sin recorridos en line_shapes: " + ", ".join(habilitadas)
        )

    generados = _archivos_de_recorridos(recorridos, paradas)
    label_bytes = _leer_bytes(label_map) if label_map is not None else None
    cambio_label = label_bytes is not None and label_bytes != _leer_bytes(
        base / "label_line_map.json"
    )
    if generados == _archivos_de_recorridos_base(base) and not cambio_calidad and not cambio_label:
        return None

    fecha = ahora_utc.strftime("%Y-%m-%d")
    indice = _leer_json(line_shapes / "index.json")
    mapa = _leer_json(label_map if label_map is not None else base / "label_line_map.json")
    salida.mkdir(parents=True, exist_ok=True)
    identificador = _elegir_identificador(salida, paquete, ahora_utc)
    destino = salida / identificador

    tmp = Path(tempfile.mkdtemp(prefix=".rearmado-", dir=salida))
    try:
        raiz = tmp / identificador
        raiz.mkdir()
        _construir(
            raiz,
            base=base,
            generados=generados,
            recorridos=recorridos,
            colores=colores,
            sin_shapes=sin_shapes,
            label_bytes=label_bytes,
            calidad_pkg=calidad_pkg if calidad is not None else None,
            indice=indice,
            mapa=mapa,
            fecha_agencias=fecha_agencias,
            paquete_base=manifest_base["paquete"],
            fecha=fecha,
        )
        _escribir_json(
            raiz / "manifest.json",
            _manifest(raiz, identificador, ahora_utc, manifest_base, fecha),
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


def _recorridos_nuevos(
    lineas: list[str], line_shapes: Path, paradas: Path, stops_feature: bool
) -> tuple[dict[str, dict], dict[str, str], list[str]]:
    """Recorridos `{linea: {"line", "shapes"}}`, colores y líneas del modelo sin dibujo."""
    recorridos: dict[str, dict] = {}
    colores: dict[str, str] = {}
    sin_shapes: list[str] = []
    for linea in lineas:
        ruta = line_shapes / f"{linea}.json"
        if not ruta.exists():
            sin_shapes.append(linea)
            continue
        dibujo = _leer_json(ruta)
        try:
            recorridos[linea] = {
                "line": linea,
                "shapes": [_recorrido(ramal, stops_feature) for ramal in dibujo["ramales"]],
            }
            colores[linea] = dibujo["color"]
        except KeyError as error:
            raise ErrorArmado(f"línea {linea}: falta el campo {error} en el dibujo") from error
    return recorridos, colores, sin_shapes


def _recorrido(ramal: dict, stops_feature: bool) -> dict:
    """Arma un recorrido del paquete desde un ramal del dibujo (puntos sin redondear)."""
    pts = [tuple(par) for par in ramal["points"]]
    paradas = ramal["stops"]
    cells = celdas_de_recorrido(pts)
    unido: dict[str, Any] = {
        "id": ramal["shapeId"],
        "name": ramal["name"],
        "short_name": ramal["shortName"],
        "length_m": round(ShapeGeo(pts).length_m, 2),
        "n_cells": len(cells) // 2,
        "points": [round(valor, 6) for par in pts for valor in par],
        "cells": cells,
    }
    if stops_feature:
        unido["stops_m"] = project_stops(
            pts, [{"lat": parada["lat"], "lng": parada["lng"]} for parada in paradas]
        )
    if "officialRef" in ramal:
        unido["official_ref"] = ramal["officialRef"]
    unido["stops"] = [
        {
            "id": parada["id"],
            "name": parada.get("name", ""),
            "lat": parada["lat"],
            "lon": parada["lng"],
        }
        for parada in paradas
    ]
    return unido


def _calidad(lineas: list[str], base: Path, calidad: Path | None) -> tuple[dict, bool]:
    """Devuelve `(calidad del paquete, si cambió respecto del base)`."""
    base_calidad = _leer_json(base / "calidad.json")
    if calidad is None:
        return base_calidad, False
    try:
        nueva = calidad_del_paquete(lineas, _leer_json(calidad))
    except ValueError as error:
        raise ErrorArmado(str(error)) from error
    return nueva, nueva != base_calidad


def _archivos_de_recorridos(recorridos: dict[str, dict], paradas: Path) -> dict[str, bytes]:
    """Bytes de `recorridos/<N>.json` y `paradas_compartidas/<N>.json` que se generarían."""
    archivos: dict[str, bytes] = {}
    for linea, datos in recorridos.items():
        archivos[f"recorridos/{linea}.json"] = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        archivos[f"paradas_compartidas/{linea}.json"] = _leer_bytes(paradas / f"{linea}.json")
    return archivos


def _archivos_de_recorridos_base(base: Path) -> dict[str, bytes]:
    """Bytes de los `recorridos/` y `paradas_compartidas/` del paquete base."""
    return {
        ruta.relative_to(base).as_posix(): ruta.read_bytes()
        for carpeta in ("recorridos", "paradas_compartidas")
        for ruta in sorted((base / carpeta).glob("*.json"))
    }


def _construir(
    raiz: Path,
    *,
    base: Path,
    generados: dict[str, bytes],
    recorridos: dict[str, dict],
    colores: dict[str, str],
    sin_shapes: list[str],
    label_bytes: bytes | None,
    calidad_pkg: dict | None,
    indice: dict,
    mapa: dict,
    fecha_agencias: str,
    paquete_base: str,
    fecha: str,
) -> None:
    """Escribe en `raiz` todos los archivos del paquete salvo `manifest.json`."""
    for subcarpeta in ("recorridos", "paradas_compartidas", "modelo"):
        (raiz / subcarpeta).mkdir()
    for ruta, datos in generados.items():
        (raiz / ruta).write_bytes(datos)

    if label_bytes is None:
        _copiar(base / "label_line_map.json", raiz / "label_line_map.json")
    else:
        (raiz / "label_line_map.json").write_bytes(label_bytes)
    _escribir_json(
        raiz / "catalogo.json",
        catalogo(list(recorridos), colores, indice, mapa, fecha_agencias),
    )
    if calidad_pkg is None:
        _copiar(base / "calidad.json", raiz / "calidad.json")
    else:
        _escribir_json(raiz / "calidad.json", calidad_pkg)
    _copiar(base / "parametros.json", raiz / "parametros.json")
    _copiar(base / "modelo" / "path_eta.onnx", raiz / "modelo" / "path_eta.onnx")

    modelo = _leer_json(base / "modelo" / "manifest.json")
    rutas = [ruta for datos in recorridos.values() for ruta in datos["shapes"]]
    modelo["n_shapes"] = len(rutas)
    modelo["n_cells"] = sum(ruta["n_cells"] for ruta in rutas)
    if isinstance(modelo.get("stops"), dict):
        modelo["stops"]["n_stops"] = sum(len(ruta["stops"]) for ruta in rutas)
    modelo["reshaped_from"] = {
        "paquete_base": paquete_base,
        "fecha": fecha,
        "weights": "sin reentrenar",
        "lines_without_shapes": sin_shapes,
    }
    _escribir_json(raiz / "modelo" / "manifest.json", modelo)


def _manifest(
    raiz: Path,
    identificador: str,
    ahora_utc: datetime,
    manifest_base: dict,
    fecha: str,
) -> dict[str, Any]:
    """Arma el manifest.json con los archivos ya escritos en `raiz`."""
    modelo = _leer_json(raiz / "modelo" / "manifest.json")
    calidad = _leer_json(raiz / "calidad.json")["lineas"]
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
        "contratos": manifest_base["contratos"],
        "modelo": {
            "version": modelo["model_version"],
            "contrato": modelo["contract_version"],
            "lineas": len(modelo["lines"]),
        },
        "fuentes": {
            **manifest_base["fuentes"],
            "label_line_map": {"sha256": _sha256(raiz / "label_line_map.json")},
            "recorridos": {"commit": None, "fecha": fecha},
            "paquete_base": manifest_base["paquete"],
        },
        "lineas": {
            "total": len(modelo["lines"]),
            "habilitadas": sum(1 for datos in calidad.values() if datos["habilitada"] is True),
        },
        "archivos": archivos,
    }


def _leer_bytes(ruta: Path) -> bytes:
    """Lee un archivo como bytes; si no se puede, es ErrorArmado."""
    try:
        return ruta.read_bytes()
    except OSError as error:
        raise ErrorArmado(f"no se pudo leer {ruta}: {error}") from error
