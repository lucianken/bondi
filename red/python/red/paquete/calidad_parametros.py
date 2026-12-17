"""Armado de calidad.json y parametros.json del paquete.

Contrato: docs/contratos/paquete.md (secciones `parametros.json` y `calidad.json`).
"""

# (sección de parametros.json, campo, sección del manifest de origen)
_DESDE_MANIFEST: tuple[tuple[str, str, str], ...] = (
    ("punto_usuario", "tol_m", "assignment"),
    ("punto_usuario", "margin_m", "assignment"),
    ("punto_usuario", "stop_max_perp_m", "assignment"),
    ("punto_usuario", "stop_fallback_perp_m", "assignment"),
    ("eta", "min_rem_m", "constants"),
    ("eta", "terminal_zone_m", "constants"),
    ("eta", "stopped_mps", "constants"),
)

_CAMPOS_OPCIONALES_CALIDAD = ("calidad", "nota")


def calidad_del_paquete(lineas_modelo: list[str], fuente: dict) -> dict:
    """Arma calidad.json a partir de la fuente de habilitación y calidad.

    Una línea del modelo ausente de la fuente queda `habilitada: false`.
    Falla si la fuente habilita líneas que el modelo no tiene.
    """
    entradas = fuente.get("lineas", {})
    modelo = set(lineas_modelo)
    sobrantes = [
        linea
        for linea, entrada in entradas.items()
        if entrada.get("habilitada") and linea not in modelo
    ]
    if sobrantes:
        raise ValueError(
            "Líneas habilitadas en la fuente que no están en el modelo: " + ", ".join(sobrantes)
        )

    lineas: dict[str, dict] = {}
    for linea in lineas_modelo:
        entrada = entradas.get(linea)
        if entrada is None:
            lineas[linea] = {"habilitada": False}
            continue
        item: dict = {"habilitada": entrada["habilitada"]}
        for campo in _CAMPOS_OPCIONALES_CALIDAD:
            if campo in entrada:
                item[campo] = entrada[campo]
        lineas[linea] = item
    return {"lineas": lineas}


def parametros(
    manifest_modelo: dict,
    ts_offset_s: float = 30,
    max_ping_age_s: float = 600,
) -> dict:
    """Arma parametros.json con los valores de `assignment` y `constants`.

    `ts_offset_s` y `max_ping_age_s` vienen como parámetro. Falla si falta
    algún valor del manifest, nombrando todos los faltantes.
    """
    resultado: dict[str, dict] = {
        "punto_usuario": {},
        "eta": {"ts_offset_s": ts_offset_s},
        "ping": {"max_ping_age_s": max_ping_age_s},
    }
    faltan: list[str] = []
    for seccion, campo, origen in _DESDE_MANIFEST:
        valores = manifest_modelo.get(origen) or {}
        if valores.get(campo) is None:
            faltan.append(f"{origen}.{campo}")
        else:
            resultado[seccion][campo] = valores[campo]
    if faltan:
        raise ValueError("Faltan en modelo/manifest.json: " + ", ".join(faltan))
    return resultado
