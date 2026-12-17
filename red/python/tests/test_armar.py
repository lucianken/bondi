"""Tests de `red.paquete.armar` y del subcomando `armar` (F1.1) sobre fuentes sintéticas.

Las fuentes consistentes salen de la fixture `fuentes` (conftest.py). Cada test cambia lo que
necesita editando los archivos de `tmp_path` y comprueba el resultado observable: el paquete, el
mensaje de error o la carpeta `salida` vacía.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import red
from red.paquete import ErrorArmado, armar, validar
from red.paquete.__main__ import main


def _json(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _guardar(ruta: Path, datos: Any) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def _sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _salida_vacia(fuentes: dict) -> bool:
    return list(fuentes["salida"].iterdir()) == []


# --- Paquete válido a partir de fuentes consistentes ----------------------------------------


def test_fuentes_consistentes_arman_paquete_valido(fuentes: dict) -> None:
    destino = armar(**fuentes)
    assert destino == fuentes["salida"] / "20261127-01"
    assert validar(destino) == []
    assert [p.name for p in fuentes["salida"].iterdir()] == ["20261127-01"]


def test_recorridos_unen_export_y_dibujo(fuentes: dict) -> None:
    destino = armar(**fuentes)
    shapes = _json(destino / "recorridos" / "28.json")["shapes"]
    con_oficial, sin_oficial = shapes
    assert con_oficial["official_ref"] == "ramal-28-ida-oficial"
    assert "official_ref" not in sin_oficial
    assert "stops_m" in con_oficial
    for parada in con_oficial["stops"]:
        assert set(parada) == {"id", "name", "lat", "lon"}


def test_archivos_listan_todo_el_paquete(fuentes: dict) -> None:
    destino = armar(**fuentes)
    manifest = _json(destino / "manifest.json")
    presentes = {p.relative_to(destino).as_posix() for p in destino.rglob("*") if p.is_file()} - {
        "manifest.json"
    }
    assert set(manifest["archivos"]) == presentes
    assert manifest["archivos"]["modelo/path_eta.onnx"]["bytes"] == len(
        (destino / "modelo" / "path_eta.onnx").read_bytes()
    )


def test_manifest_describe_las_fuentes(fuentes: dict) -> None:
    destino = armar(**fuentes)
    manifest = _json(destino / "manifest.json")
    assert manifest["contrato"] == 1
    assert manifest["paquete"] == "20261127-01"
    assert manifest["creado"] == "2026-11-27T12:00:00Z"
    assert manifest["red"] == f"red-v{red.__version__}"
    assert manifest["contratos"] == {"paquete": 1, "lote": 1, "recorrido": 1, "modelo": "2.3"}
    assert manifest["modelo"] == {"version": "path_v4_sintetico", "contrato": "2.3", "lineas": 2}
    assert manifest["fuentes"] == {
        "label_line_map": {"sha256": _sha256(fuentes["label_map"])},
        "recorridos": {"commit": "c" * 40, "fecha": "2026-12-05"},
        "checkpoint": {"path": "ckpt/path.pt", "sha256": _sha256(fuentes["checkpoint"])},
    }
    assert manifest["lineas"] == {"total": 2, "habilitadas": 1}


def test_calidad_y_parametros_salen_de_las_fuentes(fuentes: dict) -> None:
    destino = armar(**fuentes)
    calidad = _json(destino / "calidad.json")["lineas"]
    assert calidad == {"28": {"habilitada": True}, "39": {"habilitada": False}}
    parametros = _json(destino / "parametros.json")
    assert parametros["punto_usuario"]["tol_m"] == 45
    assert parametros["eta"] == {
        "ts_offset_s": 30,
        "min_rem_m": 100,
        "terminal_zone_m": 300,
        "stopped_mps": 0.5,
    }
    assert parametros["ping"] == {"max_ping_age_s": 600}


def test_parametros_pasados_por_argumento(fuentes: dict) -> None:
    destino = armar(**fuentes, ts_offset_s=45, max_ping_age_s=900)
    parametros = _json(destino / "parametros.json")
    assert parametros["eta"]["ts_offset_s"] == 45
    assert parametros["ping"]["max_ping_age_s"] == 900


def test_copias_byte_a_byte_y_manifest_del_modelo_sin_files(fuentes: dict) -> None:
    destino = armar(**fuentes)
    assert (destino / "label_line_map.json").read_bytes() == fuentes["label_map"].read_bytes()
    assert (destino / "paradas_compartidas" / "28.json").read_bytes() == (
        fuentes["paradas"] / "28.json"
    ).read_bytes()
    assert (destino / "modelo" / "path_eta.onnx").read_bytes() == (
        fuentes["export"] / "path_eta.onnx"
    ).read_bytes()
    modelo = _json(destino / "modelo" / "manifest.json")
    assert "files" not in modelo
    assert modelo["model_version"] == "path_v4_sintetico"


def test_catalogo_colores_y_nombres_cortos(fuentes: dict) -> None:
    _guardar(
        fuentes["line_shapes"] / "39.json",
        {
            **_json(fuentes["line_shapes"] / "39.json"),
            "color": "brown",
        },
    )
    destino = armar(**fuentes)
    lineas = _json(destino / "catalogo.json")["lineas"]
    assert lineas["28"]["color"] == "1e88e5"
    assert lineas["39"]["color"] == "a52a2a"
    assert lineas["28"]["nombres_cortos"] == ["28-ida", "28-vuelta"]
    assert lineas["39"]["nombres_cortos"] == []


def test_color_desconocido_es_error(fuentes: dict) -> None:
    _guardar(
        fuentes["line_shapes"] / "39.json",
        {
            **_json(fuentes["line_shapes"] / "39.json"),
            "color": "chartreuse",
        },
    )
    with pytest.raises(ErrorArmado, match="chartreuse"):
        armar(**fuentes)
    assert _salida_vacia(fuentes)


def test_agencias_vigentes_a_la_fecha(fuentes: dict) -> None:
    mapa = _json(fuentes["label_map"])
    mapa["lines"]["28"]["agencies"] = [
        {"agencyId": "1", "agencyName": "VENCIDA", "from": "2025-01-01", "to": "2026-11-26"},
        {"agencyId": "2", "agencyName": "VENCE HOY", "from": "2026-01-01", "to": "2026-11-27"},
        {"agencyId": "3", "agencyName": "VIEJA", "from": "2025-06-01", "to": None},
        {"agencyId": "3", "agencyName": "REPETIDA", "from": "2026-06-01", "to": None},
    ]
    _guardar(fuentes["label_map"], mapa)
    destino = armar(**fuentes, fecha_agencias="2026-11-27")
    agencias = _json(destino / "catalogo.json")["lineas"]["28"]["agencias"]
    assert agencias == ["REPETIDA", "VENCE HOY"]


# --- Errores: nada queda en salida ----------------------------------------------------------


def _cambiar_dibujo_39(fuentes: dict, cambio: Callable[[dict], None]) -> None:
    ruta = fuentes["line_shapes"] / "39.json"
    datos = _json(ruta)
    cambio(datos)
    _guardar(ruta, datos)


def _mover_punto(datos: dict) -> None:
    datos["ramales"][0]["points"][3][0] += 0.0001


def _shape_extra(datos: dict) -> None:
    extra = copy.deepcopy(datos["ramales"][0])
    extra["shapeId"] = "39-extra"
    datos["ramales"].append(extra)


def _orden_cambiado(datos: dict) -> None:
    datos["ramales"].reverse()


@pytest.mark.parametrize(
    ("cambio", "shape"),
    [
        pytest.param(_mover_punto, "39-ida", id="punto-movido"),
        pytest.param(_shape_extra, "39-extra", id="shape-extra"),
        pytest.param(_orden_cambiado, "39-ida", id="orden-cambiado"),
    ],
)
def test_dibujo_distinto_del_modelo_es_error(
    fuentes: dict, cambio: Callable[[dict], None], shape: str
) -> None:
    _cambiar_dibujo_39(fuentes, cambio)
    with pytest.raises(ErrorArmado) as error:
        armar(**fuentes)
    assert "39" in str(error.value)
    assert shape in str(error.value)
    assert _salida_vacia(fuentes)


def test_linea_del_modelo_sin_dibujo_es_error(fuentes: dict) -> None:
    (fuentes["line_shapes"] / "39.json").unlink()
    with pytest.raises(ErrorArmado, match="39"):
        armar(**fuentes)
    assert _salida_vacia(fuentes)


def test_linea_habilitada_fuera_del_modelo_es_error(fuentes: dict) -> None:
    _guardar(
        fuentes["calidad"], {"lineas": {"28": {"habilitada": True}, "42": {"habilitada": True}}}
    )
    with pytest.raises(ErrorArmado, match="42"):
        armar(**fuentes)
    assert _salida_vacia(fuentes)


def test_paquete_existente_es_error_y_no_se_toca(fuentes: dict) -> None:
    existente = fuentes["salida"] / "20261127-05"
    existente.mkdir(parents=True)
    (existente / "marca.txt").write_text("original", encoding="utf-8")
    with pytest.raises(ErrorArmado, match="20261127-05"):
        armar(**fuentes, paquete="20261127-05")
    assert (existente / "marca.txt").read_text(encoding="utf-8") == "original"
    assert [p.name for p in fuentes["salida"].iterdir()] == ["20261127-05"]


def test_identificador_con_formato_invalido_es_error(fuentes: dict) -> None:
    with pytest.raises(ErrorArmado):
        armar(**fuentes, paquete="2026-11-27")
    assert _salida_vacia(fuentes)


def test_dos_armados_el_mismo_dia_numeran_01_y_02(fuentes: dict) -> None:
    primero = armar(**fuentes)
    segundo = armar(**fuentes)
    assert primero.name == "20261127-01"
    assert segundo.name == "20261127-02"
    assert validar(segundo) == []


# --- Línea de comandos ----------------------------------------------------------------------


def _argv(fuentes: dict, paquete: str) -> list[str]:
    return [
        "armar",
        "--export",
        str(fuentes["export"]),
        "--line-shapes",
        str(fuentes["line_shapes"]),
        "--paradas",
        str(fuentes["paradas"]),
        "--label-map",
        str(fuentes["label_map"]),
        "--calidad",
        str(fuentes["calidad"]),
        "--salida",
        str(fuentes["salida"]),
        "--checkpoint",
        str(fuentes["checkpoint"]),
        "--paquete",
        paquete,
    ]


def test_cli_armar_con_exito_devuelve_cero_e_imprime_la_ruta(
    fuentes: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(_argv(fuentes, "20261127-01")) == 0
    assert capsys.readouterr().out.strip() == str(fuentes["salida"] / "20261127-01")


def test_cli_armar_con_error_devuelve_uno_y_mensaje_en_stderr(
    fuentes: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    (fuentes["line_shapes"] / "39.json").unlink()
    assert main(_argv(fuentes, "20261127-01")) == 1
    captura = capsys.readouterr()
    assert "39" in captura.err
    assert captura.out == ""
