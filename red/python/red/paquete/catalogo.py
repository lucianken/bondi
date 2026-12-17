"""Catálogo de líneas del paquete (catalogo.json): color, agencias vigentes y nombres cortos.

Contrato: docs/contratos/paquete.md, sección "catalogo.json".
"""

import re

COLORES_NOMBRE = {
    "red": "ff0000",
    "green": "008000",
    "blue": "0000ff",
    "teal": "008080",
    "yellow": "ffff00",
    "khaki": "f0e68c",
    "gray": "808080",
    "brown": "a52a2a",
    "black": "000000",
}

_HEX6 = re.compile(r"[0-9a-f]{6}")


def normalizar_color(color: str) -> str:
    """Devuelve el color en hex de 6 dígitos, minúsculas y sin '#'.

    Acepta hex con o sin '#' (cualquier caso) o un nombre de COLORES_NOMBRE.
    Cualquier otro valor levanta ValueError.
    """
    minusculas = color.lower()
    if minusculas in COLORES_NOMBRE:
        return COLORES_NOMBRE[minusculas]
    hex6 = minusculas.removeprefix("#")
    if _HEX6.fullmatch(hex6):
        return hex6
    raise ValueError(f"Color no reconocido: {color!r}")


def agencias_vigentes(label_map: dict, linea: str, fecha: str) -> list[str]:
    """Nombres de las agencias de la línea vigentes en `fecha` (AAAA-MM-DD).

    Una agencia está vigente si from <= fecha y (to es null o to >= fecha).
    Si un agencyId se repite, se queda la entrada con `from` más reciente.
    Orden: `from` descendente. Línea ausente o sin agencias vigentes: [].
    """
    entradas = label_map.get("lines", {}).get(linea, {}).get("agencies", [])
    por_id: dict[str, dict] = {}
    for agencia in entradas:
        id_agencia = agencia.get("agencyId")
        if not id_agencia or agencia["from"] > fecha:
            continue
        if agencia.get("to") is not None and agencia["to"] < fecha:
            continue
        actual = por_id.get(id_agencia)
        if actual is None or agencia["from"] > actual["from"]:
            por_id[id_agencia] = agencia
    vigentes = sorted(por_id.values(), key=lambda a: a["from"], reverse=True)
    return [a["agencyName"] for a in vigentes]


def catalogo(
    lineas: list[str],
    colores: dict[str, str],
    indice: dict,
    label_map: dict,
    fecha: str,
) -> dict:
    """Arma `{"lineas": {...}}` para las líneas pedidas.

    `indice` es el índice de recorridos (`lines[<N>].shortNames`); una línea
    sin entrada en el índice tiene `nombres_cortos` vacío.
    """
    indice_lineas = indice.get("lines", {})
    return {
        "lineas": {
            linea: {
                "color": normalizar_color(colores[linea]),
                "agencias": agencias_vigentes(label_map, linea, fecha),
                "nombres_cortos": indice_lineas.get(linea, {}).get("shortNames") or [],
            }
            for linea in lineas
        }
    }
