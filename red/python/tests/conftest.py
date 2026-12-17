"""Fuentes sintéticas para los tests de `armar` (F1.1).

`fuentes` arma, en `tmp_path`, un export del modelo, el dibujo de recorridos, las paradas, un
LABEL_LINE_MAP y una fuente de calidad, todos consistentes entre sí: 2 líneas (28 y 39), 2 shapes
cada una (ida y vuelta). Las celdas y los `stops_m` se calculan con `celdas_de_recorrido` y
`project_stops`, tal como exige el validador.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from red.geometria import ShapeGeo, celdas_de_recorrido
from red.stops import project_stops

LINEAS = ("28", "39")
AHORA = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)


def _escribir_json(ruta: Path, datos: object) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _ramal(linea: str, sentido: str, pts: list[tuple[float, float]], oficial: str | None) -> dict:
    """Ramal del dibujo: puntos, paradas sobre el recorrido y `officialRef` opcional."""
    paradas = [
        {"id": f"{linea}-{sentido}-p{k}", "name": f"Parada {k}", "lat": pts[i][0], "lng": pts[i][1]}
        for k, i in enumerate((2, 9))
    ]
    ramal = {
        "name": f"Línea {linea}: {sentido}",
        "shortName": f"{linea}-{sentido}",
        "shapeId": f"{linea}-{sentido}",
        "points": [list(p) for p in pts],
        "stops": paradas,
    }
    if oficial is not None:
        ramal["officialRef"] = oficial
    return ramal


def _shape_export(ramal: dict) -> dict:
    """Shape del export del modelo para el ramal dado (celdas y stops_m derivados)."""
    pts = [tuple(p) for p in ramal["points"]]
    paradas = [{"lat": s["lat"], "lng": s["lng"]} for s in ramal["stops"]]
    cells = celdas_de_recorrido(pts)
    return {
        "id": ramal["shapeId"],
        "name": ramal["name"],
        "short_name": ramal["shortName"],
        "length_m": round(ShapeGeo(pts).length_m, 2),
        "n_cells": len(cells) // 2,
        "points": [v for par in pts for v in par],
        "cells": cells,
        "stops_m": project_stops(pts, paradas),
    }


def _pasos(lat0: float) -> list[tuple[float, float]]:
    """Recorrido diagonal corto de 12 puntos (unos 1,2 km) a partir de `lat0`."""
    return [(round(lat0 + 0.0008 * i, 6), round(-58.4 + 0.0008 * i, 6)) for i in range(12)]


def _label_map() -> dict:
    agencia = {"agencyId": "9", "agencyName": "AGENCIA", "from": "2026-01-01", "to": None}
    return {
        "version": 3,
        "description": "LABEL_LINE_MAP sintético para tests de armar",
        "lines": {
            "28": {
                "agencies": [{**agencia, "agencyId": "9", "agencyName": "AGENCIA 28"}],
                "suffixes": [{"suffix": "4045", "agencyId": "9", "from": "2026-01-01", "to": None}],
            },
            "39": {
                "agencies": [{**agencia, "agencyId": "1", "agencyName": "AGENCIA 39"}],
                "suffixes": [{"suffix": "146", "agencyId": "1", "from": "2026-01-01", "to": None}],
            },
        },
        "other_lines": {},
    }


@pytest.fixture
def fuentes(tmp_path: Path) -> dict:
    """Fuentes consistentes. Devuelve los argumentos de `armar` (salida incluida)."""
    raiz = tmp_path / "fuentes"
    export, line_shapes, paradas = raiz / "export", raiz / "line_shapes", raiz / "paradas"
    for carpeta in (export / "lines", line_shapes, paradas):
        carpeta.mkdir(parents=True)

    colores = {"28": "#1E88E5", "39": "teal"}
    oficiales = {"28": ["ramal-28-ida-oficial", None], "39": [None, None]}
    export_shapes: dict[str, list[dict]] = {}
    for linea, lat0 in zip(LINEAS, (-34.60, -34.50), strict=True):
        ida = _pasos(lat0)
        ramales = [
            _ramal(linea, "ida", ida, oficiales[linea][0]),
            _ramal(linea, "vuelta", ida[::-1], oficiales[linea][1]),
        ]
        _escribir_json(line_shapes / f"{linea}.json", {"color": colores[linea], "ramales": ramales})
        export_shapes[linea] = [_shape_export(r) for r in ramales]
        _escribir_json(
            export / "lines" / f"{linea}.json", {"line": linea, "shapes": export_shapes[linea]}
        )
        _escribir_json(
            paradas / f"{linea}.json",
            {f"parada-{linea}": [{"line": "28" if linea == "39" else "39", "stopId": "x"}]},
        )

    _escribir_json(
        line_shapes / "index.json",
        {"lines": {"28": {"ramales": 2, "shortNames": ["28-ida", "28-vuelta"]}}},
    )
    cells = sum(s["n_cells"] for shapes in export_shapes.values() for s in shapes)
    _escribir_json(
        export / "manifest.json",
        {
            "contract_version": "2.3",
            "model_version": "path_v4_sintetico",
            "stops_feature": True,
            "lines": {linea: {"shapes": len(export_shapes[linea])} for linea in LINEAS},
            "n_shapes": sum(len(s) for s in export_shapes.values()),
            "n_cells": cells,
            "assignment": {
                "tol_m": 45,
                "margin_m": 20,
                "stop_max_perp_m": 100,
                "stop_fallback_perp_m": 25,
            },
            "constants": {"min_rem_m": 100, "terminal_zone_m": 300, "stopped_mps": 0.5},
            "reshaped_from": {"shapes_repo_commit": "c" * 40, "date": "2026-12-05"},
            "checkpoint": {"path": "ckpt/path.pt"},
            "files": {"path_eta.onnx": {"sha256": "0" * 64, "bytes": 21}},
        },
    )
    (export / "path_eta.onnx").write_bytes(b"onnx-falso-para-tests")
    checkpoint = raiz / "path.pt"
    checkpoint.write_bytes(b"checkpoint-falso")

    label_map = raiz / "LABEL_LINE_MAP.json"
    _escribir_json(label_map, _label_map())
    calidad = raiz / "calidad.json"
    _escribir_json(calidad, {"lineas": {"28": {"habilitada": True}}})

    return {
        "export": export,
        "line_shapes": line_shapes,
        "paradas": paradas,
        "label_map": label_map,
        "calidad": calidad,
        "checkpoint": checkpoint,
        "salida": tmp_path / "salida",
        "ahora": AHORA,
    }
