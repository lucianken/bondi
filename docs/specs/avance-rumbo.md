# Spec: avance (banda de chevrons) y rumbo

Parte: **producto** y **laboratorio** (lógica en `packages/core`: `avance`, pura, sin DOM; el rumbo y la velocidad observada los calcula el servidor). Interruptor de la banda: en la config remota (F3.7), apagado = la app sin banda.

## Flechita de rumbo

- El marcador del coche lleva una flechita (triángulo del mismo color con borde blanco) pegada al borde del círculo, que apunta al rumbo del coche (0° = norte, horario).
- La API manda `bearing` 0, así que el rumbo lo calcula el servidor y viaja en el lote (campo de rumbo; nombre y unidad: campo a definir en F1.4). La app no calcula rumbo a partir de posiciones y no guarda posiciones anteriores.
- Regla del servidor: el rumbo de la última traslación ≥ 25 m entre dos posiciones del historial del coche, ignorando saltos > 25 m/s. Detenido, conserva el último rumbo de la ventana (20 min). Sin traslación en la ventana, el lote no trae rumbo y no hay flecha. Referencia y tests en `red/`.
- La flecha es un hijo `.rumbo` (SVG) del marcador que se rota con `transform` en cada refresco según el campo de rumbo del lote (`applyRumbo`, `data-rumbo` en el marcador), sin recrear el ícono. El `title` del marcador suma "· hacia el NE" (punto cardinal).
- No toca predicción ni asignación. La flechita es siempre la de este módulo (movimiento real del coche, calculado en el servidor), no el sentido de la banda.
- Tests de referencia: `rumbo.test.js` (pasa a `red/`, sobre la regla del servidor) y E2E "flechita de rumbo" en `servicio.spec.js`.

## Banda de avance

El marcador del coche queda en su último ping real (no se desplaza). Sobre el recorrido, delante del coche, se dibuja una fila de chevrons `›` azul/turquesa (borde claro) que apuntan en el sentido de avance: el coche está en algún punto ENTRE su último ping y unos metros más adelante, sin saber dónde exactamente. El recorrido de cada coche sale de `Prediccion.track` y `Core.trackOnShape` (el shape y el sentido salen del `recorrido`).

### Quién tiene banda

Solo con punto del usuario elegido (parada, toque o ubicación) y solo los coches que figuran en la lista de predicción hacia ese punto: grupos `seguro` o `puede_venir` dentro de los `PRED_LIST_MAX` listados (`predSelection`, compartido con la lista; `s.bandIds`). Sin punto: ningún coche tiene banda. Al elegir otro punto se borran y se recalculan con la nueva lista. Además: shape y sentido conocidos; sin banda `provisional`, `llegando`, detenidos (`speedKmh` reportado < 0,5 m/s), ping de más de 3 min (`MAX_PING_AGE_S` = 180), línea no habilitada, línea sin el modelo.

### Largo

`Avance.bandLength`: `L = clamp(v · (edad del ping + CABA_TS_OFFSET_S), BAND_MIN_M = 150, BAND_MAX_M = 350)` (constantes de `avance`; 300–350 m por delante del último ping es lo que usa CuandoSubo como estimación). La banda va de `d0` (metros de la proyección del ping sobre el shape) a `d0 + L`, sin pasar el final del shape; puede pasar el punto del usuario.

`v` (0–15 m/s): con predicción vigente, `rem_m / eta_model_s` del candidato elegido; sin punto del usuario (o antes de que llegue la predicción), la velocidad observada sobre el recorrido que trae el lote (campo a definir en F1.4; el servidor la calcula entre los dos últimos pings proyectados al shape, ≤ 3 min), o la que reporta el coche (`speedKmh`). Si hace falta una por candidato del `recorrido`, es parte de la definición del campo. "Ahora" = `serverTime` + tiempo local desde el último pedido. La punta crece con la edad del ping hasta el tope y se reinicia con ping nuevo.

### Dibujo

- Una fila de chevrons por coche sobre el tramo `d0`–`d1`: `Avance.chevrons(shape, d0, d1, zoom)` reparte `Avance.chevronCount` marcadores: separación ~50 m a zoom ≥ 15, ~75 m a zoom 14; entre 3 (2 a zoom 14) y 8; ninguno con zoom < 13; uno a zoom 13. Cada uno al centro de su tramo y con el rumbo local del shape (el sentido de avance).
- Cada chevron es un `L.divIcon` (`.banda-chev`, SVG que apunta al este) en el panel `banda` (z 420: sobre el recorrido, debajo de los coches), no interactivo ni focuseable. La rotación va en el hijo `.banda-chev-rot` (`transform: rotate(rumbo − 90°)`, `data-bearing`), no en `.leaflet-marker-icon`.
- Los marcadores se reutilizan en cada tick de 1 s (`AVANCE_TICK_MS` = 1000, pausado con la pestaña oculta) y al cambiar el zoom: solo `setLatLng` y rotación; se crean o quitan únicamente cuando cambia la cantidad.
- Animación: opacidad encendida en secuencia hacia adelante (`animation-delay` por `--i`); con `prefers-reduced-motion` sin animación.
- Interruptor: `AVANCE_ENABLED`; los tests lo apagan con `window.__BONDI_AVANCE = false`. Apaga solo los chevrons.
- Hooks de test: `window.__app.tracks()` y `window.__app.bands()` (Map id → `{id, markers, d0, d1, points, coversUser}`).

### Texto cuando la banda cubre el punto

Si `d_usuario` queda dentro de `[d0, d1]` (`coversUser`), la lista y el popup de ese coche dicen "ahora" (clase `eta pasando`) en vez del ETA en minutos o "llegando". Los chevrons sobre la parada comunican que puede estar pasando o haber pasado. `describeEta(r, {bandCovers})` en `core`: solo presentación; `eta_s`, el modelo y la paridad no cambian. "en cabecera" y "provisional" no se tocan. Se refresca solo cuando cambia el estado de cobertura.

### Pendiente de calibrar

La velocidad y los topes de 150/350 m contra el replay (ETA vs paso real) y los registros de "Pasó"; el corrimiento del sello (60 s) sigue sin validar.

### Tests de referencia

`avance.test.js` (largo y topes, subpolilínea, final del shape, crece con la edad, `coversUser`, posiciones y rumbos de chevrons en una curva, cantidad según largo y zoom), `prediccion_texto.test.js` (texto con `bandCovers`) y E2E "banda:" en `servicio.spec.js` (sin punto ningún chevron; con punto solo los coches listados y orientados al sentido del recorrido; cambiar el punto; marcador quieto; banda delante con largo 150–350; ping nuevo; detenido, sin sentido y fuera del recorrido sin banda; interruptor; reduced-motion; flechita; popup; texto "ahora").
