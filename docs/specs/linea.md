# Spec: pantalla de línea

Parte: **producto** y **laboratorio**, salvo lo marcado. Ruta `#/linea/:n`; acepta `?parada=ID` (elige esa parada al abrir; también sirve como enlace). El mapa se describe en `mapa.md`; la predicción y la lista, en `prediccion.md`.

## Estructura

- **Topbar**: volver, badge de la línea (con su color), empresa. Junto al título, la estrella de favorita (`fav-toggle`, ver `inicio.md`).
- **Mapa** con un recorrido por ramal (tooltip del recorrido: `shortName — nombre`).
- **Hoja inferior** (`#sheet`): en mobile abajo; en desktop, panel lateral de 380 px.
- **Leyenda "Recorridos"** con un checkbox por recorrido. En mobile arranca colapsada y la hoja deja visible la atribución.
- **Hoja sin conteo de coches**: la hoja no muestra cuántos coches hay. La cantidad dibujada queda solo como estado en `#sheet[data-count]` (ausente = todavía nada o falló); los tests esperan ahí que lleguen los coches.
- **Carga**: barra fina arriba de la hoja (`sheet-progress`, sin mover el contenido) y texto para lectores de pantalla (`sheet-status`, `aria-busy` en la hoja) hasta el primer dato.
- **Layout**: los encuadres descuentan la hoja (padding inferior en mobile, derecho en desktop).

## Paradas

- Las paradas del recorrido se dibujan siempre, **sin nombre sobre el mapa** (ni etiqueta permanente ni tooltip al elegir o con el mouse). El nombre sale solo como título de la hoja. El marcador conserva `aria-label` "Parada <nombre>" para teclado y lectores.
- Solo se ocultan con zoom < 12 (`STOPS_MIN_ZOOM` = 12). No hay botón "Paradas".
- Tocar una parada (o foco + Enter) la elige como punto del usuario: punto azul en el mapa, también en líneas sin predicción.
- Si la hoja, al crecer con el encabezado, las líneas o la lista, tapa la parada, un paneo corto la deja a la vista sin cambiar el zoom: solo durante 4 s después del toque (`REVEAL_MS` = 4000), vía `ResizeObserver` de la hoja; con la parada ya a la vista no hay movimiento.

## Encabezado de la hoja

Con punto elegido la hoja arranca con `point-title`; sin punto no hay encabezado.

- `point-name` (`<h2>`): solo el nombre como título, sin rótulo "PARADA"/"TU PUNTO" ni ícono encima. Parada: su nombre. Punto que no es parada: "Cerca de <parada>" (parada más cercana de la línea a ≤ 150 m, `NEAR_STOP_M` = 150), "Tu ubicación" o "Punto en el mapa".
- En una parada, la fila **"Líneas en esta parada"** (`point-lines`, `role=group` con ese nombre, ayuda visible "· tocá otra para ver sus coches") con TODAS las líneas del catálogo que paran ahí, en orden numérico (índice de paradas compartidas: mismo id o ≤ 10 m; ver `recorridos-paradas.md`):
  - la actual: `current-line`, `aria-current`, anillo, no es enlace;
  - las otras: enlaces `other-line` de 44 × 44 px, foco visible, `aria-label` "Ver línea N en esta parada", a `#/linea/<otra>?parada=<id de esa línea>`.
  - Sin otras líneas no hay fila.
- Debajo, "Recorridos de la N que paran acá: 39A · 39C" (`stop-lines`; oculto si no distingue nada).
- No se listan coches de otras líneas.
- El índice de paradas compartidas se pide al abrir la línea (estático, ≤ 22 KB) para armar el encabezado de una.
- La lista de predicción, el botón "Mi ubicación / Elegir en el mapa" y el aviso de calidad viven en la hoja (ver `prediccion.md`).

## Vista del mapa al abrir y al cambiar de línea

Un solo ajuste por apertura (ver historial: vista al abrir 2026-11-23).

- El mapa se crea sin vista. La apertura espera el recorrido y la config de predicción (tope 1,5 s, `LAYOUT_WAIT_MS` = 1500, para medir la hoja con su alto final) y hace un único `fitBounds` sin animar:
  - al recorrido;
  - con `?parada=`, a la parada, zoom 16;
  - sin recorrido, a los coches con `maxZoom` 15;
  - si no hay nada, la vista de CABA (`ensureView`).
- Al abrir una línea desde el home el mapa queda oculto (`#map.pending`) hasta su primer encuadre.

## Transición entre líneas

Cambio de línea desde una parada (badge `other-line`, o atrás/adelante entre paradas):

- Si la parada se veía, el mapa no se mueve ni cambia el zoom (no hay `movestart` ni `zoomstart`).
- Las capas de la línea anterior quedan atenuadas y sin interacción (`.is-leaving`) hasta que llegan las nuevas (recorrido, paradas y primeros coches) y se quitan: el mapa nunca queda sin recorrido.
- El encabezado sigue mostrando la parada con la línea nueva marcada; la lista anterior queda atenuada e `inert` hasta la nueva predicción.
- El punto azul, la ubicación del dispositivo y su botón pasan a la línea nueva.
- Lo nuevo aparece con un fundido de 0,25 s (sin animación con `prefers-reduced-motion`).
- Test de referencia: `transicion.spec.js` (registra `movestart`/`zoomstart` con un init hook de `L.Map`).

## Ubicación del dispositivo

- Punto azul: `L.marker` con `divIcon` HTML de tamaño fijo (`device-marker`) con halo de precisión (`L.circle` en metros, `device-halo`). Es distinto del punto elegido (`user-marker`, también `divIcon`).
- `watchPosition` solo con la pestaña visible.
- Arranca sola al abrir una línea si la Permissions API da `granted` (en `try/catch`; sin API o sin permiso espera al primer "Mi ubicación"). Permiso denegado o sin soporte: nada. No elige punto.
- Botón `locate-device` (control de Leaflet, arriba a la izquierda, aparece con la primera posición) centra el mapa.
- Tests de referencia: E2E "encabezado de la parada y otras lineas" y "ubicacion del dispositivo".

## Refresco y vida de la pantalla

- Refresco cada 30 s (`REFRESH_MS`) solo con la pestaña visible, y la cadencia del servicio (ver `servicio-historial.md`). Diff por id con `setLatLng`: el popup abierto sobrevive.
- Un contador de secuencia descarta respuestas viejas que llegan tarde; se chequea `state === s` después de cada `await`.
- Posiciones con más de 5 min contra `serverTime` se dibujan atenuadas (no se ocultan).
- Al salir de la línea se cortan timers y capas.

## Avisos (`role=status`)

Textos exactos: "Mostrando datos de hace X min", "No hay coches reportando ahora", "Línea no encontrada", "No hay recorrido cargado para esta línea". En el producto, con el caché caído o datos de más de 3 min, la app muestra el último dato atenuado con su antigüedad y reintenta con espera creciente (roadmap F2.1).

## Hooks de test

`window.__BONDI_REFRESH_MS` (intervalo de refresco) y, desde el servidor de test, el reloj fijo (`BONDI_FAKE_NOW`). `window.__app` expone `source()`, `tracks()` y `bands()` (solo tests).
