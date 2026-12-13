import numpy as np
import math
from red.geometria import ShapeGeo, haversine_m

M = 111_320.0
LAT0 = -34.60
LON0 = -58.40

def pt(east_m: float, north_m: float):
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))

# Test 600m (el que pasa)
pts = [pt(x * 50.0, 0.0) for x in range(13)]  # 0 a 600
print("=== Test 600m ===")
shape = ShapeGeo(pts)
print(f"Longitud: {shape.length_m}")

# Calcular puntos medios para 3 celdas de 250m
dists = [125.0, 375.0, 600.0]
lats, lons = shape.latlon_at(np.array(dists))
print(f"Puntos medios:")
for i, (lat, lon) in enumerate(zip(lats, lons)):
    dist_hav = haversine_m(pts[0][0], pts[0][1], lat, lon)
    print(f"  Celda {i}: lat={lat}, lon={lon}, dist_haversine={dist_hav}")

# Test 100m (el que falla)
print("\n=== Test 100m ===")
pts = [pt(x * 50.0, 0.0) for x in range(3)]  # 0, 50, 100
shape = ShapeGeo(pts)
print(f"Longitud: {shape.length_m}")

# El test espera un punto a 125m
# Si interpolamos a 125m, se satura a 100m
dists = [125.0]
lats, lons = shape.latlon_at(np.array(dists))
print(f"latlon_at(125): lat={lats[0]}, lon={lons[0]}")
dist_hav = haversine_m(pts[0][0], pts[0][1], lats[0], lons[0])
print(f"dist_haversine desde inicio: {dist_hav}")

# ¿Qué pasa si interpolamos a 100m?
dists = [100.0]
lats, lons = shape.latlon_at(np.array(dists))
print(f"latlon_at(100): lat={lats[0]}, lon={lons[0]}")
dist_hav = haversine_m(pts[0][0], pts[0][1], lats[0], lons[0])
print(f"dist_haversine desde inicio: {dist_hav}")
