# red/recorrido

Servicio de identificación de recorrido (contenedor): importa el paquete `red`, lee cada lote del caché y devuelve el `recorrido` de cada coche (candidatos con `p`, `sentido` y `d_m`). Por dentro puede ser reglas, un prior de ramal o un modelo; la app no lo sabe.

- **Tarea que lo llena:** F1.7 (contrato en F1.4).
- **Límites:** corre en la red interna del Compose, nunca expuesto; el caché le habla solo por HTTP interno. Sin credenciales.
