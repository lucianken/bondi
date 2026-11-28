"""Geometría sintética para los tests: calles rectas alrededor de un punto de Buenos Aires."""

import math

import numpy as np

M = 111_320.0
LAT0 = -34.60
LON0 = -58.50
KM = 3000.0


def pt(east_m: float, north_m: float) -> tuple[float, float]:
    """Punto a `east_m` metros al este y `north_m` al norte de (LAT0, LON0)."""
    return LAT0 + north_m / M, LON0 + east_m / (M * math.cos(math.radians(LAT0)))


def ew(north_m: float, reverse: bool = False, length_m: float = KM) -> list[tuple[float, float]]:
    """Calle este-oeste a `north_m` metros al norte de LAT0, un punto cada 100 m."""
    pts = [pt(x, north_m) for x in np.arange(0, length_m + 1, 100.0)]
    return pts[::-1] if reverse else pts


def ns(east_m: float, north_from: float, north_to: float) -> list[tuple[float, float]]:
    """Calle norte-sur a `east_m` m al este de LON0, de north_from a north_to, cada 100 m."""
    step = 100.0 if north_to > north_from else -100.0
    return [pt(east_m, n) for n in np.arange(north_from, north_to + step / 2, step)]
