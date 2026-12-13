"""CLI para el subpaquete `red.paquete`.

Subcomandos:
  - validar: valida un paquete y devuelve 0 si es válido, 1 si tiene problemas
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from red.paquete import validar


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la CLI.

    Args:
        argv: argumentos de la línea de comandos (sin el nombre del script).

    Returns:
        0 si todo está bien, 1 si hay problemas de validación, 2 si argparse falla.
    """
    parser = argparse.ArgumentParser(
        prog="python -m red.paquete",
        description="Herramientas para el paquete de datos",
    )
    subparsers = parser.add_subparsers(dest="comando", help="Comando a ejecutar")

    # Subcomando `validar`
    parser_validar = subparsers.add_parser("validar", help="Valida un paquete")
    parser_validar.add_argument("carpeta", help="Ruta a la carpeta del paquete")

    args = parser.parse_args(argv)

    if args.comando is None:
        parser.error("se requiere un subcomando")

    if args.comando == "validar":
        carpeta = args.carpeta
        problemas = validar(carpeta)

        if problemas:
            for problema in problemas:
                print(problema)
            return 1

        carpeta_path = Path(carpeta)
        print(f"paquete válido: {carpeta_path.name}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
