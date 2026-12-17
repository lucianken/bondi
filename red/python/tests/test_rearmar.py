"""Tests de `red.paquete.rearmar` y del subcomando `rearmar` (F1.8).

El paquete P1 sale de `armar` sobre las fuentes sintéticas de la fixture `fuentes` (conftest.py).
Después se cambian los recorridos (un desvío en la línea 28, o la línea 39 sin dibujo) y `rearmar`
arma P2 desde P1. Los valores esperados salen de las definiciones de `celdas_de_recorrido`,
`ShapeGeo` y `project_stops`, no de la salida del propio `rearmar`.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from red.geometria import ShapeGeo, celdas_de_recorrido
from red.paquete import ErrorArmado, armar, rearmar, validar
from red.paquete.__main__ import main
from red.stops import project_stops

AHORA = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
CAMPOS_DE_GEOMETRIA = ("points", "cells", "n_cells", "stops_m")


def _json(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _guardar(ruta: Path, datos: Any) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _rearmar(fuentes: dict, base: Path, **kwargs: Any) -> Path | None:
    return rearmar(
        base=base,
        line_shapes=fuentes["line_shapes"],
        paradas=fuentes["paradas"],
        salida=fuentes["salida"],
        ahora=AHORA,
        **kwargs,
    )


def _argv_rearmar(fuentes: dict, base: Path) -> list[str]:
    return [
        "rearmar",
        "--base",
        str(base),
        "--line-shapes",
        str(fuentes["line_shapes"]),
        "--paradas",
        str(fuentes["paradas"]),
        "--salida",
        str(fuentes["salida"]),
    ]


def _desviar_28(fuentes: dict) -> None:
    """Desvía el ramal de ida de la 28: mueve un punto y agrega una parada sobre el recorrido."""
    ruta = fuentes["line_shapes"] / "28.json"
    datos = _json(ruta)
    ida = datos["ramales"][0]
    ida["points"][3][0] += 0.0001
    ida["stops"].append(
        {
            "id": "28-ida-nueva",
            "name": "Parada nueva",
            "lat": ida["points"][6][0],
            "lng": ida["points"][6][1],
        }
    )
    _guardar(ruta, datos)


def _quitar_39(fuentes: dict) -> None:
    """Quita el dibujo de la 39 y la referencia a la 39 en las paradas compartidas de la 28."""
    (fuentes["line_shapes"] / "39.json").unlink()
    _guardar(fuentes["paradas"] / "28.json", {"parada-28": []})


def _habilitar_39(fuentes: dict) -> None:
    """Calidad nueva (fuente) que habilita la 39 además de la 28."""
    lineas = {"28": {"habilitada": True}, "39": {"habilitada": True}}
    _guardar(fuentes["calidad"], {"lineas": lineas})


@pytest.fixture
def p1(fuentes: dict) -> Path:
    """El paquete base: armado desde las fuentes sin cambios."""
    return armar(**fuentes)


# --- Paquete nuevo a partir de un desvío --------------------------------------------------------


def test_desvio_produce_paquete_valido(fuentes: dict, p1: Path) -> None:
    _desviar_28(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    assert validar(p2) == []


def test_onnx_tiene_el_mismo_sha256_que_el_base(fuentes: dict, p1: Path) -> None:
    _desviar_28(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    assert _sha256(p2 / "modelo" / "path_eta.onnx") == _sha256(p1 / "modelo" / "path_eta.onnx")


def test_solo_cambia_el_archivo_de_la_linea_desviada(fuentes: dict, p1: Path) -> None:
    _desviar_28(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    assert (p2 / "recorridos" / "28.json").read_bytes() != (
        p1 / "recorridos" / "28.json"
    ).read_bytes()
    assert (p2 / "recorridos" / "39.json").read_bytes() == (
        p1 / "recorridos" / "39.json"
    ).read_bytes()
    assert (p2 / "paradas_compartidas" / "39.json").read_bytes() == (
        p1 / "paradas_compartidas" / "39.json"
    ).read_bytes()


def test_geometria_sale_de_las_definiciones(fuentes: dict, p1: Path) -> None:
    _desviar_28(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    for linea in ("28", "39"):
        dibujo = _json(fuentes["line_shapes"] / f"{linea}.json")
        shapes = _json(p2 / "recorridos" / f"{linea}.json")["shapes"]
        for ramal, shape in zip(dibujo["ramales"], shapes, strict=True):
            pts = [tuple(par) for par in ramal["points"]]
            paradas = [{"lat": s["lat"], "lng": s["lng"]} for s in ramal["stops"]]
            assert shape["points"] == [round(v, 6) for par in pts for v in par]
            assert shape["cells"] == celdas_de_recorrido(pts)
            assert shape["n_cells"] == len(shape["cells"]) // 2
            assert shape["length_m"] == round(ShapeGeo(pts).length_m, 2)
            assert shape["stops_m"] == project_stops(pts, paradas)


def test_identificador_y_marca_de_origen_nombran_al_base(fuentes: dict, p1: Path) -> None:
    _desviar_28(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    assert p2.name == "20261217-01"
    assert p2.name != p1.name
    reshaped = _json(p2 / "modelo" / "manifest.json")["reshaped_from"]
    assert reshaped == {
        "paquete_base": "20261127-01",
        "fecha": "2026-12-17",
        "weights": "sin reentrenar",
        "lines_without_shapes": [],
    }
    assert _json(p2 / "manifest.json")["fuentes"]["paquete_base"] == "20261127-01"


def test_recorridos_coinciden_con_los_de_armar(fuentes: dict, p1: Path) -> None:
    """La geometría es la de `armar`; se fuerza un paquete nuevo cambiando la calidad."""
    _habilitar_39(fuentes)
    p2 = _rearmar(fuentes, p1, calidad=fuentes["calidad"])
    assert p2 is not None
    for linea in ("28", "39"):
        viejos = _json(p1 / "recorridos" / f"{linea}.json")["shapes"]
        nuevos = _json(p2 / "recorridos" / f"{linea}.json")["shapes"]
        for viejo, nuevo in zip(viejos, nuevos, strict=True):
            assert {c: nuevo[c] for c in CAMPOS_DE_GEOMETRIA} == {
                c: viejo[c] for c in CAMPOS_DE_GEOMETRIA
            }


# --- Sin cambios y líneas sin recorridos --------------------------------------------------------


def test_sin_cambios_en_los_recorridos_no_arma_nada(fuentes: dict, p1: Path) -> None:
    assert _rearmar(fuentes, p1) is None
    assert [p.name for p in fuentes["salida"].iterdir()] == [p1.name]


def test_linea_del_modelo_sin_recorridos_habilitada_falla_sin_carpetas(
    fuentes: dict, p1: Path
) -> None:
    _quitar_39(fuentes)
    _habilitar_39(fuentes)
    with pytest.raises(ErrorArmado, match="39"):
        _rearmar(fuentes, p1, calidad=fuentes["calidad"])
    assert [p.name for p in fuentes["salida"].iterdir()] == [p1.name]


def test_linea_del_modelo_sin_recorridos_no_habilitada_queda_declarada(
    fuentes: dict, p1: Path
) -> None:
    _quitar_39(fuentes)
    p2 = _rearmar(fuentes, p1)
    assert p2 is not None
    assert validar(p2) == []
    reshaped = _json(p2 / "modelo" / "manifest.json")["reshaped_from"]
    assert reshaped["lines_without_shapes"] == ["39"]
    assert not (p2 / "recorridos" / "39.json").exists()
    assert not (p2 / "paradas_compartidas" / "39.json").exists()


# --- Línea de comandos --------------------------------------------------------------------------


def test_cli_rearmar_con_cambios_imprime_la_ruta(
    fuentes: dict, p1: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _desviar_28(fuentes)
    assert main(_argv_rearmar(fuentes, p1)) == 0
    ruta = Path(capsys.readouterr().out.strip())
    assert ruta.parent == fuentes["salida"]
    assert validar(ruta) == []


def test_cli_rearmar_sin_cambios_dice_nada_que_armar(
    fuentes: dict, p1: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_argv_rearmar(fuentes, p1)) == 0
    assert capsys.readouterr().out.strip() == "nada que armar"


def test_cli_rearmar_con_error_devuelve_uno_y_mensaje_en_stderr(
    fuentes: dict, p1: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _quitar_39(fuentes)
    _habilitar_39(fuentes)
    argv = [*_argv_rearmar(fuentes, p1), "--calidad", str(fuentes["calidad"])]
    assert main(argv) == 1
    captura = capsys.readouterr()
    assert "39" in captura.err
    assert captura.out == ""
