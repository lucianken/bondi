# Spec: mapa

Parte: **producto** y **laboratorio**. El mapa es un componente imperativo (Leaflet, ADR 0001); React no redibuja marcadores.

## Teselas y atribución

- Mapa base gris claro de ArcGIS (sin key). No usar `tile.openstreetmap.org` (su política lo prohíbe para apps). Atribución: Esri + "© OpenStreetMap · datos: API Transporte CABA". Constantes de URL y atribución compartidas con el mapa de la consola (`TILE_URL`, `TILE_ATTR`). `window.__BONDI_TILE_URL` es el override de test.
- Panel propio de Leaflet para las paradas, debajo de los coches y después de ellos en el orden de Tab. Panel `puntos` (z 430) para el punto del dispositivo y el punto elegido. Panel `banda` (z 420) para los chevrons (ver `avance-rumbo.md`).

## Sin parpadeo (criterio general)

Actualizar en el lugar, diff por clave, mantener lo anterior hasta tener lo nuevo, nunca vaciar un contenedor para rehacerlo (ver historial: sin parpadeo 2026-11-23).

- Una conciliación de hijos por clave (`data-vehicle`, `data-line` o `data-key`) copia atributos, texto y `onclick`. La usan la lista de predicción (filas, botones "Pasó", títulos de sección: una fila que sigue en la lista no se recrea ni pierde el toque en curso), la fila "Líneas en esta parada" y los chips del home (recientes, favoritas, filtro del buscador). En la app actual: `morphChildren` de `public/app.js`.
- Un texto igual no se reasigna (avisos `role=status` y mensajes no se redibujan ni se vuelven a anunciar en cada refresco): `setText`.
- El popup solo se rehace si cambió su contenido (`setPopup`).
- Punto del dispositivo y punto elegido se mueven con `setLatLng`/`setRadius`, sin recrear. `bringToFront` mueve el nodo SVG y también cuenta como recreación.
- La banda de avance conserva sus chevrons entre pings; solo se agregan o quitan los del final cuando cambia el largo.
- Los coches se actualizan por id con `setLatLng`.
- Trabajo pesado con el mapa quieto: el modelo, ONNX y la predicción (`runPredictions`) esperan a que el mapa esté quieto (`mapIdle`, `s.holdPred` mientras se prepara un movimiento, tope 4 s). Correr junto a un vuelo congela cuadros.
- Test de referencia: `suavidad.spec.js` (cuenta nodos quitados con `MutationObserver`, `movestart`/`zoomstart`, cuadros de `requestAnimationFrame`, alto de la hoja durante el movimiento, y "Mi ubicación": punto del dispositivo y elegido ±2 px).

## Zoom sin dibujos gigantes ni pixelados

Ver historial: zoom 2026-11-23. Leaflet escala los vectores SVG con CSS durante un zoom hasta `zoomend`; la app evita que se vea.

- El punto del dispositivo, el punto elegido (pane `puntos`) y las **paradas** son `L.marker` con `divIcon` (Leaflet los reposiciona, no los escala). La parada tiene 24 px de área táctil (WCAG 2.5.8) y dibuja su círculo de 14 px con `::after`.
- La escala del SVG se publica en el contenedor como `--vs` (`trackVectorScale` en la app actual): por cuadro con `zoom` en vuelo y pellizco, y la final con `zoomanim` en botones, rueda y doble toque. El CSS compensa el grosor: `path.ramal-line { stroke-width: calc(4px / var(--vs, 1)) }`, con transición de la misma curva en la animación CSS; el trazo queda en 4–4,5 px.
- El halo se oculta con `.map-zooming` mientras se anima y reaparece con fundido.
- **Teselas** (`warmTiles`): se piden por adelantado (al llegar la posición, antes del modelo, y al ver un punto) las teselas que cubren el punto en el zoom final y cada 2 niveles hacia atrás: el estiramiento máximo es ×3 (medido con servidor de teselas con 200 ms de demora y caché), sin pedidos duplicados.
- Pellizco y botones +/−: el estiramiento de teselas (×2 por nivel mientras llegan) es el normal de Leaflet y lo maneja el usuario.
- Abrir línea, `?parada=`, volver al home y entrar, tocar una parada: no animan zoom (`animate: false`).
- Tests de referencia: `zoom.spec.js` (tamaño en pantalla del punto, paradas y trazo por cuadro en vuelo, botones y rueda; halo; estiramiento de teselas; sin `page.route` para que funcione el caché del navegador).

## Marcadores, popup y teclado

- Marcador del coche: círculo de 24 px con el interno (fuente adaptativa a 1–4 dígitos), focuseable (Tab + Enter abre el popup), más la flechita de rumbo (ver `avance-rumbo.md`). Se queda en su último ping real, no se desplaza.
- Popup: "Línea N · Interno X", empresa (solo si el dato la trae como string), "hace X" contra `serverTime`, km/h solo si viene, patente, y el ETA (ver `prediccion.md`). Sin ramal. Sin destino de CuandoSubo.
- Las paradas se operan por mouse, touch o foco + Enter (marcador `divIcon`).
- Los íconos de Leaflet (`.leaflet-marker-icon`) no se pueden pisar con `position`; hay un test geométrico (±3 px contra `latLngToContainerPoint`, vía `window.__app`).
- Los encuadres descuentan la hoja. En mobile la leyenda arranca colapsada.
- Al salir de la línea se cortan timers y capas.
- `prefers-reduced-motion`: sin animaciones de fundido ni de chevrons.
