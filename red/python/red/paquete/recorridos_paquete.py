"""Une el export del modelo con el dibujo de una línea en `recorridos/<línea>.json`.

El export (`lines/<línea>.json`) aporta celdas y puntos del modelo; el dibujo
(`line_shapes/<línea>.json`) aporta `officialRef` y las paradas por ramal. Ambos
tienen que describir los mismos recorridos: si no, la app dibuja una cosa y el
modelo usa otra (bug de la línea 42, 2026-11-25).
"""

from itertools import zip_longest


def recorridos_de_linea(linea: str, export_linea: dict, dibujo_linea: dict) -> dict:
    """Devuelve `{"line", "shapes"}` con el export y el dibujo unidos por `shapeId`.

    Lanza ValueError si los shapes no coinciden en ids y orden, o si los puntos
    del export no son los del dibujo redondeados a 6 decimales.
    """
    recorridos = []
    for shape, ramal in zip_longest(export_linea["shapes"], dibujo_linea["ramales"]):
        if shape is None:
            raise ValueError(
                f"línea {linea}, shape {ramal['shapeId']}: está en el dibujo y no en el export"
            )
        if ramal is None:
            raise ValueError(
                f"línea {linea}, shape {shape['id']}: está en el export y no en el dibujo"
            )
        if shape["id"] != ramal["shapeId"]:
            raise ValueError(
                f"línea {linea}, shape {shape['id']}: el export tiene este shape "
                f"en esta posición y el dibujo tiene {ramal['shapeId']}"
            )
        esperados = [round(valor, 6) for par in ramal["points"] for valor in par]
        if shape["points"] != esperados:
            raise ValueError(
                f"línea {linea}, shape {shape['id']}: los points del export no "
                "coinciden con los del dibujo redondeados a 6 decimales"
            )
        recorridos.append(_unir_recorrido(shape, ramal))
    return {"line": linea, "shapes": recorridos}


def _unir_recorrido(shape: dict, ramal: dict) -> dict:
    """Arma un recorrido del paquete a partir de un shape del export y su ramal."""
    unido = {
        "id": shape["id"],
        "name": shape["name"],
        "short_name": shape["short_name"],
        "length_m": shape["length_m"],
        "n_cells": shape["n_cells"],
        "points": shape["points"],
        "cells": shape["cells"],
    }
    if "stops_m" in shape:
        unido["stops_m"] = shape["stops_m"]
    if "officialRef" in ramal:
        unido["official_ref"] = ramal["officialRef"]
    unido["stops"] = [
        # OSM tiene paradas sin nombre (2 de 34.199 el 2026-12-17): van con nombre vacío
        {
            "id": parada["id"],
            "name": parada.get("name", ""),
            "lat": parada["lat"],
            "lon": parada["lng"],
        }
        for parada in ramal["stops"]
    ]
    return unido
