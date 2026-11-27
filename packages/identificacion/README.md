# packages/identificacion

Aplica `LABEL_LINE_MAP` a cada coche: la línea sale solo del sufijo del label. Nunca de `route_id`, `trip_id` ni `start_time`.

- **Tarea que lo llena:** F2.1 (portado desde `lib/` y `js/labelLineMapUtil.js` de `proyectoconsola`, ver F0.4).
- **Límites:** lo usan `services/cache` y `services/lab-api`; no lo importa `apps/`. No importa nada de `red/`: el mapa llega dentro del paquete activo. Sin variables de entorno ni credenciales.
