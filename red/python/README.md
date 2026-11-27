# red/python

Proyecto Python del paquete `red` (Python 3.13): `pyproject.toml`, tests y herramientas de chequeo. El código del paquete vive en `red/python/red/`.

- **Tarea que lo llena:** F1.5.
- **Herramientas:** `ruff` (lint y formato), `vulture` (código muerto), `pytest`, y `tools/chequeo_imports.py`, que falla si `red` importa algo que no sea librería estándar, `red` mismo o una dependencia declarada en `pyproject.toml`.
- **Límites:** `red` no importa de `prediccion colectivos` ni de `apps/`, `packages/` ni `services/`.
