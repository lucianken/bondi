"""Falla si el paquete `red` importa algo que no sea librería estándar, `red` mismo
o una dependencia declarada en `[project].dependencies` de pyproject.toml.

Uso: python tools/chequeo_imports.py [paquete] [pyproject]
"""

import ast
import re
import sys
import tomllib
from pathlib import Path

PAQUETE = "red"


def _nombre_de_import(distribucion: str, alias: dict[str, str]) -> str:
    normalizado = re.sub(r"[-_.]+", "-", distribucion).lower()
    if normalizado in alias:
        return alias[normalizado]
    return normalizado.replace("-", "_")


def dependencias_declaradas(pyproject: Path) -> set[str]:
    """Nombres con que se importan las dependencias de ejecución declaradas."""
    datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    alias_crudo = datos.get("tool", {}).get("chequeo-imports", {}).get("alias", {})
    alias = {re.sub(r"[-_.]+", "-", k).lower(): v for k, v in alias_crudo.items()}
    nombres = set()
    for requisito in datos.get("project", {}).get("dependencies", []):
        coincidencia = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requisito)
        if coincidencia:
            nombres.add(_nombre_de_import(coincidencia.group(1), alias))
    return nombres


def imports_externos(paquete_dir: Path, pyproject: Path) -> list[str]:
    """Una línea por import no permitido: archivo, línea y módulo."""
    permitidos = set(sys.stdlib_module_names) | {PAQUETE} | dependencias_declaradas(pyproject)
    infracciones = []
    for archivo in sorted(paquete_dir.rglob("*.py")):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                modulos = [alias.name for alias in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
                modulos = [nodo.module]
            else:
                continue
            for modulo in modulos:
                raiz = modulo.split(".")[0]
                if raiz not in permitidos:
                    infracciones.append(f"{archivo}:{nodo.lineno}: importa {modulo}, no declarado")
    return infracciones


def main(argv: list[str]) -> int:
    aqui = Path(__file__).resolve().parent.parent
    paquete_dir = Path(argv[1]) if len(argv) > 1 else aqui / PAQUETE
    pyproject = Path(argv[2]) if len(argv) > 2 else aqui / "pyproject.toml"
    infracciones = imports_externos(paquete_dir, pyproject)
    if infracciones:
        print("\n".join(infracciones), file=sys.stderr)
        print(
            "Declarar la dependencia en [project].dependencies o quitar el import.",
            file=sys.stderr,
        )
        return 1
    print("Imports de red: solo librería estándar, red y dependencias declaradas.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
