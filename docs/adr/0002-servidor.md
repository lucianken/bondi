# 0002. Servidor

**Estado: aprobada (2026-11-27)**

## Contexto

Hoy cada usuario hace que una función de Vercel consulte la API CABA en cada actualización (`/api/vehicles`, `/api/fleet`, sin caché). Con 1.000 usuarios son 1.000 consultas a CABA por ciclo (SPEC del servicio de historial, §1). La API ya cayó una vez (2026-10-15 → 2026-11-10).

El producto necesita:

- Un único consumidor de la API CABA (el caché), que guarda historial por coche: **4 h** (decisión del usuario, 2026-12-08; antes «al menos 20 min», ampliable si el servicio de identificación lo pedía, decisión del 2026-11-27). Motivo: el filtro de ramal usa la memoria del viaje anterior; con 2 h se recupera el 61 % de su ganancia y con 4 h el 72 % (`prediccion colectivos/experiments/ramal_bayes/v2/INFORME.md`). Sin historial, el primer minuto es ciego: con 1 ping, MAE del próximo coche 230 s contra 99 s con 2 o más. El historial es procesamiento del servidor: no viaja a la app.
- Un servicio de identificación de recorrido en Python (ADR 0006) que importa el paquete `red`, y una API del laboratorio.
- Que el costo no crezca con los usuarios.

Decisión del usuario, 2026-11-27: el servidor da posiciones, recorridos y lo necesario para predecir; si se cae, está caído todo. El caché actual (`flota-historial`) corre en VMagente, un equipo de la casa; el objetivo 3 del roadmap prohíbe que el producto dependa de equipos de la casa.

Vercel Hobby (gratis) no permite uso comercial, y el producto va a tener publicidad a partir de 3.000 usuarios activos por mes.

## Decisión

- Un servidor pago, chico, con Docker Compose: caché (`services/cache`), servicio de identificación de recorrido (`red/recorrido/`) y API del laboratorio (`services/lab-api`).
- Cloudflare delante. Ningún puerto abierto más que el del proxy o túnel. El caché habla con el servicio de identificación de recorrido solo por HTTP interno del Compose, nunca expuesto.
- Despliegue automático desde la CI al publicar una versión.
- El producto web es 100 % estático, en un hosting que permita uso comercial. Sin funciones propias.
- Disponibilidad: reinicio automático, estado en disco, `stale-if-error` en Cloudflare. Con el caché caído, la app muestra el último dato atenuado con su antigüedad y no llama a otra fuente.
- Si las caídas medidas lo piden: un segundo servidor completo, no una vuelta desde el producto.

## Alternativas descartadas

- **Cloudflare Workers + Durable Objects:** hay que reescribir el escritor del caché, y el servicio de identificación de recorrido es Python (importa `red`); no corre en Workers.
- **Vercel:** el plan gratis no permite uso comercial y no resuelve el estado (el historial de 4 h y el servicio de identificación de recorrido necesitan proceso persistente).
- **Seguir en VMagente:** depende de un equipo de la casa, contra el objetivo 3.

## Consecuencias

- Gana: un solo consumidor de CABA (el volumen hacia CABA no crece con los usuarios), el servicio de identificación de recorrido corre donde corre el caché, costo fijo.
- Cuesta: un servidor pago por mes.
- Riesgo: punto único de falla. Aceptado por el usuario. Mitigación: F2.1, F2.4 (monitoreo), segundo servidor si hace falta.
- A verificar en F2.7: términos de la API Transporte CABA (uso comercial, límites de pedidos). No se afirma nada de ellos acá.
- Mantenimiento manual: ninguno previsto. El pago mensual del servidor y el dominio son recurrentes; si el proveedor exige renovar algo a mano (tarjeta, certificado), se dice en la spec de F2.2 como contra y se propone cómo automatizarlo.

## Tareas que dependen de ella

F2.2 (explícita). Por cadena: F2.4, F2.6, F5.1, F5.2.
