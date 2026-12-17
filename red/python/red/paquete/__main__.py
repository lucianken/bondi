"""CLI para el subpaquete `red.paquete`.

Subcomandos:
  - validar: valida un paquete y devuelve 0 si es válido, 1 si tiene problemas
  - armar: arma un paquete desde las fuentes; 0 si lo logra, 1 si falla
  - publicar: copia un paquete armado a un destino local; 0 si lo logra, 1 si falla
  - rearmar: paquete nuevo con los mismos pesos; 0 (también «nada que armar»), 1 si falla
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from red.paquete import ErrorArmado, ErrorPublicacion, armar, publicar, rearmar, validar


def _numero(texto: str) -> int | float:
    """Convierte `texto` a entero si lo es, o a float."""
    try:
        return int(texto)
    except ValueError:
        return float(texto)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la CLI.

    Args:
        argv: argumentos de la línea de comandos (sin el nombre del script).

    Returns:
        0 si todo está bien, 1 si hay problemas de validación o de armado, 2 si argparse falla.
    """
    parser = argparse.ArgumentParser(
        prog="python -m red.paquete",
        description="Herramientas para el paquete de datos",
    )
    subparsers = parser.add_subparsers(dest="comando", help="Comando a ejecutar")

    # Subcomando `validar`
    parser_validar = subparsers.add_parser("validar", help="Valida un paquete")
    parser_validar.add_argument("carpeta", help="Ruta a la carpeta del paquete")

    # Subcomando `armar`
    parser_armar = subparsers.add_parser("armar", help="Arma un paquete desde las fuentes")
    for opcion in (
        "--export",
        "--line-shapes",
        "--paradas",
        "--label-map",
        "--calidad",
        "--salida",
    ):
        parser_armar.add_argument(opcion, required=True, type=Path)
    parser_armar.add_argument(
        "--paquete", help="Identificador AAAAMMDD-NN (por defecto, el próximo)"
    )
    parser_armar.add_argument("--checkpoint", type=Path, help="Checkpoint .pt (solo su sha256)")
    parser_armar.add_argument("--fecha-agencias", help="Fecha AAAA-MM-DD (por defecto, hoy en BA)")
    parser_armar.add_argument("--ts-offset-s", type=_numero, default=30)
    parser_armar.add_argument("--max-ping-age-s", type=_numero, default=600)

    # Subcomando `rearmar`
    parser_rearmar = subparsers.add_parser(
        "rearmar", help="Arma un paquete nuevo con los mismos pesos y recorridos nuevos"
    )
    for opcion in ("--base", "--line-shapes", "--paradas", "--salida"):
        parser_rearmar.add_argument(opcion, required=True, type=Path)
    parser_rearmar.add_argument(
        "--calidad", type=Path, help="Fuente de calidad (por defecto, la del base)"
    )
    parser_rearmar.add_argument(
        "--label-map", type=Path, help="LABEL_LINE_MAP (por defecto, el del base)"
    )
    parser_rearmar.add_argument(
        "--paquete", help="Identificador AAAAMMDD-NN (por defecto, el próximo)"
    )
    parser_rearmar.add_argument(
        "--fecha-agencias", help="Fecha AAAA-MM-DD (por defecto, hoy en BA)"
    )

    # Subcomando `publicar`
    parser_publicar = subparsers.add_parser("publicar", help="Publica un paquete armado")
    parser_publicar.add_argument("carpeta", type=Path, help="Carpeta del paquete armado")
    parser_publicar.add_argument("--destino", required=True, type=Path, help="Carpeta base")

    args = parser.parse_args(argv)

    if args.comando is None:
        parser.error("se requiere un subcomando")

    if args.comando == "armar":
        try:
            ruta = armar(
                export=args.export,
                line_shapes=args.line_shapes,
                paradas=args.paradas,
                label_map=args.label_map,
                calidad=args.calidad,
                salida=args.salida,
                paquete=args.paquete,
                fecha_agencias=args.fecha_agencias,
                checkpoint=args.checkpoint,
                ts_offset_s=args.ts_offset_s,
                max_ping_age_s=args.max_ping_age_s,
            )
        except ErrorArmado as error:
            print(error, file=sys.stderr)
            return 1
        print(ruta)
        return 0

    if args.comando == "rearmar":
        try:
            ruta = rearmar(
                base=args.base,
                line_shapes=args.line_shapes,
                paradas=args.paradas,
                salida=args.salida,
                calidad=args.calidad,
                label_map=args.label_map,
                paquete=args.paquete,
                fecha_agencias=args.fecha_agencias,
            )
        except ErrorArmado as error:
            print(error, file=sys.stderr)
            return 1
        print("nada que armar" if ruta is None else ruta)
        return 0

    if args.comando == "publicar":
        try:
            ruta = publicar(args.carpeta, args.destino)
        except ErrorPublicacion as error:
            print(error, file=sys.stderr)
            return 1
        print(ruta)
        return 0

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
