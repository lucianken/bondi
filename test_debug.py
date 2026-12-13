import numpy as np
import math
from red.geometria import ShapeGeo, polyline_length_m

# Test caso de 100m
M = 111_320.0
LAT0 = -34.60
LON0 = -58.40

def pt(east_m: float, north_m: float):
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))

# Recorrido de 100m
pts = [pt(x * 50.0, 0.0) for x in range(3)]  # 0, 50, 100
print(f"Puntos: {pts}")

shape = ShapeGeo(pts)
print(f"Longitud ShapeGeo: {shape.length_m}")
print(f"Longitud polyline: {polyline_length_m(pts)}")

# Probar latlon_at
print(f"latlon_at(125): {shape.latlon_at(125)}")
print(f"latlon_at(50): {shape.latlon_at(50)}")
print(f"latlon_at(100): {shape.latlon_at(100)}")
