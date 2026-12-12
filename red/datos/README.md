# red/datos

Datos fuente de la red: `LABEL_LINE_MAP`, pendientes y su ciclo de resolución, recorridos, paradas, volcados de OSM, changelog de recorridos y los scripts que los generan. Fuente única para el modelo, el servicio de identificación de recorrido y la app (la app solo los recibe dentro del paquete).

- **Tareas que lo llenan:** F1.2 (`LABEL_LINE_MAP`) y F1.3 (recorridos y paradas), ambas en el corte (F3.8). Hasta entonces la fuente es `proyectoconsola`: dos fuentes vivas a la vez es el error de la 42.
- **Límites:** ni `apps/` ni `packages/` importan de acá.
