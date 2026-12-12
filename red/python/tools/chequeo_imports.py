"""Falla si el paquete `red` importa algo que no sea librería estándar, `red` mismo
o una dependencia declarada en pyproject.toml.

- `[project].dependencies` (base): se pueden importar en cualquier lugar.
- `[project.optional-dependencies]` salvo `dev` (extras): solo con import diferido, dentro de
  una función, para que `red` instalado sin extras siga importando (el servicio de
  identificación de recorrido instala solo la base).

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


def _nombres(requisitos: list[str], alias: dict[str, str]) -> set[str]:
    nombres = set()
    for requisito in requisitos:
        coincidencia = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requisito)
        if coincidencia:
            nombres.add(_nombre_de_import(coincidencia.group(1), alias))
    return nombres


def dependencias_declaradas(pyproject: Path) -> tuple[set[str], set[str]]:
    """Nombres con que se importan las dependencias declaradas: (base, extras salvo `dev`)."""
    datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    alias_crudo = datos.get("tool", {}).get("chequeo-imports", {}).get("alias", {})
    alias = {re.sub(r"[-_.]+", "-", k).lower(): v for k, v in alias_crudo.items()}
    proyecto = datos.get("project", {})
    base = _nombres(proyecto.get("dependencies", []), alias)
    extras = set()
    for nombre, requisitos in proyecto.get("optional-dependencies", {}).items():
        if nombre != "dev":
            extras |= _nombres(requisitos, alias)
    return base, extras - base


def _imports(arbol: ast.AST, en_funcion: bool = False):
    """(nodo, módulos, en_funcion) por cada import absoluto; en_funcion: dentro de una función."""
    for nodo in ast.iter_child_nodes(arbol):
        if isinstance(nodo, ast.Import):
            yield nodo, [alias.name for alias in nodo.names], en_funcion
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            yield nodo, [nodo.module], en_funcion
        funcion = isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef)
        yield from _imports(nodo, en_funcion or funcion)


def imports_externos(paquete_dir: Path, pyproject: Path) -> list[str]:
    """Una línea por import no permitido: archivo, línea y módulo."""
    base, extras = dependencias_declaradas(pyproject)
    permitidos = set(sys.stdlib_module_names) | {PAQUETE} | base
    infracciones = []
    for archivo in sorted(paquete_dir.rglob("*.py")):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for nodo, modulos, en_funcion in _imports(arbol):
            for modulo in modulos:
                raiz = modulo.split(".")[0]
                if raiz in permitidos:
                    continue
                if raiz in extras:
                    if not en_funcion:
                        infracciones.append(
                            f"{archivo}:{nodo.lineno}: importa {modulo} (extra) a nivel de módulo;"
                            " diferirlo dentro de una función"
                        )
                    continue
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
            "Declarar la dependencia (base o extra, con import diferido) o quitar el import.",
            file=sys.stderr,
        )
        return 1
    print(
        "Imports de red: solo librería estándar, red y dependencias declaradas (extras diferidos)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
