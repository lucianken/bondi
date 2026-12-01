"""Identificación de recorrido sobre un día grabado (red.grabacion), con una grabación sintética
chica."""

import gzip
import json

import numpy as np
import pytest

from red.grabacion import correr_dia, hora_ba, leer_dia, lote_en

from sintetico import cargar_export, pt

DIA = "2026-09-15"
T0 = hora_ba(DIA, "08:00")


def _veh(vid, label, east, north=2.0, ts=T0):
    la, lo = pt(east, north)
    return {"id": vid, "label": label, "lat": la, "lon": lo, "speed": 5.0, "ts": ts}


def _grabar(path):
    """Keyframe con dos coches de la 39 (sufijo 900) y uno de otra línea; deltas cada 30 s que
    mueven al coche 1 hacia
    el este, un ping repetido (mismo ts), una baja y un gap."""
    frames = [
        {
            "t": T0,
            "keyframe": True,
            "new": [_veh("1", "10-900", 600), _veh("2", "11-900", 1500), _veh("9", "5-777", 100)],
            "del": [],
            "upd": [],
        }
    ]
    for k in range(1, 11):
        t = T0 + 30 * k
        upd = [{"id": "1", "ts": t, "lat": pt(600 + 75 * k, 2)[0], "lon": pt(600 + 75 * k, 2)[1]}]
        upd.append({"id": "2", "ts": T0, "seq": k})  # sin ts nuevo: no es un ping
        frames.append({"t": t, "new": [], "del": ["2"] if k == 6 else [], "upd": upd})
    frames.append({"t": T0 + 400, "gap": True, "gap_seconds": 60, "reason": "restart"})
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for fr in frames:
            f.write(json.dumps(fr) + "\n")
        f.write("{roto\n")


def test_leer_dia_reconstruye_los_pings_por_coche(tmp_path):
    g = tmp_path / f"{DIA}.ndjson.gz"
    _grabar(g)
    dia = leer_dia(g, {"900": "39", "777": "77"}, {"39"})
    assert set(dia) == {"1", "2"}
    ln, label, a = dia["1"]
    assert (ln, label) == ("39", "10-900") and len(a) == 11
    assert np.all(np.diff(a[:, 0]) > 0) and a[-1, 0] == T0 + 300
    assert len(dia["2"][2]) == 1  # el mismo ts no agrega pings


def test_lote_en_un_instante_toma_ultimo_ping_e_historial(tmp_path):
    g = tmp_path / f"{DIA}.ndjson.gz"
    _grabar(g)
    dia = leer_dia(g, {"900": "39"})
    lote, hist = lote_en(dia, T0 + 150, historial_s=90)
    assert {c["id"] for c in lote["coches"]} == {"1", "2"}
    assert [h[0] for h in hist["1"]] == [T0 + 60, T0 + 90, T0 + 120, T0 + 150]
    assert lote["snapshotTs"] == T0 + 150 and lote["coches"][0]["speedKmh"] == 18
    lote, _ = lote_en(dia, T0 + 900, historial_s=90)  # el 2 tiene el último ping de hace 900 s
    assert {c["id"] for c in lote["coches"]} == {"1"}


def test_correr_dia_escribe_el_recorrido_de_cada_coche_por_lote(tmp_path):
    pq = pytest.importorskip("pyarrow.parquet")
    g = tmp_path / f"{DIA}.ndjson.gz"
    _grabar(g)
    cargar_export(tmp_path / "export")
    mapa = tmp_path / "LABEL_LINE_MAP.json"
    mapa.write_text(
        json.dumps(
            {"version": 3, "lines": {"39": {"agencies": [], "suffixes": [{"suffix": "900"}]}}}
        ),
        "utf-8",
    )
    tabla = tmp_path / "prior.json"
    tabla.write_text('{"nombre": "fijo", "lineas": {"39": {"ida": 1}}}', encoding="utf-8")
    r = correr_dia(
        g,
        tmp_path / "export",
        mapa,
        tmp_path / "s.parquet",
        "08:01",
        "08:05",
        identificador=f"tabla:{tabla}",
    )
    assert r["lotes"] == 5 and r["identificador"] == "fijo"
    df = pq.read_table(tmp_path / "s.parquet").to_pylist()
    c1 = [f for f in df if f["id"] == "1" and f["lote_ts"] == T0 + 300]
    assert [(f["shape_id"], f["p"], f["sentido"]) for f in c1] == [("ida", 1.0, "adelante")]
    assert c1[0]["rumbo"] == 90
