# red/datos

Datos fuente de la red: `LABEL_LINE_MAP`, pendientes y su ciclo de resolución, recorridos, paradas, volcados de OSM, changelog de recorridos y los scripts que los generan. Fuente única para el modelo, el servicio de identificación de recorrido y la app (la app solo los recibe dentro del paquete).

- **Tareas que lo llenan:** F1.2 (`LABEL_LINE_MAP`) y F1.3 (recorridos y paradas), ambas en el corte (F3.8). Hasta entonces la fuente es `proyectoconsola`: dos fuentes vivas a la vez es el error de la 42.
- **Límites:** ni `apps/` ni `packages/` importan de acá.

## Hoy

- `calidad_por_linea.json`: fuente de la habilitación y la calidad por línea (P3 de `docs/porte.md`, 2026-12-12). La tomó de `proyectoconsola/public/config/prediccion.json` (`enabledLines`); `activeModel` ya no existe. El armado del paquete la copia a `calidad.json`. Hasta el corte, `proyectoconsola` sigue leyendo su `prediccion.json`: un cambio de habilitación o de calidad se hace en los dos archivos.
