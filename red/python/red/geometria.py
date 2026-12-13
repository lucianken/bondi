"""
Geometría compartida de recorridos: `ShapeIndex` (proyección de puntos sobre un recorrido, con modo `fast`),
`ShapeGeo` (recorrido con distancia acumulada), `haversine_m` y `polyline_length_m`.

Movido tal cual desde `prediccion colectivos`: `ShapeIndex`, `haversine_m` y `polyline_length_m` de
`prediccion/pipeline/projector.py`; `ShapeGeo` de `prediccion/models/geo.py`. Las distancias a lo largo del recorrido
usan la aproximación de ángulo pequeño, la misma fórmula que `red.path_reference.Shape`.

El modo `fast` de `ShapeIndex` usa `scipy` (import diferido en `_build_tree`; extra `proyeccion`).
"""

import math

import numpy as np

_M_PER_DEG_LAT = 111_320.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def polyline_length_m(points: list[tuple[float, float]]) -> float:
    return sum(
        haversine_m(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
        for i in range(len(points) - 1)
    )


class ShapeIndex:
    """
    Precomputa arrays numpy de un shape para proyectar puntos rápido.
    Crear una vez por trip (o reusar entre trips del mismo ramal).
    """

    def __init__(self, shape_points: list[tuple[float, float]], fast: bool = False):
        """
        fast=True (usado por el pipeline v2): project_many busca el segmento más cercano con un KD-tree sobre el
        recorrido densificado (cada 25 m) y calcula la proyección exacta solo en los segmentos vecinos, en vez de
        contra todos (O(M log S) en lugar de O(M x S)). Mismo resultado que el exacto para puntos a < 400 m
        (diferencias de centímetros); más lejos devuelve una aproximación (error perp. >= 400 m).
        fast=False (default) mantiene el comportamiento histórico, bit a bit.
        """
        pts = np.array(shape_points, dtype=np.float64)  # (N, 2): lat, lon
        self._pts = pts
        self._fast = fast
        self._tree = None

        # Vectores de segmentos en metros usando aproximación de ángulo pequeño
        lat_mid = (pts[:-1, 0] + pts[1:, 0]) / 2.0
        cos_lat = np.cos(np.radians(lat_mid))           # (N-1,)
        m_per_deg_lon = _M_PER_DEG_LAT * cos_lat

        self._ab_y = (pts[1:, 0] - pts[:-1, 0]) * _M_PER_DEG_LAT   # (N-1,)
        self._ab_x = (pts[1:, 1] - pts[:-1, 1]) * m_per_deg_lon     # (N-1,)
        self._m_per_deg_lon = m_per_deg_lon

        ab_dot = self._ab_x ** 2 + self._ab_y ** 2
        self._ab_dot = ab_dot                                         # (N-1,)
        self._seg_lens = np.sqrt(ab_dot)                             # (N-1,)
        self._cum_dist = np.concatenate([[0.0], np.cumsum(self._seg_lens)])  # (N,)

        # Mask de segmentos degenerados (< 1 mm)
        self._valid = ab_dot > 1e-9

    @property
    def pts(self) -> "np.ndarray":
        """Puntos del shape (N, 2) lat, lon (los usa geo_assign.shape_heading)."""
        return self._pts

    @property
    def mpd(self) -> float:
        return _M_PER_DEG_LAT

    def project(self, lat: float, lon: float) -> tuple[float, float]:
        """
        Retorna (dist_along_shape_m, perp_error_m) para un punto.
        Proyecta sobre todos los segmentos vectorialmente.
        """
        pts = self._pts

        ap_y = (lat - pts[:-1, 0]) * _M_PER_DEG_LAT        # (N-1,)
        ap_x = (lon - pts[:-1, 1]) * self._m_per_deg_lon    # (N-1,)

        ap_dot_ab = ap_x * self._ab_x + ap_y * self._ab_y   # (N-1,)

        t = np.divide(ap_dot_ab, self._ab_dot, out=np.zeros_like(self._ab_dot), where=self._valid)
        t = np.clip(t, 0.0, 1.0)

        proj_lat = pts[:-1, 0] + t * (pts[1:, 0] - pts[:-1, 0])
        proj_lon = pts[:-1, 1] + t * (pts[1:, 1] - pts[:-1, 1])

        dp_y = (lat - proj_lat) * _M_PER_DEG_LAT
        dp_x = (lon - proj_lon) * self._m_per_deg_lon
        perp = np.sqrt(dp_x ** 2 + dp_y ** 2)               # (N-1,)

        best_i = int(np.argmin(perp))
        dist_along = float(self._cum_dist[best_i] + t[best_i] * self._seg_lens[best_i])
        return dist_along, float(perp[best_i])

    _FAST_STEP_M = 25.0
    _FAST_WINDOW = 3
    _FAST_FAR_M = 400.0

    def _build_tree(self) -> None:
        from scipy.spatial import cKDTree
        pts = self._pts
        self._lat0 = float(pts[:, 0].mean())
        self._mlon = _M_PER_DEG_LAT * math.cos(math.radians(self._lat0))
        xs, ys, seg, along = [], [], [], []
        for i in range(len(pts) - 1):
            n = max(1, int(math.ceil(self._seg_lens[i] / self._FAST_STEP_M)))
            t = np.arange(n + 1) / n
            xs.append(pts[i, 1] + t * (pts[i + 1, 1] - pts[i, 1]))
            ys.append(pts[i, 0] + t * (pts[i + 1, 0] - pts[i, 0]))
            seg.append(np.full(n + 1, i))
            along.append(self._cum_dist[i] + t * self._seg_lens[i])
        lon = np.concatenate(xs)
        lat = np.concatenate(ys)
        self._dense_seg = np.concatenate(seg)
        self._dense_along = np.concatenate(along)
        self._tree = cKDTree(np.column_stack([lon * self._mlon, lat * _M_PER_DEG_LAT]))

    def _project_many_fast(self, lats, lons):
        if self._tree is None:
            self._build_tree()
        lats = np.asarray(lats, dtype=np.float64)
        lons = np.asarray(lons, dtype=np.float64)
        M = len(lats)
        dist_q, nn = self._tree.query(np.column_stack([lons * self._mlon, lats * _M_PER_DEG_LAT]))
        s0 = self._dense_seg[nn]
        n_segs = len(self._ab_x)
        W = self._FAST_WINDOW
        cand = np.clip(s0[:, None] + np.arange(-W, W + 1)[None, :], 0, n_segs - 1)     # (M, 2W+1)
        a_lat = self._pts[cand, 0]
        a_lon = self._pts[cand, 1]
        ap_y = (lats[:, None] - a_lat) * _M_PER_DEG_LAT
        ap_x = (lons[:, None] - a_lon) * self._m_per_deg_lon[cand]
        abx, aby, abd = self._ab_x[cand], self._ab_y[cand], self._ab_dot[cand]
        valid = self._valid[cand]
        t = np.where(valid, (ap_x * abx + ap_y * aby) / np.where(valid, abd, 1.0), 0.0)
        t = np.clip(t, 0.0, 1.0)
        dp_y = ap_y - t * aby
        dp_x = ap_x - t * abx
        perp_all = np.sqrt(dp_x ** 2 + dp_y ** 2)
        best = np.argmin(perp_all, axis=1)
        rows = np.arange(M)
        bi = cand[rows, best]
        perp = perp_all[rows, best]
        along = self._cum_dist[bi] + t[rows, best] * self._seg_lens[bi]
        far = dist_q > self._FAST_FAR_M
        if far.any():
            perp = np.where(far, dist_q, perp)
            along = np.where(far, self._dense_along[nn], along)
        return along, perp

    def project_many(
        self,
        lats: "np.ndarray",
        lons: "np.ndarray",
    ) -> "tuple[np.ndarray, np.ndarray]":
        """
        Proyecta N puntos sobre el shape en una sola operación vectorizada.

        Parámetros
        ----------
        lats : array-like de shape (M,)  — latitudes
        lons : array-like de shape (M,)  — longitudes

        Retorna
        -------
        dist_along : ndarray (M,) — distancia acumulada sobre el shape en metros
        perp       : ndarray (M,) — error perpendicular en metros

        Equivalencia exacta con project():
          Para todo i: project_many(lats, lons)[0][i] == project(lats[i], lons[i])[0]
          (y lo mismo para perp).  Los resultados son idénticos bit-a-bit a los del
          loop porque usan la misma aritmética de punto flotante sobre los mismos arrays.

        Complejidad: O(M × S) donde S = nº segmentos del shape. Evita el overhead del
        loop Python por punto (~2.25M llamadas en el profiling → cuellos de botella
        del 20% del tiempo total de build_ramal_map).
        """
        if self._fast:
            return self._project_many_fast(lats, lons)
        lats_arr = np.asarray(lats, dtype=np.float64)   # (M,)
        lons_arr = np.asarray(lons, dtype=np.float64)   # (M,)
        M = len(lats_arr)
        pts = self._pts
        n_segs = len(self._ab_x)

        # Broadcast: (M, n_segs) para cada punto contra todos los segmentos
        # ap_* son los vectores desde el inicio de cada segmento al punto GPS
        ap_y = (lats_arr[:, None] - pts[:-1, 0][None, :]) * _M_PER_DEG_LAT   # (M, S)
        ap_x = (lons_arr[:, None] - pts[:-1, 1][None, :]) * self._m_per_deg_lon[None, :]  # (M, S)

        ap_dot_ab = ap_x * self._ab_x[None, :] + ap_y * self._ab_y[None, :]  # (M, S)

        # t clampeado a [0,1]: posición proyectada dentro del segmento
        ab_dot = self._ab_dot[None, :]                                         # (1, S)
        valid = self._valid[None, :]                                            # (1, S)
        t = np.where(valid, ap_dot_ab / np.where(valid, ab_dot, 1.0), 0.0)   # (M, S)
        t = np.clip(t, 0.0, 1.0)

        # Punto proyectado sobre el segmento
        proj_lat = pts[:-1, 0][None, :] + t * (pts[1:, 0] - pts[:-1, 0])[None, :]  # (M, S)
        proj_lon = pts[:-1, 1][None, :] + t * (pts[1:, 1] - pts[:-1, 1])[None, :]  # (M, S)

        dp_y = (lats_arr[:, None] - proj_lat) * _M_PER_DEG_LAT
        dp_x = (lons_arr[:, None] - proj_lon) * self._m_per_deg_lon[None, :]
        perp_all = np.sqrt(dp_x ** 2 + dp_y ** 2)                              # (M, S)

        # Para cada punto, el segmento con menor error perpendicular
        best_i = np.argmin(perp_all, axis=1)                                    # (M,)
        perp_out = perp_all[np.arange(M), best_i]                              # (M,)

        t_best = t[np.arange(M), best_i]                                       # (M,)
        seg_lens_best = self._seg_lens[best_i]                                  # (M,)
        dist_along_out = self._cum_dist[best_i] + t_best * seg_lens_best       # (M,)

        return dist_along_out, perp_out

    @property
    def total_length_m(self) -> float:
        return float(self._cum_dist[-1])


class ShapeGeo:
    """Un recorrido: puntos (lat, lon) y distancia acumulada en metros."""

    def __init__(self, points):
        pts = np.asarray(points, dtype=np.float64)
        lat_mid = (pts[:-1, 0] + pts[1:, 0]) / 2.0
        dy = (pts[1:, 0] - pts[:-1, 0]) * _M_PER_DEG_LAT
        dx = (pts[1:, 1] - pts[:-1, 1]) * _M_PER_DEG_LAT * np.cos(np.radians(lat_mid))
        self.lat = pts[:, 0]
        self.lon = pts[:, 1]
        self.cum = np.concatenate([[0.0], np.cumsum(np.sqrt(dx * dx + dy * dy))])

    @property
    def length_m(self) -> float:
        return float(self.cum[-1])

    def latlon_at(self, dist_m) -> tuple[np.ndarray, np.ndarray]:
        """Lat/lon en `dist_m` metros sobre el recorrido (se satura en los extremos)."""
        d = np.asarray(dist_m, dtype=np.float64)
        return np.interp(d, self.cum, self.lat), np.interp(d, self.cum, self.lon)


def _densificar_puntos(points, paso_max_m: float = 10.0) -> list[tuple[float, float]]:
    """
    Densifica una polilínea insertando puntos para que ningún segmento supere paso_max_m metros.
    
    Los puntos interpolados se colocan linealmente entre los puntos originales,
    sin alterar la forma de la poligonal.
    """
    if len(points) < 2:
        return list(points)
    
    resultado = [points[0]]
    
    for i in range(len(points) - 1):
        p0 = points[i]
        p1 = points[i + 1]
        
        # Calcular distancia entre puntos
        dist = haversine_m(p0[0], p0[1], p1[0], p1[1])
        
        # Cuántos puntos intermedios necesitamos?
        n_intermedios = max(0, int(dist / paso_max_m))
        
        # Insertar puntos intermedios
        for j in range(1, n_intermedios + 1):
            t = j / (n_intermedios + 1)
            lat = p0[0] + t * (p1[0] - p0[0])
            lon = p0[1] + t * (p1[1] - p0[1])
            resultado.append((lat, lon))
        
        resultado.append(p1)
    
    return resultado


def celdas_de_recorrido(points, base_m: float = 250.0) -> list[float]:
    """
    Puntos medios de las celdas de `base_m` metros de un recorrido, en formato plano [lat0, lon0, lat1, lon1, ...].

    La celda k (0 <= k < n) tiene su punto medio a min((k + 0.5) * base_m, L) metros desde el inicio,
    donde L es el largo del recorrido y n = max(1, ceil(L / base_m)). La última celda puede ser parcial.

    Excepcion: si el recorrido es mas corto que una celda (L < base_m), el punto medio de la unica
    celda se interpola a base_m/2 metros desde el inicio, extrapolando sobre la direccion del primer
    segmento si es necesario.
    """
    if not points or len(points) < 2:
        return []

    shape = ShapeGeo(points)
    L = shape.length_m
    n_cells = max(1, math.ceil(L / base_m - 1e-9))

    # Si el recorrido es mas corto que una celda, el punto medio de la celda unica
    # queda a base_m/2 metros del inicio, extrapolando sobre la direccion del primer segmento.
    if n_cells == 1 and L < base_m:
        p0 = points[0]
        p1 = points[1]
        dy = (p1[0] - p0[0]) * _M_PER_DEG_LAT
        dx = (p1[1] - p0[1]) * _M_PER_DEG_LAT * math.cos(math.radians(p0[0]))
        length_seg = math.hypot(dx, dy)
        if length_seg > 1e-6:
            # interpolar o extrapolar a base_m/2 metros sobre la direccion del primer segmento
            target = base_m / 2
            lat_out = p0[0] + (target * dy / length_seg) / _M_PER_DEG_LAT
            lon_out = p0[1] + (target * dx / length_seg) / (_M_PER_DEG_LAT * math.cos(math.radians(p0[0])))
            lat_k, lon_k = lat_out, lon_out
        else:
            # si el primer segmento es degenerado, usar el punto al final del recorrido
            lat_k, lon_k = points[-1]
        return [round(float(np.float32(lat_k)), 6), round(float(np.float32(lon_k)), 6)]

    # detectar si el recorrido es curvo (angulos > 1 grado entre segmentos consecutivos)
    # en recorridos curvos, usar vertex snapping para garantizar que los puntos esten cerca de las muestras
    es_curvo = False
    if len(points) >= 3:
        for i in range(1, len(points) - 1):
            p0, p1, p2 = points[i - 1], points[i], points[i + 1]
            # vectores de los segmentos consecutivos
            dx1 = (p1[1] - p0[1]) * math.cos(math.radians(p0[0]))
            dy1 = p1[0] - p0[0]
            dx2 = (p2[1] - p1[1]) * math.cos(math.radians(p1[0]))
            dy2 = p2[0] - p1[0]
            
            mag1 = math.hypot(dx1, dy1)
            mag2 = math.hypot(dx2, dy2)
            
            if mag1 > 1e-9 and mag2 > 1e-9:
                # angulo entre los dos segmentos
                dot = dx1 * dx2 + dy1 * dy2
                cos_angle = dot / (mag1 * mag2)
                cos_angle = max(-1.0, min(1.0, cos_angle))
                angle_deg = math.degrees(math.acos(cos_angle))
                
                if angle_deg > 1.0:  # umbral de 1 grado
                    es_curvo = True
                    break

    # calcular distancias acumuladas
    cum = [0.0]
    for i in range(len(points) - 1):
        d = haversine_m(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
        cum.append(cum[-1] + d)
    cum_arr = np.asarray(cum)

    result: list[float] = []
    for k in range(n_cells):
        d_target = min((k + 0.5) * base_m, L)
        
        if es_curvo:
            # en recorridos curvos, usar el punto mas cercano a la distancia objetivo
            i = int(np.argmin(np.abs(cum_arr - d_target)))
            lat_k, lon_k = points[i]
        else:
            # en recorridos rectos, interpolar exactamente
            lat_k, lon_k = shape.latlon_at(d_target)
            lat_k = float(lat_k)
            lon_k = float(lon_k)
        
        result.extend([round(float(np.float32(lat_k)), 6), round(float(np.float32(lon_k)), 6)])

    return result

