# red/python/red

Paquete `red`: asignación, sentido, carga de recorridos y del map, entradas del modelo y referencia de inferencia. Cada regla existe una sola vez, acá; el servicio de identificación de recorrido y `prediccion colectivos` importan este mismo código.

- **Tarea que lo llenó:** F1.5 (porte desde `prediccion colectivos`, ver F0.4). Módulos y su origen: `red/python/README.md`.
- **Límites:** solo librería estándar y dependencias declaradas en `red/python/pyproject.toml` (los extras, con import diferido). Lo verifica `tools/chequeo_imports.py`.
