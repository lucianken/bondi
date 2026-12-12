"""Proyección vectorizada de muchos puntos sobre un recorrido, y caché de proyecciones entre lotes.

`proyectar(shape, lat, lon)` da, punto por punto, exactamente lo mismo que
`path_reference.Shape.project` (misma
fórmula, mismo orden de operaciones y el mismo desempate `PROJECT_TIE_M`), para N puntos a la vez.

`CacheProyecciones` guarda la proyección de cada posición sobre todos los recorridos de su línea,
para no volver a
proyectar los pings que ya se vieron en lotes anteriores (requisito de tiempo de F1.7). Es solo una
optimización: el
resultado no depende de lo que tenga guardado (un servicio recién arrancado da lo mismo, más lento).
"""

from __future__ import annotations

import numpy as np

from red import path_reference as PR

_ELEMENTOS_POR_BLOQUE = 2_000_000  # puntos × segmentos por bloque (acota la memoria temporal)


def proyectar(sh: PR.Shape, lat, lon) -> tuple[np.ndarray, np.ndarray]:
    """(d_m, perp_m) de cada punto sobre el recorrido: arrays (N,), iguales a `sh.project(lat[i],
    lon[i])`."""
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    n = len(lat)
    d_out, p_out = np.empty(n), np.empty(n)
    nseg = max(1, len(sh.ab_x))
    paso = max(1, _ELEMENTOS_POR_BLOQUE // nseg)
    p = sh.pts
    den = np.where(sh.valid, sh.ab_dot, 1.0)
    for a in range(0, n, paso):
        la, lo = lat[a : a + paso, None], lon[a : a + paso, None]
        ap_y = (la - p[None, :-1, 0]) * sh.mpd
        ap_x = (lo - p[None, :-1, 1]) * sh.mlon[None, :]
        t = np.where(sh.valid[None, :], (ap_x * sh.ab_x + ap_y * sh.ab_y) / den, 0.0)
        t = np.clip(t, 0.0, 1.0)
        dy = ap_y - t * sh.ab_y
        dx = ap_x - t * sh.ab_x
        perp = np.sqrt(dx * dx + dy * dy)
        mn = perp.min(axis=1, keepdims=True)
        i = np.argmax(perp <= mn + PR.PROJECT_TIE_M, axis=1)
        r = np.arange(len(i))
        d_out[a : a + paso] = sh.cum[i] + t[r, i] * sh.seg_len[i]
        p_out[a : a + paso] = perp[r, i]
    return d_out, p_out


class CacheProyecciones:
    """Proyecciones ya hechas, por línea: {(lat, lon): (d (n_shapes,), perp (n_shapes,))}, en el
    orden de los recorridos
    de la línea en el paquete. `podar()` descarta lo que no se pidió desde la poda anterior (pings
    que salieron de la
    ventana de historial)."""

    def __init__(self):
        self._root = None
        self._lineas: dict[str, dict] = {}
        self._usados: dict[str, set] = {}
        self.proyectados = 0  # puntos proyectados (para medir cuánto se reusó)
        self.reusados = 0

    def tabla(self, bundle: PR.Bundle, line: str, lat, lon) -> dict:
        """Tabla de la línea con todas las posiciones pedidas ya proyectadas."""
        if self._root != bundle.root:
            self._root, self._lineas, self._usados = bundle.root, {}, {}
        tab = self._lineas.setdefault(line, {})
        usados = self._usados.setdefault(line, set())
        claves = list(dict.fromkeys(zip(lat, lon, strict=True)))
        nuevas = [k for k in claves if k not in tab]
        usados.update(claves)
        self.reusados += len(claves) - len(nuevas)
        if nuevas:
            self.proyectados += len(nuevas)
            la = np.array([k[0] for k in nuevas], dtype=np.float64)
            lo = np.array([k[1] for k in nuevas], dtype=np.float64)
            shapes = list(bundle.lines[line].values())
            D = np.empty((len(nuevas), len(shapes)))
            P = np.empty((len(nuevas), len(shapes)))
            for j, sh in enumerate(shapes):
                D[:, j], P[:, j] = proyectar(sh, la, lo)
            for k, key in enumerate(nuevas):
                tab[key] = (D[k], P[k])
        return tab

    def podar(self) -> None:
        for line in list(self._lineas):
            usados = self._usados.get(line, set())
            tab = self._lineas[line]
            for k in [k for k in tab if k not in usados]:
                del tab[k]
            if not tab:
                del self._lineas[line]
            self._usados[line] = set()


class ShapeProyectado:
    """Recorrido que responde `project` desde la tabla de la caché (y, si falta la posición,
    proyectando). Expone `id`,
    `pts`, `mpd` y `stops_m` como `path_reference.Shape`, así las reglas de `geo_assign` lo aceptan
    tal cual."""

    __slots__ = ("_sh", "_k", "_tab", "id", "pts", "mpd", "stops_m")

    def __init__(self, sh: PR.Shape, k: int, tab: dict):
        self._sh, self._k, self._tab = sh, k, tab
        self.id, self.pts, self.mpd, self.stops_m = sh.id, sh.pts, sh.mpd, sh.stops_m

    def project(self, lat: float, lon: float) -> tuple[float, float]:
        r = self._tab.get((lat, lon))
        if r is None:
            return self._sh.project(lat, lon)
        return float(r[0][self._k]), float(r[1][self._k])


class _LineasProyectadas:
    """Lo mínimo de `Bundle` que usa `recorrido_coche`: `.lines` con una sola línea de
    `ShapeProyectado`."""

    def __init__(self, line: str, shapes: dict):
        self.lines = {line: shapes}


def paquete_proyectado(bundle: PR.Bundle, line: str, tab: dict) -> _LineasProyectadas:
    shapes = {
        sid: ShapeProyectado(sh, k, tab) for k, (sid, sh) in enumerate(bundle.lines[line].items())
    }
    return _LineasProyectadas(line, shapes)
