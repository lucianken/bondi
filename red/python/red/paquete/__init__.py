"""Subpaquete `red.paquete`: armado, validación y publicación del paquete de datos.

El validador (`validar(carpeta)`) corre las reglas del contrato `docs/contratos/paquete.md` sobre
la carpeta de un paquete y devuelve la lista de problemas encontrados (vacía
si el paquete es válido).
Cada problema empieza con el código de la regla (R1, R2, ...).

Cada regla vive en su propia función (`_validar_manifest`, `_validar_contratos`,
..., `_validar_recorridos`) y appendea problemas al mismo listado.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from red.geometria import ShapeGeo, celdas_de_recorrido
from red.stops import project_stops


def _validar_manifest(carpeta: Path) -> tuple[list[str], dict[str, Any] | None]:
    """Valida R1 (manifest.json) y devuelve (problemas, manifest_parseado | None)."""
    problemas: list[str] = []
    ruta_manifest = carpeta / "manifest.json"

    # Verificar que existe
    if not ruta_manifest.exists():
        problemas.append("R1: falta manifest.json")
        return problemas, None

    # Intentar parsear JSON
    try:
        contenido = ruta_manifest.read_text(encoding="utf-8")
        manifest = json.loads(contenido)
    except json.JSONDecodeError as e:
        problemas.append(f"R1: manifest.json no es JSON válido: {e}")
        return problemas, None
    except Exception as e:
        problemas.append(f"R1: no se pudo leer manifest.json: {e}")
        return problemas, None

    # Verificar que es un objeto/dict
    if not isinstance(manifest, dict):
        problemas.append("R1: manifest.json debe ser un objeto JSON")
        return problemas, None

    # Validar campo `contrato`: entero igual a 1
    if "contrato" not in manifest:
        problemas.append("R1: falta campo obligatorio `contrato`")
    else:
        contrato = manifest["contrato"]
        if not isinstance(contrato, int):
            problemas.append(f"R1: `contrato` debe ser entero, es {type(contrato).__name__}")
        elif contrato != 1:
            problemas.append(f"R1: `contrato` debe ser 1, es {contrato}")

    # Validar campo `paquete`: string AAAAMMDD-NN
    if "paquete" not in manifest:
        problemas.append("R1: falta campo obligatorio `paquete`")
    else:
        paquete = manifest["paquete"]
        if not isinstance(paquete, str):
            problemas.append(f"R1: `paquete` debe ser string, es {type(paquete).__name__}")
        else:
            if not re.match(r"^\d{8}-\d{2}$", paquete):
                problemas.append(f"R1: `paquete` debe tener formato AAAAMMDD-NN, es {paquete!r}")
            elif paquete != carpeta.name:
                problemas.append(
                    f"R1: `paquete` ({paquete!r}) no coincide con el nombre de la "
                    f"carpeta ({carpeta.name!r})"
                )

    # Validar campo `creado`: string ISO 8601 UTC terminado en Z
    if "creado" not in manifest:
        problemas.append("R1: falta campo obligatorio `creado`")
    else:
        creado = manifest["creado"]
        if not isinstance(creado, str):
            problemas.append(f"R1: `creado` debe ser string, es {type(creado).__name__}")
        elif not creado.endswith("Z"):
            problemas.append(f"R1: `creado` debe terminar en Z (UTC), es {creado!r}")

    # Validar campo `red`: string no vacío
    if "red" not in manifest:
        problemas.append("R1: falta campo obligatorio `red`")
    else:
        red = manifest["red"]
        if not isinstance(red, str):
            problemas.append(f"R1: `red` debe ser string, es {type(red).__name__}")
        elif not red:
            problemas.append("R1: `red` no puede ser string vacío")

    # Validar campo `contratos`: objeto
    if "contratos" not in manifest:
        problemas.append("R1: falta campo obligatorio `contratos`")
    else:
        contratos = manifest["contratos"]
        if not isinstance(contratos, dict):
            problemas.append(f"R1: `contratos` debe ser objeto, es {type(contratos).__name__}")

    if "modelo" not in manifest:
        problemas.append("R1: falta campo obligatorio `modelo`")
    else:
        modelo = manifest["modelo"]
        if not isinstance(modelo, dict):
            problemas.append(f"R1: `modelo` debe ser objeto, es {type(modelo).__name__}")
        else:
            for campo in ["version", "contrato", "lineas"]:
                if campo not in modelo:
                    problemas.append(f"R1: falta campo obligatorio `modelo.{campo}`")

    # Validar campo `fuentes`: objeto
    if "fuentes" not in manifest:
        problemas.append("R1: falta campo obligatorio `fuentes`")
    else:
        fuentes = manifest["fuentes"]
        if not isinstance(fuentes, dict):
            problemas.append(f"R1: `fuentes` debe ser objeto, es {type(fuentes).__name__}")

    # Validar campo `lineas`: objeto con total y habilitadas (enteros)
    if "lineas" not in manifest:
        problemas.append("R1: falta campo obligatorio `lineas`")
    else:
        lineas = manifest["lineas"]
        if not isinstance(lineas, dict):
            problemas.append(f"R1: `lineas` debe ser objeto, es {type(lineas).__name__}")
        else:
            for campo in ["total", "habilitadas"]:
                if campo not in lineas:
                    problemas.append(f"R1: falta campo obligatorio `lineas.{campo}`")
                else:
                    valor = lineas[campo]
                    if not isinstance(valor, int):
                        problemas.append(
                            f"R1: `lineas.{campo}` debe ser entero, es {type(valor).__name__}"
                        )

    # Validar campo `archivos`: objeto
    if "archivos" not in manifest:
        problemas.append("R1: falta campo obligatorio `archivos`")
    else:
        archivos = manifest["archivos"]
        if not isinstance(archivos, dict):
            problemas.append(f"R1: `archivos` debe ser objeto, es {type(archivos).__name__}")

    return problemas, manifest


def _validar_contratos(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R2 (versiones de contrato)."""
    problemas: list[str] = []

    if "contratos" not in manifest:
        return problemas

    contratos = manifest["contratos"]
    if not isinstance(contratos, dict):
        return problemas

    # Validar contratos.paquete, contratos.lote, contratos.recorrido: todos 1
    for campo in ["paquete", "lote", "recorrido"]:
        if campo not in contratos:
            problemas.append(f"R2: falta contratos.{campo} (tiene que ser 1)")
        elif contratos[campo] != 1:
            problemas.append(f"R2: contratos.{campo} debe ser 1, es {contratos[campo]!r}")

    # Validar contratos.modelo: string "M.m" con M == 2 y m >= 3
    if "modelo" in contratos:
        valor = contratos["modelo"]
        if not isinstance(valor, str):
            problemas.append(
                f"R2: contratos.modelo debe ser string 'M.m', es {type(valor).__name__}"
            )
        else:
            match = re.match(r"^(\d+)\.(\d+)$", valor)
            if not match:
                problemas.append(f"R2: contratos.modelo debe ser 'M.m', es {valor!r}")
            else:
                M = int(match.group(1))
                m = int(match.group(2))
                if M != 2:
                    problemas.append(f"R2: contratos.modelo debe tener M=2, es {valor!r}")
                elif m < 3:
                    problemas.append(f"R2: contratos.modelo debe tener m>=3, es {valor!r}")

    # Validar modelo.contrato: string "M.m" con M == 2 y m >= 3
    if "modelo" in manifest and isinstance(manifest["modelo"], dict):
        modelo = manifest["modelo"]
        if "contrato" in modelo:
            valor = modelo["contrato"]
            if not isinstance(valor, str):
                problemas.append(
                    f"R2: modelo.contrato debe ser string 'M.m', es {type(valor).__name__}"
                )
            else:
                match = re.match(r"^(\d+)\.(\d+)$", valor)
                if not match:
                    problemas.append(f"R2: modelo.contrato debe ser 'M.m', es {valor!r}")
                else:
                    M = int(match.group(1))
                    m = int(match.group(2))
                    if M != 2:
                        problemas.append(f"R2: modelo.contrato debe tener M=2, es {valor!r}")
                    elif m < 3:
                        problemas.append(f"R2: modelo.contrato debe tener m>=3, es {valor!r}")

    return problemas


def _validar_archivos(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R3 (archivos declarados y obligatorios)."""
    import hashlib

    problemas: list[str] = []

    if "archivos" not in manifest:
        return problemas

    archivos = manifest["archivos"]
    if not isinstance(archivos, dict):
        return problemas

    # Validar que cada archivo declarado exista y tenga el sha256 y bytes correctos
    for ruta_relativa, info in archivos.items():
        if not isinstance(info, dict):
            continue

        ruta_completa = carpeta / ruta_relativa

        # Verificar que existe
        if not ruta_completa.exists():
            problemas.append(f"R3: falta archivo declarado {ruta_relativa}")
            continue

        # Verificar sha256
        if "sha256" in info:
            try:
                contenido = ruta_completa.read_bytes()
                sha256_real = hashlib.sha256(contenido).hexdigest()
                if sha256_real != info["sha256"]:
                    problemas.append(f"R3: {ruta_relativa} sha256 no coincide")
            except Exception as e:
                problemas.append(f"R3: no se pudo leer {ruta_relativa}: {e}")

        # Verificar bytes
        if "bytes" in info:
            try:
                tamaño_real = ruta_completa.stat().st_size
                if tamaño_real != info["bytes"]:
                    problemas.append(
                        f"R3: {ruta_relativa} tiene {tamaño_real} bytes, esperaba {info['bytes']}"
                    )
            except Exception as e:
                problemas.append(f"R3: no se pudo obtener tamaño de {ruta_relativa}: {e}")

    # Verificar contenido de parametros.json
    ruta_parametros = carpeta / "parametros.json"
    if ruta_parametros.exists():
        try:
            datos = json.loads(ruta_parametros.read_text(encoding="utf-8"))
            if not isinstance(datos, dict):
                problemas.append("R3: parametros.json debe ser un objeto JSON")
            else:
                claves_esperadas = {"punto_usuario", "eta", "ping"}
                claves_actuales = set(datos.keys())
                if claves_actuales != claves_esperadas:
                    faltantes = claves_esperadas - claves_actuales
                    sobrantes = claves_actuales - claves_esperadas
                    if faltantes:
                        problemas.append(f"R3: parametros.json faltan claves: {sorted(faltantes)}")
                    if sobrantes:
                        problemas.append(
                            f"R3: parametros.json tiene claves desconocidas: {sorted(sobrantes)}"
                        )
        except json.JSONDecodeError as e:
            problemas.append(f"R3: parametros.json no es JSON valido: {e}")
        except Exception as e:
            problemas.append(f"R3: no se pudo validar parametros.json: {e}")

    # Verificar que no haya archivos sin declarar (salvo manifest.json)
    for ruta in carpeta.rglob("*"):
        if ruta.is_file():
            ruta_relativa = str(ruta.relative_to(carpeta)).replace("\\", "/")
            if ruta_relativa != "manifest.json" and ruta_relativa not in archivos:
                problemas.append(f"R3: archivo {ruta_relativa} no declarado en manifest")

    # Verificar archivos obligatorios
    obligatorios = [
        "label_line_map.json",
        "catalogo.json",
        "parametros.json",
        "calidad.json",
        "modelo/manifest.json",
        "modelo/path_eta.onnx",
    ]

    for obligatorio in obligatorios:
        if not (carpeta / obligatorio).exists():
            problemas.append(f"R3: falta archivo obligatorio {obligatorio}")

    # Verificar recorridos/<N>.json y paradas_compartidas/<N>.json por cada línea del modelo
    ruta_modelo_manifest = carpeta / "modelo" / "manifest.json"
    if ruta_modelo_manifest.exists():
        try:
            manifest_modelo = json.loads(ruta_modelo_manifest.read_text(encoding="utf-8"))
            if isinstance(manifest_modelo, dict) and "lines" in manifest_modelo:
                lineas_modelo = set(manifest_modelo["lines"].keys())

                # Obtener líneas sin shapes (si existen)
                lineas_sin_shapes = set()
                if (
                    "reshaped_from" in manifest_modelo
                    and isinstance(manifest_modelo["reshaped_from"], dict)
                    and "lines_without_shapes" in manifest_modelo["reshaped_from"]
                ):
                    lineas_sin_shapes = set(
                        manifest_modelo["reshaped_from"]["lines_without_shapes"]
                    )

                # Verificar recorridos y paradas_compartidas para cada línea del modelo
                # (excepto las que están en lines_without_shapes)
                for linea in lineas_modelo:
                    if linea not in lineas_sin_shapes:
                        ruta_recorridos = carpeta / "recorridos" / f"{linea}.json"
                        if not ruta_recorridos.exists():
                            problemas.append(
                                f"R3: falta archivo obligatorio recorridos/{linea}.json"
                            )

                        ruta_paradas = carpeta / "paradas_compartidas" / f"{linea}.json"
                        if not ruta_paradas.exists():
                            problemas.append(
                                f"R3: falta archivo obligatorio paradas_compartidas/{linea}.json"
                            )
        except Exception:
            # Si no podemos parsear el manifest del modelo, no verificamos esto
            pass

    return problemas


def _validar_lineas(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R4 (líneas 1-199)."""
    problemas: list[str] = []

    # Validar nombres de archivos en recorridos/ y paradas_compartidas/
    for subcarpeta in ["recorridos", "paradas_compartidas"]:
        ruta = carpeta / subcarpeta
        if ruta.exists():
            for archivo in ruta.glob("*.json"):
                linea = archivo.stem
                if not re.match(r"^([1-9][0-9]?|[1-9][0-9]{2})$", linea):
                    problemas.append(f"R4: línea inválida {linea!r} en {subcarpeta}/{archivo.name}")
                elif int(linea) < 1 or int(linea) > 199:
                    problemas.append(
                        f"R4: línea {linea} fuera de rango 1-199 en {subcarpeta}/{archivo.name}"
                    )

    # Validar claves de catalogo.json
    ruta_catalogo = carpeta / "catalogo.json"
    if ruta_catalogo.exists():
        try:
            catalogo = json.loads(ruta_catalogo.read_text(encoding="utf-8"))
            if isinstance(catalogo, dict) and "lineas" in catalogo:
                for linea in catalogo["lineas"]:
                    if not re.match(r"^([1-9][0-9]?|[1-9][0-9]{2})$", linea):
                        problemas.append(f"R4: línea inválida {linea!r} en catalogo.json")
                    elif int(linea) < 1 or int(linea) > 199:
                        problemas.append(f"R4: línea {linea} fuera de rango 1-199 en catalogo.json")
        except Exception:
            pass

    # Validar claves de calidad.json
    ruta_calidad = carpeta / "calidad.json"
    if ruta_calidad.exists():
        try:
            calidad = json.loads(ruta_calidad.read_text(encoding="utf-8"))
            if isinstance(calidad, dict) and "lineas" in calidad:
                for linea in calidad["lineas"]:
                    if not re.match(r"^([1-9][0-9]?|[1-9][0-9]{2})$", linea):
                        problemas.append(f"R4: línea inválida {linea!r} en calidad.json")
                    elif int(linea) < 1 or int(linea) > 199:
                        problemas.append(f"R4: línea {linea} fuera de rango 1-199 en calidad.json")
        except Exception:
            pass

    # Validar claves de modelo/manifest.json
    ruta_modelo = carpeta / "modelo" / "manifest.json"
    if ruta_modelo.exists():
        try:
            manifest_modelo = json.loads(ruta_modelo.read_text(encoding="utf-8"))
            if isinstance(manifest_modelo, dict) and "lines" in manifest_modelo:
                for linea in manifest_modelo["lines"]:
                    if not re.match(r"^([1-9][0-9]?|[1-9][0-9]{2})$", linea):
                        problemas.append(f"R4: línea inválida {linea!r} en modelo/manifest.json")
                    elif int(linea) < 1 or int(linea) > 199:
                        problemas.append(
                            f"R4: línea {linea} fuera de rango 1-199 en modelo/manifest.json"
                        )
        except Exception:
            pass

    return problemas


def _validar_calidad(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R5 (calidad y habilitación)."""
    problemas: list[str] = []

    ruta_calidad = carpeta / "calidad.json"
    if not ruta_calidad.exists():
        return problemas

    try:
        calidad = json.loads(ruta_calidad.read_text(encoding="utf-8"))
    except Exception:
        return problemas

    if not isinstance(calidad, dict) or "lineas" not in calidad:
        return problemas

    # Cargar líneas del modelo
    ruta_modelo = carpeta / "modelo" / "manifest.json"
    lineas_modelo = set()
    if ruta_modelo.exists():
        try:
            manifest_modelo = json.loads(ruta_modelo.read_text(encoding="utf-8"))
            if isinstance(manifest_modelo, dict) and "lines" in manifest_modelo:
                lineas_modelo = set(manifest_modelo["lines"].keys())
        except Exception:
            pass

    for linea, datos in calidad["lineas"].items():
        if not isinstance(datos, dict):
            continue

        # Si está habilitada, debe estar en el modelo y tener recorridos
        if datos.get("habilitada") is True:
            if linea not in lineas_modelo:
                problemas.append(f"R5: línea {linea} habilitada pero no está en el modelo")

            ruta_recorridos = carpeta / "recorridos" / f"{linea}.json"
            if not ruta_recorridos.exists():
                problemas.append(
                    f"R5: línea {linea} habilitada pero no tiene recorridos/{linea}.json"
                )

        # La calidad solo puede ser "baja" y en línea habilitada; la nota es opcional (2026-12-17)
        if "calidad" in datos:
            if datos["calidad"] != "baja":
                problemas.append(
                    f"R5: calidad de línea {linea} debe ser 'baja', es {datos['calidad']!r}"
                )
            if not datos.get("habilitada"):
                problemas.append(
                    f"R5: calidad de línea {linea} solo puede estar en línea habilitada"
                )

    return problemas


def _validar_conteos(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R6 (conteos de líneas)."""
    import json

    problemas: list[str] = []

    if "lineas" not in manifest or "modelo" not in manifest:
        return problemas

    lineas = manifest["lineas"]
    modelo = manifest["modelo"]

    if not isinstance(lineas, dict) or not isinstance(modelo, dict):
        return problemas

    # Cargar líneas del modelo
    ruta_modelo_manifest = carpeta / "modelo" / "manifest.json"
    lineas_modelo = set()
    model_version = None
    contract_version = None

    if ruta_modelo_manifest.exists():
        try:
            manifest_modelo = json.loads(ruta_modelo_manifest.read_text(encoding="utf-8"))
            if isinstance(manifest_modelo, dict):
                if "lines" in manifest_modelo:
                    lineas_modelo = set(manifest_modelo["lines"].keys())
                if "model_version" in manifest_modelo:
                    model_version = manifest_modelo["model_version"]
                if "contract_version" in manifest_modelo:
                    contract_version = manifest_modelo["contract_version"]
        except Exception:
            pass

    # Validar lineas.total
    if "total" in lineas and len(lineas_modelo) > 0 and lineas["total"] != len(lineas_modelo):
        problemas.append(
            f"R6: lineas.total es {lineas['total']}, pero el modelo tiene "
            f"{len(lineas_modelo)} líneas"
        )

    # Validar lineas.habilitadas
    if "habilitadas" in lineas:
        ruta_calidad = carpeta / "calidad.json"
        habilitadas_real = 0
        if ruta_calidad.exists():
            try:
                calidad = json.loads(ruta_calidad.read_text(encoding="utf-8"))
                if isinstance(calidad, dict) and "lineas" in calidad:
                    habilitadas_real = sum(
                        1
                        for datos in calidad["lineas"].values()
                        if isinstance(datos, dict) and datos.get("habilitada") is True
                    )
            except Exception:
                pass

        if lineas["habilitadas"] != habilitadas_real:
            problemas.append(
                f"R6: lineas.habilitadas es {lineas['habilitadas']}, pero calidad.json tiene "
                f"{habilitadas_real} habilitadas"
            )

    # Validar modelo.lineas
    if "lineas" in modelo and len(lineas_modelo) > 0 and modelo["lineas"] != len(lineas_modelo):
        problemas.append(
            f"R6: modelo.lineas es {modelo['lineas']}, pero el modelo tiene "
            f"{len(lineas_modelo)} líneas"
        )

    # Validar modelo.version
    if "version" in modelo and model_version is not None and modelo["version"] != model_version:
        problemas.append(
            f"R6: modelo.version es {modelo['version']!r}, pero modelo/manifest.json "
            f"tiene {model_version!r}"
        )

    # Validar modelo.contrato
    if (
        "contrato" in modelo
        and contract_version is not None
        and modelo["contrato"] != contract_version
    ):
        problemas.append(
            f"R6: modelo.contrato es {modelo['contrato']!r}, pero modelo/manifest.json "
            f"tiene {contract_version!r}"
        )

    return problemas


def _validar_recorridos(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R7 (recorridos = modelo): cada `recorridos/<N>.json` contra el modelo."""
    problemas: list[str] = []
    ruta_modelo_manifest = carpeta / "modelo" / "manifest.json"
    if not ruta_modelo_manifest.exists():
        return problemas
    try:
        manifest_modelo = json.loads(ruta_modelo_manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return problemas
    if not isinstance(manifest_modelo, dict) or "lines" not in manifest_modelo:
        return problemas

    lineas_modelo = manifest_modelo["lines"]
    n_shapes_modelo = manifest_modelo.get("n_shapes")
    n_cells_modelo = manifest_modelo.get("n_cells")
    stops_feature = manifest_modelo.get("stops_feature", False)
    lineas_sin_shapes = set()
    reshaped = manifest_modelo.get("reshaped_from")
    if isinstance(reshaped, dict):
        lineas_sin_shapes = set(reshaped.get("lines_without_shapes", []))

    total_shapes = 0
    total_cells = 0
    ids_vistos: dict[str, str] = {}

    for linea in lineas_modelo:
        if linea in lineas_sin_shapes:
            continue
        ruta = carpeta / "recorridos" / f"{linea}.json"
        if not ruta.exists():
            continue
        try:
            recorridos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            problemas.append(f"R7: no se pudo leer recorridos/{linea}.json: {e}")
            continue
        if not isinstance(recorridos, dict):
            problemas.append(f"R7: recorridos/{linea}.json debe ser un objeto JSON")
            continue
        if recorridos.get("line") != linea:
            problems_value = recorridos.get("line")
            problemas.append(
                f"R7: línea {linea} - `line` es {problems_value!r}, esperaba {linea!r}"
            )
        shapes = recorridos.get("shapes")
        if not isinstance(shapes, list):
            problemas.append(
                f"R7: línea {linea} - falta el campo obligatorio `shapes` o no es una lista"
            )
            continue
        for shape in shapes:
            if not isinstance(shape, dict):
                problemas.append(f"R7: línea {linea} - cada shape debe ser un objeto JSON")
                continue
            total_shapes += 1
            problemas_shape, n_cells_shape = _validar_shape(linea, shape, stops_feature, ids_vistos)
            total_cells += n_cells_shape
            problemas.extend(problemas_shape)

    problemas.extend(
        _validar_conteos_globales(total_shapes, total_cells, n_shapes_modelo, n_cells_modelo)
    )
    return problemas


def _validar_shape(
    linea: str,
    shape: dict[str, Any],
    stops_feature: bool,
    ids_vistos: dict[str, str],
) -> tuple[list[str], int]:
    """Valida un shape de `recorridos/<N>.json`.

    Devuelve `(problemas, n_cells_valido)`: `n_cells_valido` es el `n_cells` del shape si
    `n_cells == len(cells) / 2` y `cells` es una lista; si no, 0 (no se suma al total del paquete).
    """
    problemas: list[str] = []
    for campo in (
        "id",
        "name",
        "short_name",
        "length_m",
        "points",
        "n_cells",
        "cells",
        "stops",
    ):
        if campo not in shape:
            problemas.append(f"R7: línea {linea} - falta el campo obligatorio `{campo}` en shape")
    shape_id = shape.get("id")
    nombre = f"shape {shape_id!r}" if isinstance(shape_id, str) else "shape sin id"

    points = shape.get("points")
    if not isinstance(points, list):
        problemas.append(f"R7: línea {linea} - {nombre} - `points` debe ser una lista")
        return problemas, 0
    if len(points) % 2 != 0:
        problemas.append(
            f"R7: línea {linea} - {nombre} - `points` debe tener largo par, tiene {len(points)}"
        )
        return problemas, 0
    if len(points) < 4:
        problemas.append(
            f"R7: línea {linea} - {nombre} - `points` debe tener al menos 2 puntos, "
            f"tiene {len(points) // 2}"
        )
        return problemas, 0
    pts = [(points[i], points[i + 1]) for i in range(0, len(points), 2)]

    # `cells` contra `celdas_de_recorrido(pts)` (tolerancia 2e-5)
    cells = shape.get("cells")
    if isinstance(cells, list):
        esperadas = celdas_de_recorrido(pts)
        if len(cells) != len(esperadas):
            problemas.append(
                f"R7: línea {linea} - {nombre} - `cells` tiene largo {len(cells)}, "
                f"esperaba {len(esperadas)}"
            )
        else:
            for i, (c, e) in enumerate(zip(cells, esperadas, strict=False)):
                if not isinstance(c, int | float):
                    problemas.append(
                        f"R7: línea {linea} - {nombre} - `cells[{i}]` debe ser un número"
                    )
                elif abs(c - e) > 2e-5:
                    problemas.append(
                        f"R7: línea {linea} - {nombre} - `cells[{i}]` es {c}, "
                        f"esperaba {e} (tolerancia 2e-5)"
                    )

    # `n_cells` = len(cells) / 2
    n_cells = shape.get("n_cells")
    n_cells_valido = 0
    if isinstance(cells, list) and isinstance(n_cells, int):
        if n_cells != len(cells) // 2:
            problemas.append(
                f"R7: línea {linea} - {nombre} - `n_cells` es {n_cells}, esperaba {len(cells) // 2}"
            )
        else:
            n_cells_valido = n_cells

    # `length_m` contra `ShapeGeo(pts).length_m` (tolerancia 2 m)
    length_m = shape.get("length_m")
    if isinstance(length_m, int | float):
        esperado_length = ShapeGeo(pts).length_m
        if abs(length_m - esperado_length) > 2.0:
            problemas.append(
                f"R7: línea {linea} - {nombre} - `length_m` es {length_m}, "
                f"esperaba ~{esperado_length:.1f} (tolerancia 2 m)"
            )

    # `stops_m` contra `project_stops(pts, paradas)` si el modelo tiene `stops_feature`
    if stops_feature:
        paradas = [
            {"lat": s["lat"], "lng": s["lon"]}
            for s in shape.get("stops", [])
            if isinstance(s, dict) and "lat" in s and "lon" in s
        ]
        if paradas:
            esperadas_m = project_stops(pts, paradas)
            stops_m = shape.get("stops_m")
            if not isinstance(stops_m, list):
                problemas.append(
                    f"R7: línea {linea} - {nombre} - falta `stops_m` o no es una lista "
                    "(requerido cuando stops_feature=true)"
                )
            elif len(stops_m) != len(esperadas_m):
                problemas.append(
                    f"R7: línea {linea} - {nombre} - `stops_m` tiene largo {len(stops_m)}, "
                    f"esperaba {len(esperadas_m)}"
                )
            else:
                for i, (sm, em) in enumerate(zip(stops_m, esperadas_m, strict=False)):
                    if not isinstance(sm, int | float):
                        problemas.append(
                            f"R7: línea {linea} - {nombre} - `stops_m[{i}]` debe ser un número"
                        )
                    elif abs(sm - em) > 2.0:
                        problemas.append(
                            f"R7: línea {linea} - {nombre} - `stops_m[{i}]` es {sm}, "
                            f"esperaba {em} (tolerancia 2 m)"
                        )

    # Ids únicos en todo el paquete
    if isinstance(shape_id, str):
        if shape_id in ids_vistos:
            problemas.append(f"R7: shape id {shape_id!r} repetido (ya visto en otra línea)")
        else:
            ids_vistos[shape_id] = linea
    return problemas, n_cells_valido


def _validar_conteos_globales(
    total_shapes: int,
    total_cells: int,
    n_shapes_modelo: Any,
    n_cells_modelo: Any,
) -> list[str]:
    """Valida que la suma de shapes y de n_cells del paquete cierre con el modelo."""
    problemas: list[str] = []
    if isinstance(n_shapes_modelo, int) and total_shapes != n_shapes_modelo:
        problemas.append(
            f"R7: suma de shapes del paquete es {total_shapes}, "
            f"pero modelo/manifest.json tiene n_shapes={n_shapes_modelo}"
        )
    if isinstance(n_cells_modelo, int) and total_cells != n_cells_modelo:
        problemas.append(
            f"R7: suma de n_cells del paquete es {total_cells}, "
            f"pero modelo/manifest.json tiene n_cells={n_cells_modelo}"
        )
    return problemas


def _validar_catalogo(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R8 (catalogo.json: colores, agencias, nombres cortos, líneas)."""
    problemas: list[str] = []
    ruta_catalogo = carpeta / "catalogo.json"
    if not ruta_catalogo.exists():
        return problemas

    try:
        catalogo = json.loads(ruta_catalogo.read_text(encoding="utf-8"))
    except Exception:
        return problemas

    if not isinstance(catalogo, dict) or "lineas" not in catalogo:
        return problemas

    # Obtener las líneas que tienen recorridos
    lineas_recorridos = set()
    ruta_recorridos = carpeta / "recorridos"
    if ruta_recorridos.exists():
        for archivo in ruta_recorridos.glob("*.json"):
            lineas_recorridos.add(archivo.stem)

    lineas_catalogo = catalogo["lineas"]
    if not isinstance(lineas_catalogo, dict):
        return problemas

    # Las líneas del catálogo deben ser exactamente las que tienen recorridos
    for linea in lineas_catalogo:
        if linea not in lineas_recorridos:
            problemas.append(
                f"R8: línea {linea} del catalogo.json no tiene recorridos/{linea}.json"
            )

    for linea in lineas_recorridos:
        if linea not in lineas_catalogo:
            problemas.append(f"R8: línea {linea} tiene recorridos pero no figura en catalogo.json")

    # Validar cada línea del catálogo
    for linea, datos in lineas_catalogo.items():
        if not isinstance(datos, dict):
            problemas.append(f"R8: línea {linea} del catalogo.json debe ser un objeto")
            continue

        # color: string con formato hexadecimal de 6 dígitos
        if "color" not in datos:
            problemas.append(f"R8: línea {linea} del catalogo.json falta campo `color`")
        else:
            color = datos["color"]
            if not isinstance(color, str):
                problemas.append(
                    f"R8: línea {linea} del catalogo.json - `color` debe ser string, "
                    f"es {type(color).__name__}"
                )
            elif not re.match(r"^[0-9a-f]{6}$", color):
                problemas.append(
                    f"R8: línea {linea} del catalogo.json - `color` debe tener formato "
                    f"hexadecimal de 6 dígitos, es {color!r}"
                )

        # agencias: lista de strings
        if "agencias" not in datos:
            problemas.append(f"R8: línea {linea} del catalogo.json falta campo `agencias`")
        else:
            agencias = datos["agencias"]
            if not isinstance(agencias, list):
                problemas.append(
                    f"R8: línea {linea} del catalogo.json - `agencias` debe ser lista, "
                    f"es {type(agencias).__name__}"
                )
            else:
                for i, agencia in enumerate(agencias):
                    if not isinstance(agencia, str):
                        problemas.append(
                            f"R8: línea {linea} del catalogo.json - `agencias[{i}]` debe ser "
                            f"string, es {type(agencia).__name__}"
                        )

        # nombres_cortos: lista de strings
        if "nombres_cortos" not in datos:
            problemas.append(f"R8: línea {linea} del catalogo.json falta campo `nombres_cortos`")
        else:
            nombres = datos["nombres_cortos"]
            if not isinstance(nombres, list):
                problemas.append(
                    f"R8: línea {linea} del catalogo.json - `nombres_cortos` debe ser lista, "
                    f"es {type(nombres).__name__}"
                )
            else:
                for i, nombre in enumerate(nombres):
                    if not isinstance(nombre, str):
                        problemas.append(
                            f"R8: línea {linea} del catalogo.json - `nombres_cortos[{i}]` "
                            f"debe ser string, es {type(nombre).__name__}"
                        )

    return problemas


def _validar_label_line_map(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R9 (label_line_map.json: version, vigencias, líneas)."""
    problemas: list[str] = []
    ruta_map = carpeta / "label_line_map.json"
    if not ruta_map.exists():
        return problemas

    try:
        mapa = json.loads(ruta_map.read_text(encoding="utf-8"))
    except Exception:
        return problemas

    if not isinstance(mapa, dict):
        return problemas

    # Validar version
    if "version" not in mapa:
        problemas.append("R9: label_line_map.json falta campo `version`")
    else:
        version = mapa["version"]
        if not isinstance(version, int):
            problemas.append(
                f"R9: label_line_map.json - `version` debe ser entero, es {type(version).__name__}"
            )
        elif version != 3:
            problemas.append(f"R9: label_line_map.json - `version` debe ser 3, es {version}")

    if "lines" not in mapa:
        return problemas

    lines = mapa["lines"]
    if not isinstance(lines, dict):
        return problemas

    # Obtener las líneas que tienen recorridos
    lineas_recorridos = set()
    ruta_recorridos = carpeta / "recorridos"
    if ruta_recorridos.exists():
        for archivo in ruta_recorridos.glob("*.json"):
            lineas_recorridos.add(archivo.stem)

    # Toda línea con recorridos debe estar en el mapa
    for linea in lineas_recorridos:
        if linea not in lines:
            problemas.append(
                f"R9: línea {linea} tiene recorridos pero no figura en label_line_map.json"
            )

    # Validar que las vigencias no se solapen para cada sufijo
    # Agrupar todas las vigencias por sufijo
    vigencias_por_sufijo: dict[str, list[tuple[str, str | None]]] = {}

    for datos in lines.values():
        if not isinstance(datos, dict) or "suffixes" not in datos:
            continue

        suffixes = datos["suffixes"]
        if not isinstance(suffixes, list):
            continue

        for suffix_entry in suffixes:
            if not isinstance(suffix_entry, dict) or "suffix" not in suffix_entry:
                continue

            sufijo = suffix_entry["suffix"]
            if "from" not in suffix_entry or "to" not in suffix_entry:
                continue

            fecha_desde = suffix_entry["from"]
            fecha_hasta = suffix_entry["to"]

            if not isinstance(fecha_desde, str):
                continue

            if fecha_hasta is not None and not isinstance(fecha_hasta, str):
                continue

            if sufijo not in vigencias_por_sufijo:
                vigencias_por_sufijo[sufijo] = []

            vigencias_por_sufijo[sufijo].append((fecha_desde, fecha_hasta))

    # Para cada sufijo, verificar que no haya solapamientos
    for sufijo, vigencias in vigencias_por_sufijo.items():
        if len(vigencias) < 2:
            continue

        # Ordenar las vigencias por fecha desde
        vigencias_ordenadas = sorted(vigencias, key=lambda v: v[0])

        # Verificar solapamientos consecutivos
        for i in range(len(vigencias_ordenadas) - 1):
            _, fecha_fin_actual = vigencias_ordenadas[i]
            fecha_inicio_siguiente, _ = vigencias_ordenadas[i + 1]

            # Si fecha_fin_actual es None, es abierto hacia adelante
            if fecha_fin_actual is None:
                problemas.append(
                    f"R9: sufijo {sufijo!r} - vigencia abierta se solapa con vigencia "
                    f"[.., {fecha_inicio_siguiente}]"
                )
                break

            # Las fechas son inclusivas, así que si fecha_fin_actual ==
            # fecha_inicio_siguiente, hay solapamiento
            if fecha_fin_actual >= fecha_inicio_siguiente:
                problemas.append(
                    f"R9: sufijo {sufijo!r} - vigencias solapan: "
                    f"[{vigencias_ordenadas[i][0]}, {fecha_fin_actual}] y "
                    f"[{fecha_inicio_siguiente}, {vigencias_ordenadas[i + 1][1]}]"
                )
                break

    return problemas


def _validar_paradas_compartidas(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R10 (paradas_compartidas/: todas las líneas referidas tienen recorridos)."""
    problemas: list[str] = []
    ruta_paradas_dir = carpeta / "paradas_compartidas"

    if not ruta_paradas_dir.exists():
        return problemas

    # Obtener las líneas que tienen recorridos
    lineas_recorridos = set()
    ruta_recorridos = carpeta / "recorridos"
    if ruta_recorridos.exists():
        for archivo in ruta_recorridos.glob("*.json"):
            lineas_recorridos.add(archivo.stem)

    # Revisar cada archivo de paradas_compartidas
    for archivo_paradas in ruta_paradas_dir.glob("*.json"):
        try:
            paradas = json.loads(archivo_paradas.read_text(encoding="utf-8"))
        except Exception:
            continue

        if not isinstance(paradas, dict):
            continue

        # Revisar todas las referencias de líneas
        for id_parada, referencias in paradas.items():
            if not isinstance(referencias, list):
                continue

            for ref in referencias:
                if not isinstance(ref, dict) or "line" not in ref:
                    continue

                linea_ref = ref["line"]
                if not isinstance(linea_ref, str):
                    continue

                if linea_ref not in lineas_recorridos:
                    problemas.append(
                        f"R10: paradas_compartidas/{archivo_paradas.name} - parada {id_parada!r} "
                        f"referencia línea {linea_ref!r} que no tiene recorridos"
                    )

    return problemas


def _validar_parametros(manifest: dict[str, Any], carpeta: Path) -> list[str]:
    """Valida R11 (parametros.json: campos obligatorios y numéricos)."""
    problemas: list[str] = []
    ruta_parametros = carpeta / "parametros.json"

    if not ruta_parametros.exists():
        return problemas

    try:
        parametros = json.loads(ruta_parametros.read_text(encoding="utf-8"))
    except Exception:
        return problemas

    if not isinstance(parametros, dict):
        return problemas

    # Esquema esperado: {seccion: {campo: tipo}}
    esquema = {
        "punto_usuario": {
            "tol_m": (int, float),
            "margin_m": (int, float),
            "stop_max_perp_m": (int, float),
            "stop_fallback_perp_m": (int, float),
        },
        "eta": {
            "ts_offset_s": (int, float),
            "min_rem_m": (int, float),
            "terminal_zone_m": (int, float),
            "stopped_mps": (int, float),
        },
        "ping": {
            "max_ping_age_s": (int, float),
        },
    }

    # Validar cada sección y campo
    for seccion, campos in esquema.items():
        if seccion not in parametros:
            problemas.append(f"R11: parametros.json falta sección obligatoria `{seccion}`")
            continue

        datos_seccion = parametros[seccion]
        if not isinstance(datos_seccion, dict):
            problemas.append(f"R11: parametros.json - `{seccion}` debe ser un objeto")
            continue

        for campo, tipos_validos in campos.items():
            if campo not in datos_seccion:
                problemas.append(
                    f"R11: parametros.json - falta campo obligatorio `{seccion}.{campo}`"
                )
                continue

            valor = datos_seccion[campo]
            if not isinstance(valor, tipos_validos):
                problemas.append(
                    f"R11: parametros.json - `{seccion}.{campo}` debe ser numérico, "
                    f"es {type(valor).__name__}"
                )

    return problemas


def validar(carpeta: Path | str) -> list[str]:
    """Valida un paquete de datos y devuelve la lista de problemas encontrados.

    Args:
        carpeta: Ruta a la carpeta del paquete (o string).

    Returns:
        Lista de problemas encontrados. Vacía si el paquete es válido.
        Cada problema empieza con el código de la regla (R1, R2, ...).
    """
    carpeta = Path(carpeta)

    # Si la carpeta no existe, devolver problema de R1
    if not carpeta.exists():
        return ["R1: la carpeta del paquete no existe"]

    problemas, manifest = _validar_manifest(carpeta)

    # Si R1 falló, no podemos seguir
    if manifest is None:
        return problemas

    # Validar las otras reglas
    problemas.extend(_validar_contratos(manifest, carpeta))
    problemas.extend(_validar_archivos(manifest, carpeta))
    problemas.extend(_validar_lineas(manifest, carpeta))
    problemas.extend(_validar_calidad(manifest, carpeta))
    problemas.extend(_validar_conteos(manifest, carpeta))
    problemas.extend(_validar_recorridos(manifest, carpeta))
    problemas.extend(_validar_catalogo(manifest, carpeta))
    problemas.extend(_validar_label_line_map(manifest, carpeta))
    problemas.extend(_validar_paradas_compartidas(manifest, carpeta))
    problemas.extend(_validar_parametros(manifest, carpeta))

    return problemas


# Al final: `armado` y `publicar` importan `validar` de este módulo.
from red.paquete.armado import ErrorArmado as ErrorArmado  # noqa: E402
from red.paquete.armado import armar as armar  # noqa: E402
from red.paquete.publicar import ErrorPublicacion as ErrorPublicacion  # noqa: E402
from red.paquete.publicar import publicar as publicar  # noqa: E402
from red.paquete.rearmado import rearmar as rearmar  # noqa: E402
