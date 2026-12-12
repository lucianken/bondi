# Spec: cliente del caché (servicio de historial de flota)

Parte: **producto** (única fuente de datos en vivo) y **laboratorio** (primera fuente, con vuelta directa a la API CABA). En `packages/core` (`servicio`: sin DOM, con fetch, reloj, azar y timers inyectables). El servicio es el caché de `services/cache`; entrega el lote descripto en el contrato "Lote del caché".

## Interruptor y origen

- En el producto el dato en vivo viene solo del caché; no hay modo apagado ni otra fuente. La URL base del caché sale de la config de la app. (En la app actual: `public/config/servicio.json` `{"base": ...}`; ver `no-portado.md`.)
- Si el lote trae un `paquete` distinto del que tiene el teléfono, la app baja ese paquete antes de volver a predecir (mientras tanto muestra posiciones sin ETA).

## Arranque en caliente

Al abrir, en paralelo, `flota.json` una vez y `linea/<N>.json` de las favoritas y recientes (sin repetir; favoritas tope 12, recientes 8). Sin `localStorage` baja solo `flota.json`. Un pedido por línea en vuelo a la vez (el de arranque y el de apertura de la línea se comparten). La app espera la config antes del primer `route()`.

## Reuso

- Elegir línea: si `linea/<N>` se pidió hace menos de 60 s se usa lo cargado; si no, se pide.
- Elegir una parada o un punto no pide nada salvo que lo cargado tenga 60 s o más.
- Si la línea no estaba cargada y `flota.json` (de menos de 180 s) la trae, sus coches se dibujan ya (solo marcadores) mientras llega `linea/<N>`.

## Cadencia

- Próximo pedido en `proximoLote` + 2–5 s al azar (a propósito, para no pedir antes de que el servicio publique y que Cloudflare reparta el documento viejo), nunca antes de 20 s ni después de 90 s desde el inicio del pedido anterior.
- Si la respuesta repite el lote (`lote`, o `snapshotTs` si falta), reintento a los 10 s, hasta 2 veces seguidas; después vuelve a la cadencia.
- Sin `proximoLote`, cada `REFRESH_MS` (30 s).
- Pestaña oculta: no se pide.
- `serverTime` y `proximoLote` se aceptan en segundos o milisegundos.

## Caché caído, lento o viejo

- **Producto**: si el servicio falla (red, HTTP, forma inválida), tarda más de 5 s (`LINE_TIMEOUT_MS` = 5000; `flota.json` 10 s) o el dato tiene `serverTime − snapshotTs` > 180 s: se muestra el último dato atenuado con su antigüedad, se deja de anunciar ETA pasados `maxPingAgeS` y se reintenta con espera creciente. Nunca se llama a otra fuente. El dato viejo no queda como "cargado".
- **Laboratorio**: en esos mismos casos la app vuelve a la API del laboratorio (`services/lab-api`, equivalente a `/api/vehicles` de la app actual, con los derivados que pueda calcular el servidor de esa API). Cada ciclo prueba el servicio primero: cuando vuelve, se vuelve a él. `window.__app.source()` (solo tests) dice `servicio` o `caba`. Esta vuelta está detrás de una opción que solo activa el laboratorio.

## Sin historial en la app

El lote no trae historial de pings. El servidor guarda el historial de cada coche (**4 h**, decisión del usuario del 2026-12-08: el filtro de ramal usa la memoria del viaje anterior, con 2 h recupera el 61 % de su ganancia y con 4 h el 72 %; antes «al menos 20 min») y lo procesa ahí. La app usa, por coche, el último ping, el `recorrido` y los derivados ya calculados (rumbo, velocidad observada sobre el recorrido); no guarda posiciones anteriores ni en memoria ni en `localStorage`. Con una sola descarga la app tiene todo para predecir: no hay "primer minuto ciego" del lado de la app. `snapshotTs` de cada coche = `snapshotTs` de la respuesta (máximo `ts` del lote) → `ts_age_s` como en entrenamiento.

## Campos del coche

Forma del coche en el lote: `id` (string), `interno`, `plate`, `lat`, `lon`, `ts`, `snapshotTs`, `speedKmh`, `agency`, `recorrido`, el rumbo del coche y la velocidad observada sobre el recorrido (los dos últimos, calculados en el servidor; nombres, unidades y forma exactos: campo a definir en F1.4). Reglas del adaptador:

- Acepta los nombres de la API CABA como alternativa: `vehicle_id`, `latitude`, `longitude`, `timestamp`, `license_plate`/`patente`, `speed` en m/s → km/h (`speedKmh = round(_speed*3.6)`).
- Sin posición válida (ausente, 0,0, fuera de rango) se descarta.
- `agency` solo si el servicio manda un string (si no, el popup no muestra empresa).
- La respuesta se normaliza a `{line, fetchedAt = snapshotTs·1000, serverTime (ms), stale, lote, proximoLote (s), snapshotTs (s), vehicles}`.
- Posiciones: se descartan las que están fuera del bbox AMBA (ver `identificacion.md`).
- `Cache-Control: no-store` en las posiciones del caché hacia la app: las posiciones no se cachean en el teléfono ni en el CDN más allá del documento del lote.

## Consola (solo laboratorio)

"Todas las empresas" baja `flota.json` (columnar) y se reutiliza el del arranque si tiene menos de 30 s; "Actualizar" lo vuelve a pedir. Si falla, tarda o está viejo, sigue con la API del laboratorio (global, y de ahí por agencia). Ver `consola.md`.

## Tests de referencia

`servicio.test.js` (apagado sin pedidos, arranque, reuso < 60 s, cadencia y límites 20/90 s, reintentos acotados, vuelta por fallo/lentitud/dato viejo y retorno, mapeo de campos) y `servicio.spec.js` (servicio falso interceptado en `http://servicio.test/v1/`; relojes con `page.clock`; incluye `recorrido` del servicio → coche con sentido confirmado en vez de provisional, y consola). Ver `tests.md`.

## Forma del lote para la línea

`{line, fetchedAt(ms), serverTime(ms), stale, vehicles:[{id, interno, plate?, lat, lon, ts?(s), snapshotTs?(s), speedKmh?, agency, recorrido, rumbo y velocidad observada (campos a definir en F1.4)}]}` más `paquete`, `lote`, `proximoLote`, `snapshotTs`; `snapshotTs` = máximo `ts` de la descarga de la que sale el coche, ausente si ningún coche trae `ts`. En la app actual el dato salía de `/api/vehicles?line=N` y la vuelta a él es la del laboratorio.
