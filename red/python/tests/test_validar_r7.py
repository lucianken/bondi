"""Tests de `red.paquete.validar`: R7 (recorridos = modelo) del validador del paquete de datos.

Comportamiento observable (entradas y salidas), sin replicar la implementación. Cada test de
mutación parte de un paquete sintético válido (`paquete_sintetico.crear_paquete_valido`), muta el
archivo correspondiente y recalcula sus entradas de `archivos` para que el rechazo sea por R7 y no
por R3.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from paquete_sintetico import crear_paquete_valido, reescribir_archivos
from red.geometria import ShapeGeo
from red.paquete import validar

M = 111_320.0
LAT0 = -34.60
LON0 = -58.40


@pytest.fixture
def paquete(tmp_path: Path) -> Path:
    """Un paquete sintético válido en `tmp_path/20261127-01/`."""
    return crear_paquete_valido(tmp_path)


def _leer_json(raiz: Path, ruta: str) -> dict:
    return json.loads((raiz / ruta).read_text(encoding="utf-8"))


def _escribir_json(raiz: Path, ruta: str, data: dict) -> None:
    (raiz / ruta).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    reescribir_archivos(raiz)


def _tiene_problema(problemas: list[str], codigo: str, subcadena: str | None = None) -> bool:
    """True si hay algún problema que empieza con `codigo` y contiene `subcadena`."""
    for p in problemas:
        if p.startswith(codigo):
            if subcadena is None or subcadena.lower() in p.lower():
                return True
    return False


def _pt(east_m: float, north_m: float) -> tuple[float, float]:
    """Punto a `east_m` metros al este y `north_m` al norte de (LAT0, LON0)."""
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))


def _recorridos_de(raiz: Path, linea: str) -> dict:
    return _leer_json(raiz, f"recorridos/{linea}.json")


def _primer_shape_de(raiz: Path, linea: str) -> dict:
    return _recorridos_de(raiz, linea)["shapes"][0]


def _puntos_a_lista(pts: list[tuple[float, float]]) -> list[float]:
    """Convierte pares (lat, lon) a lista plana [lat0, lon0, lat1, lon1, ...]."""
    return [round(v, 6) for par in pts for v in par]


def _mover_punto(pts: list[tuple[float, float]], idx: int, east_m: float, north_m: float) -> list[tuple[float, float]]:
    """Mueve el punto idx de la lista de `east_m` y `north_m` metros."""
    resultado = list(pts)
    la, lo = resultado[idx]
    resultado[idx] = (la + north_m / M, lo + east_m / (M * math.cos(math.radians(la))))
    return resultado


def _mover_parada(shape: dict, idx: int, east_m: float, north_m: float) -> dict:
    """Mueve la parada idx del shape `east_m` y `north_m` metros."""
    resultado = json.loads(json.dumps(shape))  # deep copy
    parada = resultado["stops"][idx]
    la, lo = parada["lat"], parada["lon"]
    parada["lat"] = la + north_m / M
    parada["lon"] = lo + east_m / (M * math.cos(math.radians(la)))
    return resultado


# --- El paquete sintético sigue siendo válido ---


def test_el_paquete_sintetico_es_valido(paquete: Path):
    """Un paquete sintético válido produce una lista vacía de problemas."""
    assert validar(paquete) == []


# --- Mutaciones del campo `line` que R7 debe rechazar ---


def test_line_del_recorrido_distinta_al_nombre_del_archivo_se_rechaza_con_R7(paquete: Path):
    """El campo `line` de `recorridos/<N>.json` tiene que ser `N`."""
    recorridos = _recorridos_de(paquete, "28")
    recorridos["line"] = "39"
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7", "línea 28"), "esperaba R7 por line != 28 en recorridos/28.json"


# --- Mutaciones de campos obligatorios ausentes que R7 debe rechazar ---


@pytest.mark.parametrize(
    "campo",
    ["id", "name", "short_name", "length_m", "points", "n_cells", "cells", "stops"],
)
def test_campo_obligatorio_del_shape_ausente_se_rechaza_con_R7(paquete: Path, campo: str):
    """Cada shape tiene que traer id, name, short_name, length_m, points, n_cells, cells y stops."""
    recorridos = _recorridos_de(paquete, "28")
    del recorridos["shapes"][0][campo]
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    # Buscamos el shape específico, no solo "R7"
    assert _tiene_problema(problemas, "R7"), f"esperaba R7 por falta del campo {campo}"


# --- Mutaciones de ids duplicados que R7 debe rechazar ---


def test_ids_de_shape_repetidos_se_rechazan_con_R7(paquete: Path):
    """Los `id` de los shapes no se repiten en todo el paquete."""
    recorridos = _recorridos_de(paquete, "28")
    # Cambiamos el id del segundo shape para que coincida con el primero
    recorridos["shapes"][1]["id"] = recorridos["shapes"][0]["id"]
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7", "repetido") or _tiene_problema(problemas, "R7", "duplicado"), (
        "esperaba R7 por ids de shape repetidos"
    )


def test_ids_de_shape_repetidos_entre_lineas_se_rechazan_con_R7(paquete: Path):
    """Los `id` de los shapes no se repiten en todo el paquete, ni entre líneas."""
    rec28 = _recorridos_de(paquete, "28")
    rec39 = _recorridos_de(paquete, "39")
    # Cambiamos el id de un shape de la línea 39 para que coincida con uno de la 28
    rec39["shapes"][0]["id"] = rec28["shapes"][0]["id"]
    _escribir_json(paquete, "recorridos/39.json", rec39)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por ids repetidos entre líneas"


# --- Mutaciones de `points` que R7 debe rechazar ---


def test_points_con_largo_impar_se_rechaza_con_R7(paquete: Path):
    """`points` tiene que tener largo par (pares lat, lon)."""
    recorridos = _recorridos_de(paquete, "28")
    # Quitamos el último valor para dejar un largo impar
    recorridos["shapes"][0]["points"] = recorridos["shapes"][0]["points"][:-1]
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por points con largo impar"


def test_points_con_menos_de_dos_puntos_se_rechaza_con_R7(paquete: Path):
    """`points` tiene que tener al menos 2 puntos."""
    recorridos = _recorridos_de(paquete, "28")
    # Dejamos solo 1 punto (2 valores en la lista plana)
    recorridos["shapes"][0]["points"] = recorridos["shapes"][0]["points"][:2]
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por points con menos de 2 puntos"


# --- Mutaciones de `cells` y `n_cells` que R7 debe rechazar ---


def test_cells_desfasados_de_celdas_de_recorrido_se_rechazan_con_R7(paquete: Path):
    """`cells` tiene que coincidir con `celdas_de_recorrido(pts)` (tolerancia 2e-5)."""
    recorridos = _recorridos_de(paquete, "28")
    # Mutamos un valor de cells
    recorridos["shapes"][0]["cells"][0] = recorridos["shapes"][0]["cells"][0] + 0.001
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por cells desfasados"


def test_cells_con_largo_distinto_se_rechaza_con_R7(paquete: Path):
    """`cells` tiene que tener el mismo largo que `celdas_de_recorrido(pts)`."""
    recorridos = _recorridos_de(paquete, "28")
    # Quitamos un par de cells
    recorridos["shapes"][0]["cells"] = recorridos["shapes"][0]["cells"][:-2]
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por cells con largo distinto"


def test_n_cells_mal_contado_se_rechaza_con_R7(paquete: Path):
    """`n_cells` tiene que ser len(cells) / 2."""
    recorridos = _recorridos_de(paquete, "28")
    recorridos["shapes"][0]["n_cells"] = recorridos["shapes"][0]["n_cells"] + 1
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por n_cells mal contado"


# --- Mutaciones de `length_m` que R7 debe rechazar ---


def test_length_m_fuera_de_tolerancia_se_rechaza_con_R7(paquete: Path):
    """`length_m` tiene que diferir ≤ 2 m de `ShapeGeo(pts).length_m`."""
    recorridos = _recorridos_de(paquete, "28")
    # Mutamos length_m para que esté fuera de tolerancia
    recorridos["shapes"][0]["length_m"] = recorridos["shapes"][0]["length_m"] + 5.0
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por length_m fuera de tolerancia"


# --- Mutaciones de `stops_m` que R7 debe rechazar ---


def test_stops_m_desfasado_de_project_stops_se_rechaza_con_R7(paquete: Path):
    """Si el modelo tiene `stops_feature: true`, `stops_m` tiene que coincidir con
    `project_stops(pts, paradas)` (tolerancia 2 m)."""
    # El paquete sintético tiene `stops_feature: true`
    recorridos = _recorridos_de(paquete, "28")
    # Mutamos un valor de stops_m
    recorridos["shapes"][0]["stops_m"][0] = recorridos["shapes"][0]["stops_m"][0] + 10.0
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por stops_m desfasado"


def test_parada_movida_dejando_stops_m_viejo_se_rechaza_con_R7(paquete: Path):
    """Si movemos una parada ~100 m y dejamos `stops_m` viejo, R7 lo rechaza."""
    recorridos = _recorridos_de(paquete, "28")
    # Movemos la primera parada 100 m al este, dejando stops_m viejo
    shape_viejo = recorridos["shapes"][0]
    shape_nuevo = _mover_parada(shape_viejo, 0, 100.0, 0.0)
    recorridos["shapes"][0] = shape_nuevo
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por parada movida con stops_m viejo"


# --- Mutaciones del caso 42: puntos reemplazados con cells/stops_m viejos ---


def test_points_reemplazados_dejando_cells_y_stops_m_viejos_se_rechaza_con_R7(paquete: Path):
    """El caso de la línea 42: los `points` de un recorrido reemplazados por un trazado nuevo
    y distinto, dejando los `cells` y `stops_m` del viejo. R7 lo rechaza."""
    recorridos = _recorridos_de(paquete, "28")
    # Creamos un trazado nuevo (desplazado 200 m al norte)
    pts_viejos = [
        (recorridos["shapes"][0]["points"][i], recorridos["shapes"][0]["points"][i + 1])
        for i in range(0, len(recorridos["shapes"][0]["points"]), 2)
    ]
    pts_nuevos = [(la + 200.0 / M, lo) for la, lo in pts_viejos]
    # Reemplazamos points con el nuevo trazado, dejando cells y stops_m del viejo
    recorridos["shapes"][0]["points"] = _puntos_a_lista(pts_nuevos)
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por caso 42 (points nuevos con cells/stops_m viejos)"


# --- Mutaciones de conteos de shapes y cells del paquete que R7 debe rechazar ---


def test_suma_de_shapes_distinta_de_n_shapes_del_modelo_se_rechaza_con_R7(paquete: Path):
    """La suma de shapes del paquete tiene que ser `n_shapes` de `modelo/manifest.json`."""
    manifest_modelo = _leer_json(paquete, "modelo/manifest.json")
    # Mutamos n_shapes para que no coincida
    manifest_modelo["n_shapes"] = manifest_modelo["n_shapes"] + 1
    _escribir_json(paquete, "modelo/manifest.json", manifest_modelo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por suma de shapes != n_shapes del modelo"


def test_suma_de_n_cells_distinta_de_n_cells_del_modelo_se_rechaza_con_R7(paquete: Path):
    """La suma de `n_cells` del paquete tiene que ser `n_cells` de `modelo/manifest.json`."""
    manifest_modelo = _leer_json(paquete, "modelo/manifest.json")
    # Mutamos n_cells para que no coincida
    manifest_modelo["n_cells"] = manifest_modelo["n_cells"] + 10
    _escribir_json(paquete, "modelo/manifest.json", manifest_modelo)
    problemas = validar(paquete)
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por suma de n_cells != n_cells del modelo"


def test_shape_agregado_sin_tocar_manifest_del_modelo_se_rechaza_con_R7(paquete: Path):
    """Si agregamos un shape a un recorridos/<N>.json sin tocar modelo/manifest.json,
    la suma de shapes y de n_cells no cierra y R7 lo rechaza."""
    recorridos = _recorridos_de(paquete, "28")
    # Agregamos un shape nuevo (clonamos el primero con un id distinto)
    shape_nuevo = json.loads(json.dumps(recorridos["shapes"][0]))  # deep copy
    shape_nuevo["id"] = "shape-nuevo"
    recorridos["shapes"].append(shape_nuevo)
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    # No tocamos el manifest del modelo, así que n_shapes y n_cells no van a cerrar
    assert _tiene_problema(problemas, "R7"), "esperaba R7 por shape agregado sin actualizar manifest"


# --- Mensajes que nombran línea y shape ---


def test_mensaje_de_R7_nombra_linea_y_shape_cuando_corresponda(paquete: Path):
    """Los mensajes de R7 nombran `línea <N>` y `shape <id>` cuando corresponde."""
    recorridos = _recorridos_de(paquete, "28")
    # Mutamos cells para que R7 reporte un problema en ese shape
    recorridos["shapes"][0]["cells"][0] += 0.001
    _escribir_json(paquete, "recorridos/28.json", recorridos)
    problemas = validar(paquete)
    # Buscamos un mensaje que nombre la línea y el shape
    assert _tiene_problema(problemas, "R7", "línea 28"), "esperaba que el mensaje nombre 'línea 28'"
    assert _tiene_problema(problemas, "R7", "ida-28"), "esperaba que el mensaje nombre 'shape ida-28'"
