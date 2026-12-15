"""
Asignación geométrica de un ping a recorrido y sentido (`--assign geo3`; contrato de inferencia 2.0).

UN solo lugar para las constantes y las primitivas por ping. Las usan igual el pipeline (máscara `valid`, recorridos
activos del segmentador, filtro del recorrido elegido ex post) y la app (`red.path_reference`,
que importa este módulo; el cliente JS reproduce estas reglas con los valores del `manifest.json`).

Todo lo de este módulo es CAUSAL: depende solo del ping y de pings pasados del mismo coche. Qué recorrido tomó
finalmente el viaje y cuándo llegó a cada punto es información ex post: vive en el pipeline, se usa solo como
etiqueta y nunca decide qué pings son válidos ni cómo se proyectan.

Un "shape" es cualquier objeto con `project(lat, lon) -> (metros_desde_el_inicio, error_perpendicular_m)`
(`red.geometria.ShapeIndex` en el pipeline, `red.path_reference.Shape` en la referencia de inferencia).

Reglas
  Compatibilidad de posición: un shape es compatible con un ping si su error perpendicular es <= TOL_M y además
    <= (mínimo error perpendicular entre TODOS los shapes de la línea) + MARGIN_M. La primera cota admite el ruido
    de GPS; la segunda descarta la calle paralela (a ~100-130 m) cuando otro shape explica mucho mejor el ping.
    Ida y vuelta por la misma calle tienen error casi igual: ambos son compatibles (el sentido sale del historial).
  Sentido por geometría (sin historial): si todos los shapes compatibles con la posición tienen ahí el mismo rumbo
    local (diferencias <= HEADING_TOL_DEG) y ninguno pasa por ese punto también en sentido opuesto, el coche va en ese
    sentido (`direction_from_geometry`). Calle de un solo sentido o tronco compartido en un solo sentido: sentido conocido
    desde el primer ping.
  Sentido por historial: cuando la geometría no alcanza (ida y vuelta por la misma calle, avenida de doble mano
    compartida, bucles), con los pings propios de los últimos HISTORY_WINDOW_S más el ping actual, proyectados sobre el
    shape; se decide sobre la racha final de pings cercanos al shape (ver `direction_from_history`). Un historial que
    contradice un shape (`sentido_incoherente`) lo descarta aunque la geometría dé el sentido.
"""

from __future__ import annotations

import numpy as np

# ── Constantes (única fuente; el export las escribe en manifest.json["assignment"]) ──────────────────────────
TOL_M = 45.0                 # error perpendicular máximo de un ping respecto de un shape compatible
MARGIN_M = 20.0              # ... y a lo sumo este margen por encima del mejor shape de la línea
HISTORY_WINDOW_S = 900       # ventana de pings pasados para el sentido
MIN_NEAR_PINGS = 2           # pings de la racha final a <= TOL_M del shape para opinar sobre el sentido
MIN_FORWARD_FRAC = 0.6       # fracción mínima del avance neto (m) de la racha que va en el sentido del shape
MIN_NET_FORWARD_M = 40.0     # avance neto mínimo de la racha (último menos primero) para dar el sentido
STEP_MOVING_M = 30.0         # pasos menores son ruido de proyección / coche detenido
STEP_JUMP_M = 5_000.0        # pasos mayores son saltos (recorridos con bucles) y no cuentan
HEADING_TOL_DEG = 45.0       # rumbos locales de shapes compatibles a <= este ángulo: misma orientación (sentido por geometría)
# Paradas (posición exacta, sin ruido de GPS): se asocian a recorridos por nombre
STOP_MAX_PERP_M = 100.0      # parada asociada por nombre: perp máximo al shape
STOP_FALLBACK_PERP_M = 25.0  # parada sin recorridos asociados por nombre: se asocia al shape a <= esta distancia
# Pipeline
MIN_COMPAT_FRAC = 0.5        # un shape es elegible como recorrido del viaje si >= esta fracción de sus pings es compatible

DIRECTION_RULE = "trailing_run"   # identificador de la regla de sentido por historial (manifest.assignment.direction_rule)

REASON_NO_DIRECTION = "sin_sentido"
REASON_INCOHERENT = "sentido_incoherente"


def manifest_params() -> dict:
    """Parámetros que el cliente necesita para reproducir la asignación (se escriben en manifest.json)."""
    return {
        "tol_m": TOL_M, "margin_m": MARGIN_M, "history_window_s": HISTORY_WINDOW_S,
        "direction_rule": DIRECTION_RULE, "min_near_pings": MIN_NEAR_PINGS, "min_forward_frac": MIN_FORWARD_FRAC,
        "min_net_forward_m": MIN_NET_FORWARD_M, "step_moving_m": STEP_MOVING_M, "step_jump_m": STEP_JUMP_M,
        "stop_max_perp_m": STOP_MAX_PERP_M, "stop_fallback_perp_m": STOP_FALLBACK_PERP_M,
        "heading_tol_deg": HEADING_TOL_DEG,
    }


# ── Posición: shapes compatibles ─────────────────────────────────────────────

def compat_limit(min_perp, tol_m: float = TOL_M, margin_m: float = MARGIN_M):
    """Error perpendicular máximo para ser compatible, dado el mínimo entre todos los shapes de la línea."""
    return np.minimum(tol_m, np.asarray(min_perp) + margin_m)


def compat_masks(perps: "dict[str, np.ndarray]", tol_m: float = TOL_M, margin_m: float = MARGIN_M) -> "dict[str, np.ndarray]":
    """
    Versión vectorizada para el pipeline. perps: {shape_id: (n,) error perpendicular de cada ping sobre ese shape},
    con TODOS los shapes de la línea. Devuelve {shape_id: (n,) bool}: el ping es compatible con ese shape.
    """
    if not perps:
        return {}
    lim = compat_limit(np.min(np.stack(list(perps.values())), axis=0), tol_m, margin_m)
    return {s: np.asarray(p) <= lim for s, p in perps.items()}


def project_all(lat: float, lon: float, shapes: dict) -> "dict[str, tuple[float, float]]":
    """{shape_id: (d_along_m, perp_m)} del punto sobre cada shape."""
    return {sid: sh.project(lat, lon) for sid, sh in shapes.items()}


def compatible_shapes(lat: float, lon: float, shapes: dict, tol_m: float = TOL_M,
                      margin_m: float = MARGIN_M) -> "list[tuple[str, float, float]]":
    """
    Shapes de la línea compatibles con la posición (lat, lon): [(shape_id, perp_m, d_along_m)] por perp creciente.
    Compatible = perp <= tol_m y perp <= (mínimo perp entre todos los shapes de `shapes`) + margin_m.
    """
    pr = project_all(lat, lon, shapes)
    if not pr:
        return []
    lim = float(compat_limit(min(p for _, p in pr.values()), tol_m, margin_m))
    out = [(sid, p, d) for sid, (d, p) in pr.items() if p <= lim]
    out.sort(key=lambda r: r[1])
    return out


# ── Sentido por geometría: sin historial ─────────────────────────────────────

M_PER_DEG_LAT = 111_320.0


def angle_diff_deg(a: float, b: float) -> float:
    """Diferencia entre dos rumbos en grados, en [0, 180]."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def shape_heading(shape, lat: float, lon: float, max_perp: float, tol_deg: float = HEADING_TOL_DEG) -> "tuple[float, bool]":
    """
    Rumbo local del shape en el punto (lat, lon): (rumbo en grados, 0 = norte, horario; doble_sentido).
    El rumbo es el del segmento no degenerado más cercano al punto (el primero si empatan). doble_sentido = True si
    otro segmento del mismo shape a <= max_perp del punto va en sentido opuesto (diferencia > 180 - tol_deg): el shape
    pasa por ahí en los dos sentidos (bucle, ida y vuelta dentro del mismo recorrido) y su orientación no es única.
    `shape` debe exponer `pts` ((n, 2) lat, lon); opcional `mpd` (metros por grado de latitud).
    """
    pts = np.asarray(shape.pts, dtype=np.float64)
    mpd = float(getattr(shape, "mpd", M_PER_DEG_LAT))
    a, b = pts[:-1], pts[1:]
    mlon = mpd * np.cos(np.radians((a[:, 0] + b[:, 0]) / 2.0))
    ab_y = (b[:, 0] - a[:, 0]) * mpd
    ab_x = (b[:, 1] - a[:, 1]) * mlon
    dot = ab_x * ab_x + ab_y * ab_y
    valid = dot > 1e-9
    ap_y = (lat - a[:, 0]) * mpd
    ap_x = (lon - a[:, 1]) * mlon
    t = np.clip(np.where(valid, (ap_x * ab_x + ap_y * ab_y) / np.where(valid, dot, 1.0), 0.0), 0.0, 1.0)
    perp = np.where(valid, np.hypot(ap_x - t * ab_x, ap_y - t * ab_y), np.inf)
    heading = np.degrees(np.arctan2(ab_x, ab_y)) % 360.0
    i = int(np.argmin(perp))
    h = float(heading[i])
    near = valid & (perp <= max_perp)
    two_way = bool(any(angle_diff_deg(h, float(x)) > 180.0 - tol_deg for x in heading[near]))
    return h, two_way


def direction_from_geometry(lat: float, lon: float, shapes: dict, tol_m: float = TOL_M, margin_m: float = MARGIN_M,
                            tol_deg: float = HEADING_TOL_DEG) -> bool:
    """
    True si el sentido del coche en (lat, lon) es conocido por geometría: hay al menos un shape compatible con la
    posición (`compatible_shapes`), ninguno pasa por ahí en los dos sentidos (`shape_heading`) y todos tienen el mismo
    rumbo local (diferencia entre cualquier par <= tol_deg). Entonces todos los shapes compatibles van hacia adelante
    sin necesidad de historial. False si hay orientaciones opuestas o cruzadas entre los compatibles (ida y vuelta por
    la misma calle, doble mano compartida, esquinas donde los recorridos doblan distinto): el sentido sale del historial.
    """
    pr = project_all(lat, lon, shapes)
    if not pr:
        return False
    lim = float(compat_limit(min(p for _, p in pr.values()), tol_m, margin_m))
    hs = []
    for sid, (_, p) in pr.items():
        if p > lim:
            continue
        h, two_way = shape_heading(shapes[sid], lat, lon, lim, tol_deg)
        if two_way:
            return False
        hs.append(h)
    if not hs:
        return False
    return all(angle_diff_deg(x, y) <= tol_deg for i, x in enumerate(hs) for y in hs[i + 1:])


# ── Sentido: a partir de pings pasados ───────────────────────────────────────

def forward_fraction(dists, perps, tol_m: float = TOL_M) -> float:
    """
    Fracción del avance neto (en metros) que va en el sentido del shape, sobre los pings a <= tol_m.
    1.0 = todo hacia adelante; 0.0 = el coche recorre el shape al revés. Sin información devuelve 1.0.
    """
    d = np.asarray(dists, dtype=np.float64)[np.asarray(perps) <= tol_m]
    if len(d) < 2:
        return 1.0
    steps = np.diff(d)
    mag = np.abs(steps)
    moving = (mag >= STEP_MOVING_M) & (mag <= STEP_JUMP_M)
    fwd = float(steps[moving & (steps > 0)].sum())
    bwd = float(-steps[moving & (steps < 0)].sum())
    total = fwd + bwd
    return fwd / total if total > 0 else 1.0


def _as_tuple(p):
    return (p["ts"], p["lat"], p["lon"]) if isinstance(p, dict) else (p[0], p[1], p[2])


def direction_from_history(pings, shape, tol_m: float = TOL_M) -> "tuple[bool, str | None]":
    """
    Sentido del coche sobre `shape` (regla `trailing_run`). pings: pings del coche en orden cronológico, el ÚLTIMO es el
    actual; cada uno `(ts, lat, lon)` o `{"ts", "lat", "lon"}`. Se usan los de los últimos HISTORY_WINDOW_S respecto del
    actual, proyectados sobre el shape.
    La decisión se toma sobre la RACHA FINAL: los pings consecutivos, terminando en el actual, a <= tol_m del shape. Los
    pings anteriores a la racha (más lejos del shape, p. ej. el coche aún no había entrado al recorrido) no cuentan.
    Se usan todos los pings de la racha: MIN_NEAR_PINGS es el mínimo para opinar, no un tope.
    Devuelve (True, None) si el sentido es hacia adelante, o (False, motivo):
      "sin_sentido"          racha con menos de MIN_NEAR_PINGS, o avance neto de la racha (último menos primero) entre
                             -MIN_NET_FORWARD_M y +MIN_NET_FORWARD_M (coche quieto o historial insuficiente)
      "sentido_incoherente"  `forward_fraction` de la racha < MIN_FORWARD_FRAC, o avance neto <= -MIN_NET_FORWARD_M
                             (retrocede o va al revés)
    """
    ps = [_as_tuple(p) for p in pings]
    if not ps:
        return False, REASON_NO_DIRECTION
    t_now = ps[-1][0]
    ps = [p for p in ps[:-1] if t_now - p[0] <= HISTORY_WINDOW_S and p[0] < t_now] + [ps[-1]]
    run = []
    for _, la, lo in reversed(ps):
        d, perp = shape.project(la, lo)
        if perp > tol_m:
            break
        run.append((d, perp))
    run.reverse()
    if len(run) < MIN_NEAR_PINGS:
        return False, REASON_NO_DIRECTION
    if forward_fraction([x[0] for x in run], [x[1] for x in run], tol_m) < MIN_FORWARD_FRAC:
        return False, REASON_INCOHERENT
    net = run[-1][0] - run[0][0]
    if net <= -MIN_NET_FORWARD_M:
        return False, REASON_INCOHERENT
    if net < MIN_NET_FORWARD_M:
        return False, REASON_NO_DIRECTION
    return True, None


# ── Ex post: recorrido del viaje (solo pipeline; NO es causal) ───────────────
# Qué recorrido tomó el viaje completo. Solo etiqueta y condición de las filas; nunca decide qué pings son válidos.
# Elige entre los recorridos compatibles por AJUSTE (error perpendicular) y, entre los que ajustan igual, por EXTENSIÓN:
# un recorrido que es un tramo de otro (fraccionado, corto) ajusta igual que su madre, y solo los extremos del viaje
# dicen cuál fue.
EQUIV_MEDIAN_BIN_M = 10.0    # ancho del bin del error mediano con que se ordena el ajuste (igual que el criterio anterior)
EQUIV_MEDIAN_M = 10.0        # dos recorridos ajustan igual si su error mediano difiere en <= esto
EQUIV_MEAN_M = 10.0          # ... y su error medio acotado a TOL_M difiere en <= esto
EXT_TIE_M = 100.0            # entre los que ajustan igual, dos recorridos empatan en extensión si difieren en <= esto
TERMINAL_M = 2500.0          # un extremo del viaje informa solo si algún recorrido equivalente empieza (o termina) a <= esto de él (viajes cortados antes de la cabecera)


def _cum_path_m(lats, lons) -> "np.ndarray":
    """Distancia acumulada (m) a lo largo de la secuencia de pings del viaje (aprox. plana)."""
    lats = np.asarray(lats, dtype=np.float64)
    lons = np.asarray(lons, dtype=np.float64)
    dy = np.diff(lats) * M_PER_DEG_LAT
    dx = np.diff(lons) * M_PER_DEG_LAT * np.cos(np.radians((lats[:-1] + lats[1:]) / 2.0))
    return np.concatenate([[0.0], np.cumsum(np.hypot(dx, dy))])


def extent_mismatch_m(dist, valid, shape_length_m: float, trip_cum_m) -> "tuple[float, float]":
    """
    Distancia entre los extremos del viaje y los del recorrido, medida a lo largo del camino: (inicio_m, fin_m).
    `dist`: distancia a lo largo del recorrido de cada ping del viaje (orden cronológico); `valid`: pings compatibles con
    el recorrido; `trip_cum_m`: distancia acumulada del viaje (`_cum_path_m`). En cada extremo suma
      lo que anda el coche fuera del recorrido antes del primer ping compatible (o después del último), más
      lo que queda del recorrido antes de ese ping (`dist[primero]`) (o después: `largo - dist[último]`).
    Cero: el viaje empieza (termina) donde empieza (termina) el recorrido. Sin pings compatibles: (inf, inf).
    """
    idx = np.flatnonzero(np.asarray(valid))
    if len(idx) == 0:
        return float("inf"), float("inf")
    i0, i1 = int(idx[0]), int(idx[-1])
    d = np.asarray(dist, dtype=np.float64)
    ini = float(trip_cum_m[i0]) + max(float(d[i0]), 0.0)
    fin = float(trip_cum_m[-1] - trip_cum_m[i1]) + max(float(shape_length_m) - float(d[i1]), 0.0)
    return ini, fin


def best_trip_shape(lats, lons, shape_indices: dict, tol_m: float = TOL_M, margin_m: float = MARGIN_M,
                    min_compat_frac: float = MIN_COMPAT_FRAC, use_extent: bool = True) -> "tuple[str | None, dict]":
    """
    Recorrido ex post del viaje completo. `shape_indices`: {shape_id: ShapeIndex} de la línea (con `project_many` y
    `total_length_m`). Devuelve (shape_id, info); (None, {}) si no hay recorridos o pings.
    1. Elegibles: los de >= `min_compat_frac` de pings compatibles (`compat_masks`); si ninguno, el de más pings
       compatibles.
    2. Entre los elegibles recorridos hacia adelante (`forward_fraction` >= MIN_FORWARD_FRAC; si ninguno, todos) se
       calcula el ajuste: error perpendicular mediano y error medio acotado a `tol_m`.
    3. Ajustan igual (equivalentes) al mejor los que tienen error mediano a <= `EQUIV_MEDIAN_M` y error medio a
       <= `EQUIV_MEAN_M` del mejor (un recorrido más grueso, p. ej. un fraccionado de pocos puntos, queda unos metros peor).
    4. Entre los equivalentes, extensión (`extent_mismatch_m`), extremo por extremo (inicio y fin del viaje): si algún
       equivalente empieza (o termina) a <= `TERMINAL_M` del extremo del viaje, el extremo informa y fallan los que
       están a > `EXT_TIE_M` del mejor en ese extremo (un recorrido que sigue de largo, o que se queda corto). Si ningún
       recorrido tiene su origen (o fin) cerca, el viaje arrancó (o terminó) a mitad de camino (cortado por un hueco):
       ese extremo no informa y se deja al ajuste. Ganan los que fallan en menos extremos; los empatados los decide el
       ajuste (mediana en bins, luego error medio). Con `use_extent=False` decide solo el ajuste (criterio anterior sin
       el prefiltro de 16 puntos).
    info: median_perp, inicio_m, fin_m, n_equiv, dist, perp, valid del recorrido elegido.
    """
    lats = np.asarray(lats, dtype=np.float64)
    lons = np.asarray(lons, dtype=np.float64)
    if len(lats) == 0 or not shape_indices:
        return None, {}
    proj = {sid: ix.project_many(lats, lons) for sid, ix in shape_indices.items()}
    masks = compat_masks({sid: p for sid, (_, p) in proj.items()}, tol_m, margin_m)
    frac = {sid: float(m.mean()) for sid, m in masks.items()}
    eligible = [sid for sid, f in frac.items() if f >= min_compat_frac] or [max(frac, key=frac.get)]
    rows = []
    for sid in eligible:
        d, p = proj[sid]
        rows.append({"sid": sid, "med": float(np.median(p)), "fwd": forward_fraction(d, p, tol_m),
                     "mean": float(np.minimum(p, tol_m).mean())})
    ok = [r for r in rows if r["fwd"] >= MIN_FORWARD_FRAC]
    pool = ok or rows

    def fit_key(r):
        return (round(r["med"] / EQUIV_MEDIAN_BIN_M), r["mean"])

    best = min(pool, key=fit_key)
    n_equiv = 1
    if use_extent and len(pool) > 1:
        equiv = [r for r in pool if r["med"] <= best["med"] + EQUIV_MEDIAN_M and r["mean"] <= best["mean"] + EQUIV_MEAN_M]
        n_equiv = len(equiv)
        if n_equiv > 1:
            cum = _cum_path_m(lats, lons)
            for r in equiv:
                r["ini"], r["fin"] = extent_mismatch_m(
                    proj[r["sid"]][0], masks[r["sid"]], shape_indices[r["sid"]].total_length_m, cum)
            fallas = {r["sid"]: 0 for r in equiv}
            for lado in ("ini", "fin"):
                lo = min(r[lado] for r in equiv)
                if lo <= TERMINAL_M:
                    for r in equiv:
                        fallas[r["sid"]] += r[lado] > lo + EXT_TIE_M
            menos = min(fallas.values())
            best = min((r for r in equiv if fallas[r["sid"]] == menos), key=fit_key)
    sid = best["sid"]
    dist, perp = proj[sid]
    return sid, {"median_perp": best["med"], "inicio_m": best.get("ini"),
                 "fin_m": best.get("fin"), "n_equiv": n_equiv,
                 "dist": dist, "perp": perp, "valid": masks[sid]}
