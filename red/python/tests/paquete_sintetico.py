"""Generador de un paquete sintético válido según `docs/contratos/paquete.md`.

Lo usan los tests del validador (`test_validar.py`) y las tareas siguientes de F1.1. No lee datos
reales: todo se fabrica acá. El paquete tiene 2 líneas (28 y 39), 3 shapes en total (ida, vuelta y
paralela en la 28), paradas sobre el recorrido y `cells`/`stops_m` calculados con
`red.geometria.celdas_de_recorrido` y `red.stops.project_stops`, tal como exige el contrato.

Funciones principales:
  - `crear_paquete_valido(carpeta: Path) -> Path`: escribe `carpeta/20261127-01/` y devuelve esa
    carpeta.
  - `reescribir_archivos(carpeta_paquete: Path) -> None`: recalcula las entradas de `archivos` del
    manifest después de modificar cualquier archivo del paquete.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from red.geometria import ShapeGeo, celdas_de_recorrido
from red.stops import project_stops

# Constantes geográficas locales (mismo criterio que `sintetico.py`).
M = 111_320.0
LAT0 = -34.60
LON0 = -58.40

PAQUETE = "20261127-01"
CREADO = "2026-11-27T12:00:00Z"
RED = "red-0.2.0"
MODELO_VERSION = "path_v4_l1_s1_r20261127"
MODELO_CONTRATO = "2.3"


def _pt(east_m: float, north_m: float) -> tuple[float, float]:
    """Punto a `east_m` metros al este y `north_m` al norte de (LAT0, LON0)."""
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))


def _recto(
    length_m: float, paso_m: float = 50.0, norte_m: float = 0.0
) -> list[tuple[float, float]]:
    """Recorrido recto este-oeste a `norte_m` metros al norte de LAT0, un punto cada `paso_m`."""
    n = int(round(length_m / paso_m))
    return [_pt(x * paso_m, norte_m) for x in range(n + 1)]


def _shape(
    sid: str, name: str, short_name: str, pts: list[tuple[float, float]], paradas_en_m: list[float]
) -> dict:
    """Shape del paquete: `points`, `cells` y `stops_m` derivados, `stops` sobre el recorrido."""
    length_m = ShapeGeo(pts).length_m
    # points se guarda a 6 decimales; cells y stops_m se derivan de esos puntos redondeados,
    # como hace el export real (el validador los recalcula desde los points del paquete).
    pts = [(round(la, 6), round(lo, 6)) for la, lo in pts]
    cells = celdas_de_recorrido(pts)
    # Paradas colocadas a lo largo del recorrido, proyectadas con la misma fórmula del contrato.
    stops_pts = [
        pts[min(int(round(d / (length_m / (len(pts) - 1)))), len(pts) - 1)] for d in paradas_en_m
    ]
    stops = [
        {"id": f"parada-{sid}-{i}", "name": f"Parada {i}", "lat": la, "lon": lo}
        for i, (la, lo) in enumerate(stops_pts)
    ]
    stops_m = project_stops(pts, [{"lat": la, "lng": lo} for la, lo in stops_pts])
    return {
        "id": sid,
        "name": name,
        "short_name": short_name,
        "length_m": round(length_m, 2),
        "points": [v for par in pts for v in par],
        "n_cells": len(cells) // 2,
        "cells": cells,
        "stops_m": stops_m,
        "stops": stops,
    }


def _recorridos() -> dict[str, dict]:
    """Los recorridos del paquete: 28 con ida/vuelta/paralela, 39 con un shape."""
    return {
        "28": {
            "line": "28",
            "shapes": [
                _shape(
                    "ida-28", "Línea 28: Ramal A", "28A", _recto(3000.0), [300.0, 1200.0, 2400.0]
                ),
                _shape(
                    "vuelta-28", "Línea 28: Ramal B", "28B", _recto(3000.0)[::-1], [600.0, 1800.0]
                ),
                _shape(
                    "paralela-28",
                    "Línea 28: Paralela",
                    "28P",
                    _recto(2000.0, norte_m=110.0),
                    [400.0, 1600.0],
                ),
            ],
        },
        "39": {
            "line": "39",
            "shapes": [
                _shape("ida-39", "Línea 39: Ramal 1", "39", _recto(2500.0), [500.0, 2000.0]),
            ],
        },
    }


def _label_line_map() -> dict:
    return {
        "version": 3,
        "description": "LABEL_LINE_MAP sintético para tests",
        "lines": {
            "28": {
                "agencies": [
                    {"agencyId": "9", "agencyName": "AGENCIA 28", "from": "2026-01-01", "to": None}
                ],
                "suffixes": [{"suffix": "4045", "agencyId": "9", "from": "2026-01-01", "to": None}],
            },
            "39": {
                "agencies": [
                    {"agencyId": "1", "agencyName": "AGENCIA 39", "from": "2026-01-01", "to": None}
                ],
                "suffixes": [{"suffix": "146", "agencyId": "1", "from": "2026-01-01", "to": None}],
            },
        },
        "other_lines": {},
    }


def _catalogo() -> dict:
    return {
        "lineas": {
            "28": {"color": "ff0000", "agencias": ["AGENCIA 28"], "nombres_cortos": ["28A"]},
            "39": {"color": "00ff00", "agencias": ["AGENCIA 39"], "nombres_cortos": ["39"]},
        },
    }


def _parametros() -> str:
    """Devuelve `parametros.json` ya serializado con indentado de 2 espacios y `ensure_ascii=False`.

    Con indent=2 el byte 10 cae en la posición 10 (que es el carácter 'u' en 'punto_usuario'),
    lo que permite que los tests muten un byte y dejen el JSON sintácticamente válido pero con
    una clave semánticamente inválida (`punto_usXario` en lugar de `punto_usuario`).
    """
    return json.dumps(
        {
            "punto_usuario": {
                "tol_m": 45,
                "margin_m": 20,
                "stop_max_perp_m": 100,
                "stop_fallback_perp_m": 25,
            },
            "eta": {
                "ts_offset_s": 60,
                "min_rem_m": 100,
                "terminal_zone_m": 300,
                "stopped_mps": 0.5,
            },
            "ping": {"max_ping_age_s": 600},
        },
        ensure_ascii=False,
        indent=2,
    )


def _calidad() -> dict:
    return {
        "lineas": {
            "28": {"habilitada": True},
            "39": {"habilitada": True, "calidad": "baja", "nota": "cobertura medida baja"},
        },
    }


def _manifest_modelo(recorridos: dict[str, dict]) -> dict:
    n_shapes = sum(len(d["shapes"]) for d in recorridos.values())
    n_cells = sum(sh["n_cells"] for d in recorridos.values() for sh in d["shapes"])
    return {
        "contract_version": MODELO_CONTRATO,
        "model_version": MODELO_VERSION,
        "stops_feature": True,
        "lines": {ln: i for i, ln in enumerate(recorridos)},
        "n_shapes": n_shapes,
        "n_cells": n_cells,
    }


def _sha256_y_bytes(carpeta: Path, ruta_relativa: str) -> dict:
    data = (carpeta / ruta_relativa).read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def _archivos(carpeta: Path) -> dict:
    """Todas las entradas de `archivos`: cada archivo de la carpeta salvo `manifest.json`."""
    out: dict[str, dict] = {}
    for archivo in sorted(carpeta.rglob("*")):
        if not archivo.is_file():
            continue
        ruta = archivo.relative_to(carpeta).as_posix()
        if ruta == "manifest.json":
            continue
        out[ruta] = _sha256_y_bytes(carpeta, ruta)
    return out


def crear_paquete_valido(carpeta: Path) -> Path:
    """Escribe un paquete sintético válido en `carpeta/20261127-01/` y devuelve esa carpeta.

    Si `carpeta` ya contiene un paquete, lo sobrescribe.
    """
    carpeta = Path(carpeta)
    raiz = carpeta / PAQUETE
    if raiz.exists():
        import shutil

        shutil.rmtree(raiz)
    (raiz / "recorridos").mkdir(parents=True)
    (raiz / "paradas_compartidas").mkdir(parents=True)
    (raiz / "modelo").mkdir(parents=True)

    recorridos = _recorridos()
    (raiz / "label_line_map.json").write_text(
        json.dumps(_label_line_map(), ensure_ascii=False), encoding="utf-8"
    )
    (raiz / "catalogo.json").write_text(json.dumps(_catalogo()), encoding="utf-8")
    # Parámetros con indentación: deja espacios en posiciones seguras de mutar en los tests
    # (el byte 10 es un espacio dentro de `punto_usuario`, no un carácter clave).
    (raiz / "parametros.json").write_text(_parametros(), encoding="utf-8")
    (raiz / "calidad.json").write_text(json.dumps(_calidad()), encoding="utf-8")
    for ln, data in recorridos.items():
        (raiz / "recorridos" / f"{ln}.json").write_text(json.dumps(data), encoding="utf-8")
        (raiz / "paradas_compartidas" / f"{ln}.json").write_text(
            json.dumps({"parada-compartida-1": [{"line": ln, "stopId": "parada-x"}]}),
            encoding="utf-8",
        )
    (raiz / "modelo" / "manifest.json").write_text(
        json.dumps(_manifest_modelo(recorridos)), encoding="utf-8"
    )
    # ONNX falso: el validador (R1) solo comprueba que exista y figure en `archivos`.
    (raiz / "modelo" / "path_eta.onnx").write_bytes(b"onnx-falso-para-tests")

    manifest = {
        "contrato": 1,
        "paquete": PAQUETE,
        "creado": CREADO,
        "red": RED,
        "contratos": {"paquete": 1, "lote": 1, "recorrido": 1, "modelo": MODELO_CONTRATO},
        "modelo": {
            "version": MODELO_VERSION,
            "contrato": MODELO_CONTRATO,
            "lineas": len(recorridos),
        },
        "fuentes": {
            "label_line_map": {"sha256": "0" * 64},
            "recorridos": {"commit": "0" * 40, "fecha": "2026-11-27"},
            "checkpoint": {"path": "x.pt", "sha256": "0" * 64},
        },
        "lineas": {"total": len(recorridos), "habilitadas": 2},
        "archivos": {},
    }
    manifest["archivos"] = _archivos(raiz)
    (raiz / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return raiz


def reescribir_archivos(carpeta_paquete: Path) -> None:
    """Recalcula las entradas de `archivos` del manifest después de modificar un archivo."""
    carpeta_paquete = Path(carpeta_paquete)
    ruta_manifest = carpeta_paquete / "manifest.json"
    manifest = json.loads(ruta_manifest.read_text(encoding="utf-8"))
    manifest["archivos"] = _archivos(carpeta_paquete)
    ruta_manifest.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
