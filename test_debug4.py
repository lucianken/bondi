import numpy as np
from red.geometria import ShapeGeo, haversine_m

LAT0 = -34.60
LON0 = -58.40

# Curva senoidal del test
th = np.linspace(0, 3, 100)
pts = [
    (
        LAT0 + 0.01 * np.sin(t),
        LON0 + 0.01 * t + 0.005 * np.cos(2 * t),
    )
    for t in th
]

shape = ShapeGeo(pts)
print(f"Longitud de la curva: {shape.length_m}")
print(f"Cantidad de puntos: {len(pts)}")

import math
base_m = 250.0
n_cells = max(1, math.ceil(shape.length_m / base_m))
print(f"Cantidad de celdas: {n_cells}")

# Calcular distancias
dists = [min((k + 0.5) * base_m, shape.length_m) for k in range(n_cells)]
print(f"Distancias: {dists}")

# Interpolar
lats, lons = shape.latlon_at(np.array(dists))

# Verificar distancia mínima a algún punto del recorrido
for i, (lat, lon) in enumerate(zip(lats, lons)):
    dist_min = min(haversine_m(lat, lon, p[0], p[1]) for p in pts)
    print(f"Celda {i} en dist={dists[i]}: lat={lat}, lon={lon}, dist_min={dist_min}")
