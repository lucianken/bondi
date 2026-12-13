"""Subpaquete `red.paquete`: armado, validación y publicación del paquete de datos.

El validador (`validar(carpeta)`) corre las reglas del contrato `docs/contratos/paquete.md` sobre
la carpeta de un paquete y devuelve la lista de problemas encontrados (vacía si el paquete es válido).
Cada problema empieza con el código de la regla (R1, R2, ...).

Por ahora solo R1: validación del `manifest.json`. Las reglas R2-R11 se agregan en subtareas
siguientes como funciones propias que appendean a la misma lista.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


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
                    f"R1: `paquete` ({paquete!r}) no coincide con el nombre de la carpeta ({carpeta.name!r})"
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
    
    # Validar campo `modelo`: objeto con version, contrato y lineas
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
    
    return problemas, manifest if not problemas else None


def validar(carpeta: Path | str) -> list[str]:
    """Valida un paquete de datos y devuelve la lista de problemas encontrados.
    
    Args:
        carpeta: Ruta a la carpeta del paquete (o string).
    
    Returns:
        Lista de problemas encontrados. Vacía si el paquete es válido.
        Cada problema empieza con el código de la regla (R1, R2, ...).
    
    Por ahora solo valida R1 (manifest.json). Las reglas R2-R11 se agregan en
    subtareas siguientes.
    """
    carpeta = Path(carpeta)
    
    # Si la carpeta no existe, devolver problema de R1
    if not carpeta.exists():
        return ["R1: la carpeta del paquete no existe"]
    
    problemas, manifest = _validar_manifest(carpeta)
    
    # Por ahora solo R1. Las reglas siguientes se agregan acá:
    # problemas.extend(_validar_contratos(manifest))
    # problemas.extend(_validar_archivos(manifest))
    # ... etc
    
    return problemas