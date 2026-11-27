# services/cache

Caché de flota (`flota-historial`): único consumidor de la API CABA (una consulta por lote de 60 s), historial de 20 min por coche, publicación por línea y para toda la flota. Identifica con `packages/identificacion`, adjunta el `estado` que le da el servicio de estado y es dueño de la versión activa del paquete.

- **Tarea que lo llena:** F2.1 (despliegue en F2.2).
- **Límites:** es uno de los dos únicos lugares con credenciales de CABA. Habla con el servicio de estado solo por HTTP interno. Sin CuandoSubo. No importa nada de `red/`.
