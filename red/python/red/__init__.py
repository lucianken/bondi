"""Reglas y referencia de inferencia de la red de bondi.

`__version__` es la versión instalada de `red` (la de `pyproject.toml`); `prediccion colectivos`
la registra en el `meta` de cada dataset y corrida.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("red")
except PackageNotFoundError:  # importado sin instalar (p. ej. desde el árbol de fuentes)
    __version__ = "0+desconocida"
