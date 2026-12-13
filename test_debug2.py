import numpy as np
import math
from red.geometria import ShapeGeo, polyline_length_m

M = 111_320.0
LAT0 = -34.60
LON0 = -58.40

def pt(east_m: float, north_m: float):
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))

# Test 1500m
pts = [pt(x * 50.0, 0.0) for x in range(31)]  # 0 a 1500
print(f"Número de puntos: {len(pts)}")
shape = ShapeGeo(pts)
print(f"Longitud ShapeGeo: {shape.length_m}")
print(f"Longitud polyline: {polyline_length_m(pts)}")
print(f"ceil(1500/250) = {math.ceil(1500/250)}")
print(f"ceil(L/250) = {math.ceil(shape.length_m / 250)}")

# Test 1000m
pts = [pt(x * 50.0, 0.0) for x in range(21)]  # 0 a 1000
shape = ShapeGeo(pts)
print(f"\nPara 1000m:")
print(f"Longitud ShapeGeo: {shape.length_m}")
print(f"ceil(1000/250) = {math.ceil(1000/250)}")
print(f"ceil(1000/500) = {math.ceil(1000/500)}")
print(f"ceil(L/250) = {math.ceil(shape.length_m / 250)}")
print(f"ceil(L/500) = {math.ceil(shape.length_m / 500)}")

# Test 100m
pts = [pt(x * 50.0, 0.0) for x in range(3)]  # 0, 50, 100
shape = ShapeGeo(pts)
print(f"\nPara 100m:")
print(f"Longitud ShapeGeo: {shape.length_m}")
print(f"ceil(100/250) = {math.ceil(100/250)}")
print(f"ceil(L/250) = {math.ceil(shape.length_m / 250)}")
