# services/lab-api

Vuelta directa a la API CABA, solo para el build del laboratorio (por agencia y global), con la misma identificación y pidiendo el `estado` al servicio de estado. Acceso restringido.

- **Tarea que lo llena:** F2.3.
- **Límites:** el otro lugar, junto con `services/cache`, donde pueden vivir las credenciales de CABA. El producto nunca la usa. No importa nada de `red/`.
