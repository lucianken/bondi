"""Identificación de recorrido sobre un día grabado: reconstruye los lotes minuto a minuto y escribe
el `recorrido` de
cada coche por lote, con el identificador de ramal elegido. Es lo que usa la investigación para
comparar modelos de
ramal con la vara de producto.

    python -m red.grabacion --grabacion Z:/grabaciones/2026-09-15.ndjson.gz --paquete <export> \
        --label-map <LABEL_LINE_MAP.json> --salida dia.parquet [--desde 06:00 --hasta 23:00 --cada
        60 \
        --historial 1200 --identificador v0|tabla:<json>|<módulo>:<objeto> --procesos 2 --lineas
        39,42]

Formato de la grabación (NUC, `.claude/skills/grabador_nuc.md`): NDJSON.gz con keyframes y deltas
(`new`, `del`, `upd`);
se reconstruye igual que `prediccion/pipeline/reader.py: reconstruct_lines_snapshots` + `v2/day.py:
read_day`
(intervalo 30 s; un ping por `ts` nuevo). La línea sale solo del sufijo del label, con el
`LABEL_LINE_MAP` vigente en la
fecha del archivo.

Lotes (como la medición de 2026-11-28 en `docs/historial.md`): a cada minuto T, los coches cuyo
último ping tiene
`ts <= T` y `T - ts <= 600 s`; historial = sus pings en `[T - historial, T]`; `snapshotTs` = máximo
`ts` del lote.

Salida (parquet, extra `grabaciones`): una fila por (lote, coche, candidato), y una fila con
`shape_id` nulo para el coche
sin candidatos: `lote_ts, snapshot_ts, id, line, ts, lat, lon, speed_kmh, shape_id, p, sentido, d_m,
n_candidatos,
motivo, rumbo, vel_obs, identificador`.
"""

from __future__ import annotations

import argparse
import calendar
import gzip
import json
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from red import path_reference as PR
from red.label_map import load_label_line_map
from red.lote import ProcesadorLotes, procesar_lote
from red.proyeccion import CacheProyecciones
from red.ramal import IdentificadorRamal, cargar_identificador

INTERVALO_S = 30
MAX_EDAD_S = 600


def _frames(path) -> Iterator[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        try:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue
        except EOFError:  # archivo del día en curso, cortado a mitad de bloque
            return


def leer_dia(
    path, label_map: dict[str, str], lineas: set[str] | None = None, intervalo_s: int = INTERVALO_S
) -> dict[str, tuple[str, str, np.ndarray]]:
    """{id: (línea, label, pings (n, 4) [ts, lat, lon, speed_mps])} de los coches cuya línea (por
    sufijo) está en
    `lineas` (None = todas las del map). Pings con `ts` estrictamente creciente."""
    lineas = set(label_map.values()) if lineas is None else set(lineas)

    def de_linea(v):
        return label_map.get(v.get("label", "").split("-")[-1]) in lineas

    state: dict[str, dict] = {}
    obs: dict[str, list] = {}
    labels: dict[str, str] = {}
    last_yield = 0

    def tomar(fts):
        for vid, f in state.items():
            t = f.get("ts", fts)
            o = obs.get(vid)
            if o is None:
                o = obs[vid] = []
                labels[vid] = f.get("label", "")
            elif not labels[vid]:
                labels[vid] = f.get("label", "")
            if o and t <= o[-1][0]:
                continue
            lat, lon = f.get("lat"), f.get("lon")
            if lat is None or lon is None:
                continue
            o.append((t, lat, lon, f.get("speed", 0.0) or 0.0))

    for fr in _frames(path):
        if fr.get("gap"):
            continue
        t = fr["t"]
        if fr.get("keyframe"):
            state = {v["id"]: dict(v) for v in fr.get("new", []) if de_linea(v)}
            last_yield = t
            tomar(t)
            continue
        for v in fr.get("new", []):
            if de_linea(v):
                state[v["id"]] = dict(v)
            else:
                state.pop(v["id"], None)
        for vid in fr.get("del", []):
            state.pop(vid, None)
        for u in fr.get("upd", []):
            s = state.get(u["id"])
            if s is not None:
                s.update(u)
        if t - last_yield >= intervalo_s:
            last_yield = t
            tomar(t)
    out = {}
    for vid, o in obs.items():
        ln = label_map.get(labels[vid].split("-")[-1]) if labels[vid] else None
        if ln in lineas and o:
            out[vid] = (ln, labels[vid], np.asarray(o, dtype=np.float64))
    return out


def lote_en(
    dia: dict, T: float, historial_s: float, max_edad_s: float = MAX_EDAD_S
) -> tuple[dict, dict]:
    """Lote y historial del pedido (`recorrido.md`) a la hora T, con los pings del día."""
    coches, hist = [], {}
    for vid, (ln, _, a) in dia.items():
        j = int(np.searchsorted(a[:, 0], T, side="right")) - 1
        if j < 0 or T - a[j, 0] > max_edad_s:
            continue
        lo = int(np.searchsorted(a[:, 0], T - historial_s, side="left"))
        coches.append(
            {
                "id": vid,
                "line": ln,
                "lat": float(a[j, 1]),
                "lon": float(a[j, 2]),
                "ts": int(a[j, 0]),
                "speedKmh": int(round(a[j, 3] * 3.6)),
            }
        )
        hist[vid] = [
            [int(r[0]), float(r[1]), float(r[2]), int(round(r[3] * 3.6))] for r in a[lo : j + 1]
        ]
    snap = max((c["ts"] for c in coches), default=int(T))
    return {"v": 1, "snapshotTs": snap, "serverTime": int(T), "coches": coches}, hist


def hora_ba(dia: str, hhmm: str) -> int:
    """Epoch de `hhmm` (hora de Buenos Aires, UTC-3) del día `AAAA-MM-DD`."""
    y, mo, d = map(int, dia.split("-"))
    hh, mm = map(int, hhmm.split(":"))
    return calendar.timegm((y, mo, d, hh, mm, 0)) + 3 * 3600


def filas_del_lote(T: int, lote: dict, res, nombre: str) -> list[dict]:
    coches = {c["id"]: c for c in lote["coches"]}
    filas = []
    for vid, rec in res.recorridos.items():
        c = coches[vid]
        der = res.derivados.get(vid, {})
        base = {
            "lote_ts": T,
            "snapshot_ts": lote["snapshotTs"],
            "id": vid,
            "line": c["line"],
            "ts": c.get("ts"),
            "lat": c["lat"],
            "lon": c["lon"],
            "speed_kmh": c.get("speedKmh"),
            "n_candidatos": len(rec["candidatos"]),
            "rumbo": der.get("rumbo"),
            "vel_obs": der.get("velObs"),
            "identificador": nombre,
        }
        rc = res.internos.get(vid)
        motivo = res.motivos.get(vid) or (rc.motivo_vacio if rc is not None else None)
        if not rec["candidatos"]:
            filas.append(
                {
                    **base,
                    "shape_id": None,
                    "p": None,
                    "sentido": None,
                    "d_m": None,
                    "motivo": motivo,
                }
            )
        for k in rec["candidatos"]:
            filas.append(
                {
                    **base,
                    "shape_id": k["shape_id"],
                    "p": k["p"],
                    "sentido": k["sentido"],
                    "d_m": k["d_m"],
                    "motivo": None,
                }
            )
    return filas


def correr_dia(
    grabacion,
    paquete_dir,
    label_map_path,
    salida,
    desde="06:00",
    hasta="23:00",
    cada_s=60,
    historial_s=1200.0,
    identificador: IdentificadorRamal | str | None = None,
    procesos=1,
    lineas: set[str] | None = None,
    progreso=None,
) -> dict:
    """Corre el día y escribe el parquet. Devuelve un resumen (lotes, filas, segundos por lote)."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    ident = (
        identificador
        if not isinstance(identificador, str | type(None))
        else cargar_identificador(identificador)
    )
    dia = Path(grabacion).name.split(".")[0]
    bundle = PR.load_bundle(paquete_dir)
    lm = load_label_line_map(label_map_path, on_date=dia)
    lineas = set(bundle.lines) if lineas is None else set(lineas) & set(bundle.lines)
    t0 = time.perf_counter()
    datos = leer_dia(grabacion, lm, lineas)
    t_lectura = time.perf_counter() - t0
    historial_s = max(float(historial_s), float(ident.historial_s))
    cache = CacheProyecciones()
    pl = ProcesadorLotes(paquete_dir, procesos) if procesos > 1 else None
    escritor, n_filas, tiempos = None, 0, []
    try:
        instantes = list(range(hora_ba(dia, desde), hora_ba(dia, hasta) + 1, int(cada_s)))
        for k, T in enumerate(instantes):
            lote, hist = lote_en(datos, T, historial_s)
            w = time.perf_counter()
            res = procesar_lote(lote, hist, bundle, ident, cache=cache, procesador=pl)
            tiempos.append(time.perf_counter() - w)
            filas = filas_del_lote(T, lote, res, ident.nombre)
            if filas:
                tabla = pa.Table.from_pylist(filas, schema=_ESQUEMA(pa))
                if escritor is None:
                    escritor = pq.ParquetWriter(str(salida), tabla.schema)
                escritor.write_table(tabla)
                n_filas += len(filas)
            if progreso:
                progreso(k + 1, len(instantes))
    finally:
        if escritor is not None:
            escritor.close()
        if pl is not None:
            pl.cerrar()
    t = np.asarray(tiempos) if tiempos else np.zeros(1)
    return {
        "dia": dia,
        "lotes": len(tiempos),
        "filas": n_filas,
        "coches_leidos": len(datos),
        "lectura_s": t_lectura,
        "s_por_lote_p50": float(np.median(t)),
        "s_por_lote_p95": float(np.percentile(t, 95)),
        "identificador": ident.nombre,
    }


def _ESQUEMA(pa):  # noqa: N802
    return pa.schema(
        [
            ("lote_ts", pa.int64()),
            ("snapshot_ts", pa.int64()),
            ("id", pa.string()),
            ("line", pa.string()),
            ("ts", pa.int64()),
            ("lat", pa.float64()),
            ("lon", pa.float64()),
            ("speed_kmh", pa.float64()),
            ("n_candidatos", pa.int32()),
            ("rumbo", pa.float64()),
            ("vel_obs", pa.float64()),
            ("identificador", pa.string()),
            ("shape_id", pa.string()),
            ("p", pa.float64()),
            ("sentido", pa.string()),
            ("d_m", pa.float64()),
            ("motivo", pa.string()),
        ]
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--grabacion", required=True)
    ap.add_argument("--paquete", required=True, help="carpeta del export (manifest.json, lines/)")
    ap.add_argument("--label-map", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--desde", default="06:00")
    ap.add_argument("--hasta", default="23:00")
    ap.add_argument("--cada", type=int, default=60)
    ap.add_argument("--historial", type=float, default=1200.0)
    ap.add_argument("--identificador", default="v0")
    ap.add_argument("--procesos", type=int, default=1)
    ap.add_argument("--lineas", default="")
    a = ap.parse_args(argv)
    r = correr_dia(
        a.grabacion,
        a.paquete,
        a.label_map,
        a.salida,
        a.desde,
        a.hasta,
        a.cada,
        a.historial,
        a.identificador,
        a.procesos,
        set(filter(None, a.lineas.split(","))) or None,
        progreso=lambda k, n: (
            print(f"lote {k}/{n}", file=sys.stderr, flush=True) if k % 60 == 0 else None
        ),
    )
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
