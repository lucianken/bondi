"""Derivados del historial que calcula el servidor (spec `red-recorrido.md`, D2;
`docs/contratos/lote.md`).

- `rumbo(pings)`: rumbo del coche para la flechita (port de `proyectoconsola/public/rumbo.js`,
  `heading`).
- `vel_obs(...)`: velocidad observada sobre el recorrido del candidato de mayor `p` (`lote.md`,
  `velObs`).
- `ultimos_pasos(...)`: por cada parada de cada recorrido, cuándo pasó el último coche (lo que
  necesita la entrada
  «coche de adelante» del modelo, `tlb`/`lbf`). Con `excluir` y `ts_ref` da exactamente
  `path_reference.last_bus`.

Qué de esto viaja en el lote está a definir (nota del usuario del 2026-11-28 en el ROADMAP); acá
solo se calcula.
"""

from __future__ import annotations

import math

import numpy as np

from red import geo_assign as G
from red import path_reference as PR
from red.proyeccion import proyectar

# rumbo (public/rumbo.js)
MIN_MOVE_M = 25.0  # traslación mínima para fijar un rumbo
MAX_SPEED_MS = 25.0  # más rápido que esto entre dos posiciones = salto de GPS, se ignora
WINDOW_S = 20 * 60  # ventana de historia
_R = 6371000.0
# velObs (lote.md)
VEL_MAX_DT_S = 180.0
VEL_MAX_MPS = 15.0


def dist_m(a, b) -> float:
    """Distancia haversine entre (lat, lon) y (lat, lon), en metros (`distM` de rumbo.js)."""
    d_lat, d_lon = math.radians(b[0] - a[0]), math.radians(b[1] - a[1])
    x = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(a[0])) * math.cos(math.radians(b[0])) * math.sin(d_lon / 2) ** 2
    )
    return 2 * _R * math.asin(min(1.0, math.sqrt(x)))


def rumbo_deg(a, b) -> float:
    """Rumbo inicial de a a b ((lat, lon)), grados, 0 = norte, horario, [0, 360) (`bearingDeg`)."""
    f1, f2, dl = math.radians(a[0]), math.radians(b[0]), math.radians(b[1] - a[1])
    y = math.sin(dl) * math.cos(f2)
    x = math.cos(f1) * math.sin(f2) - math.sin(f1) * math.cos(f2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def rumbo(
    pings,
    min_move_m: float = MIN_MOVE_M,
    max_speed_ms: float = MAX_SPEED_MS,
    window_s: float = WINDOW_S,
) -> float | None:
    """Rumbo de la última traslación ≥ `min_move_m` entre posiciones del historial (`[ts, lat, lon,
    ...]` o
    `{ts, lat, lon}`, ascendente), ignorando saltos > `max_speed_ms`. Detenido conserva el último
    rumbo de la ventana;
    sin traslación en la ventana, None. Misma regla que `heading` de rumbo.js."""
    ps = []
    for p in [] if pings is None else pings:
        q = (p["ts"], p["lat"], p["lon"]) if isinstance(p, dict) else (p[0], p[1], p[2])
        if all(isinstance(v, (int, float)) and math.isfinite(v) for v in q):
            ps.append(q)
    if len(ps) < 2:
        return None
    last_ts = ps[-1][0]
    anchor = result = None
    for p in ps:
        if p[0] < last_ts - window_s:
            continue
        if anchor is None:
            anchor = p
            continue
        dt = p[0] - anchor[0]
        if dt <= 0:
            continue
        d = dist_m(anchor[1:], p[1:])
        if d < min_move_m or d / dt > max_speed_ms:
            continue
        result = rumbo_deg(anchor[1:], p[1:])
        anchor = p
    return result


def rumbo_lote(pings) -> int | None:
    """Campo `rumbo` del lote: entero en [0, 360), o None (se omite)."""
    r = rumbo(pings)
    return None if r is None else int(round(r)) % 360


def vel_obs(
    sh,
    prev: tuple[float, float, float],
    cur: tuple[float, float, float],
    d_cur: float | None = None,
    tol_m: float = G.TOL_M,
) -> float | None:
    """`velObs` (m/s, 1 decimal) entre dos pings `(ts, lat, lon)` sobre el recorrido `sh`: `max(0,
    Δd/Δt)` acotado a
    15 m/s, solo si están a ≤ 180 s entre sí y ambos a ≤ tol_m del recorrido. None si no se puede
    (se omite)."""
    dt = cur[0] - prev[0]
    if not (0 < dt <= VEL_MAX_DT_S):
        return None
    d0, p0 = sh.project(prev[1], prev[2])
    d1, p1 = sh.project(cur[1], cur[2])
    if p0 > tol_m or p1 > tol_m:
        return None
    if d_cur is not None:
        d1 = d_cur
    return round(min(max(0.0, (d1 - d0) / dt), VEL_MAX_MPS), 1)


def proyectar_flota(sh, flota: dict) -> dict:
    """{vid: (ts, lat, lon)} -> {vid: (ts, d_m, perp_m)} sobre el recorrido `sh` (entrada de
    `ultimos_pasos`)."""
    out = {}
    for vid, (ts, la, lo) in flota.items():
        d, p = proyectar(sh, la, lo)
        out[vid] = (np.asarray(ts, dtype=np.float64), d, p)
    return out


def ultimos_pasos(flota_proy: dict, d_t, ts_ref: float, excluir=None) -> np.ndarray:
    """Último paso (epoch s; NaN si ninguno) de algún coche por cada punto `d_t` (m desde el inicio
    del recorrido, p. ej.
    `shape.stops_m`) antes de `ts_ref`. flota_proy: {vid: (ts, d_m, perp_m)} de cada coche sobre ese
    recorrido
    (`proyectar_flota`, ascendente); `excluir`: el coche que no cuenta (el propio).

    Misma regla que `path_reference.last_bus` (coches con `forward_fraction` suficiente; paso por
    interpolación entre
    pings consecutivos que avanzan; si no, el ping más reciente a ≤ 250 m), vectorizada sobre todos
    los puntos: con
    `excluir` = el coche y `ts_ref` = su ping, `tlb_lbf(c, paso, ts_ref)` es lo que da `last_bus`
    (test de equivalencia).
    """
    d_t = np.asarray(d_t, dtype=np.float64)
    best = np.full(len(d_t), -np.inf)
    for vid, (ts, d, p) in flota_proy.items():
        if vid == excluir:
            continue
        m = p <= G.TOL_M
        t, d, pm = ts[m], d[m], p[m]
        if len(t) < 2 or G.forward_fraction(d, pm, G.TOL_M) < G.MIN_FORWARD_FRAC:
            continue
        d0, d1, t0, t1 = d[:-1, None], d[1:, None], t[:-1, None], t[1:, None]
        cond = (d1 > d0) & (d0 <= d_t[None, :]) & (d_t[None, :] < d1)
        has = cond.any(axis=0)
        i = np.argmax(cond, axis=0)
        den = np.where(has, d1[i, 0] - d0[i, 0], 1.0)
        tp = np.where(has, t0[i, 0] + (d_t - d0[i, 0]) / den * (t1[i, 0] - t0[i, 0]), np.nan)
        need = ~has | (tp >= ts_ref)
        if need.any():
            near = (np.abs(d[:, None] - d_t[None, :]) <= PR.FALLBACK_M) & (t[:, None] < ts_ref)
            fb = np.where(near.any(axis=0), np.where(near, t[:, None], -np.inf).max(axis=0), np.nan)
            tp = np.where(need, fb, tp)
        ok = ~np.isnan(tp) & (tp < ts_ref)
        best = np.where(ok & (tp > best), tp, best)
    return np.where(np.isfinite(best), best, np.nan)


def tlb_lbf(c: dict, paso: float, ts_ping: float) -> tuple[float, bool]:
    """Entrada «coche de adelante» del modelo a partir de un último paso (`ultimos_pasos`)."""
    if not math.isfinite(paso) or paso >= ts_ping:
        return PR.STATE_FALLBACK_TLB_S, False
    return min(ts_ping - paso, c["tlb_cap_s"]), True


def ultimos_pasos_linea(bundle, line: str, flota: dict, ts_ref: float, cache=None) -> dict:
    """{shape_id: último paso por cada parada (`stops_m`)} de la línea, con la flota de la línea en
    el lote
    ({vid: (ts, lat, lon)}) y la hora de referencia del lote. Con `cache` (`CacheProyecciones`),
    reusa las proyecciones
    de los pings ya vistos. Es el dato «coche de adelante» por parada: incluye a todos los coches
    (el teléfono no puede
    excluir al propio) y toma los pasos anteriores a `ts_ref`."""
    shapes = bundle.lines[line]
    if cache is not None:
        la = [float(x) for f in flota.values() for x in f[1]]
        lo = [float(x) for f in flota.values() for x in f[2]]
        tab = cache.tabla(bundle, line, la, lo)
    out = {}
    for k, (sid, sh) in enumerate(shapes.items()):
        if sh.stops_m is None or not len(sh.stops_m):
            continue
        if cache is None:
            proy = proyectar_flota(sh, flota)
        else:
            proy = {}
            for vid, (ts, a, b) in flota.items():
                rows = [tab[(float(x), float(y))] for x, y in zip(a, b, strict=True)]
                d = np.array([r[0][k] for r in rows], dtype=np.float64)
                p = np.array([r[1][k] for r in rows], dtype=np.float64)
                proy[vid] = (np.asarray(ts, dtype=np.float64), d, p)
        out[sid] = ultimos_pasos(proy, sh.stops_m, ts_ref)
    return out
