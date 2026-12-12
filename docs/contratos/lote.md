# Contrato: lote del caché (versión 1)

**Estado: aprobado por el usuario (2026-12-12), con las propuestas como estaban** (marcadas **[aprobada 2026-12-12]**), salvo el campo de último paso por parada, que sigue como propuesta sin decidir. Escrito 2026-11-27. Lo escribe F1.4 (los campos a definir de las specs) y lo implementa F2.1. Marcas: **[aprobada 2026-12-12]** decisión que sale de este documento; **[a definir]** cifra que falta.

Parte: **backend** (lo produce `services/cache`) y **app** (lo consume `packages/core`, módulo `servicio`). Los tipos y validadores viven en `packages/contratos`, usados por el caché y por la app.

## Qué es

Lo que el caché entrega a la app por línea y para toda la flota, una vez por lote de la API CABA (≈ 60 s). Con una descarga la app tiene, por coche, todo lo necesario para predecir. **El historial no viaja** (ADR 0006, "Cambio al aprobar"): es procesamiento del servidor. Los campos se agregan al contrato cuando una función los necesita, no "por las dudas".

## Rutas

Base `https://<dominio>/v1/` (solo lectura, GET y HEAD).

| Ruta | Contenido | Quién la usa |
|---|---|---|
| `linea/<N>.json` | lote de una línea (abajo) | producto y laboratorio |
| `flota.json` | lote de toda la flota, columnar y solo marcadores | producto (arranque, coches de líneas no abiertas) y consola |
| `lab/linea/<N>.json` | igual que `linea/<N>.json` más `recorrido.diag` | solo laboratorio (Cloudflare Access; sin caché público) **[aprobada 2026-12-12]** |
| `health` | `{ ok, ultimoLote, edadS, fase, coches, errores }` | monitoreo (F2.4) |

`Cache-Control` de las posiciones: `public, max-age=0, s-maxage=5`, sin `stale-while-revalidate` (en 2026-11-14 la revalidación del CDN reiniciaba el reloj con el mismo dato). Cloudflare sirve el último documento bueno si el origen falla (`stale-if-error`). La app **no cachea** posiciones (ni service worker ni `localStorage`).

## Respuesta por línea (`linea/<N>.json`)

```
{
  "v": 1, "line": "39", "paquete": "20261127-01",
  "lote": 4821, "proximoLote": 1795012380, "serverTime": 1795012322, "snapshotTs": 1795012290, "stale": false,
  "coches": [ { <coche> }, ... ]
}
```

| Campo | Tipo | Unidad | Opcional | Significado |
|---|---|---|---|---|
| `v` | entero | — | no | Versión de este contrato (`1`). **[aprobada 2026-12-12]** Va en el documento para que la app decida sin mirar el paquete. |
| `line` | string | — | no | Línea (`"39"`), resuelta por el sufijo del label con el `LABEL_LINE_MAP` del `paquete`. |
| `paquete` | string | — | no | Paquete con el que se identificó y se calculó el `recorrido` de este lote (`paquete.md`). |
| `lote` | entero | — | no | Número de lote del caché (crece de a uno; se reinicia con el estado en disco perdido). Identifica el lote: dos respuestas con el mismo `lote` son el mismo dato. |
| `proximoLote` | entero | epoch segundos | sí (`null`) | Hora estimada en que el próximo lote ya va a estar publicado (la hora de publicación esperada más 5 s de la consulta y la latencia típica de descarga; redondeada hacia arriba). `null` si no hay estimación. |
| `serverTime` | entero | epoch segundos | no | Hora del servidor al armar la respuesta. Es la referencia de "ahora" de la app (ella suma el tiempo local desde el último pedido). |
| `snapshotTs` | entero | epoch segundos | sí | Máximo `ts` de la descarga de la API CABA de la que sale el lote. Es la referencia de `ts_age_s` (como en el entrenamiento). Ausente si ningún coche trae `ts`. **Está a nivel del lote, no por coche**: el de cada coche es este. |
| `stale` | booleano | — | no | `serverTime − snapshotTs > 180` (3 min). El caché lo calcula; la app lo recalcula con su reloj. |
| `coches` | objeto[] | — | no | Coches de la línea; `[]` si no hay ninguno. |

Los tiempos van **siempre en segundos** (epoch). La app aceptaba segundos o milisegundos en `serverTime` y `proximoLote`; el contrato fija segundos.

## Coche

| Campo | Tipo | Unidad | Opcional | Significado |
|---|---|---|---|---|
| `id` | string | — | no | Id del vehículo (`vehicle.id` de la API CABA). |
| `interno` | string | — | sí | Número de interno (la parte del label antes del sufijo). |
| `plate` | string | — | sí | Patente. |
| `lat`, `lon` | número | grados, 6 decimales | no | Último ping. Un coche sin posición válida (0,0, fuera de AMBA) no se publica. |
| `ts` | entero | epoch segundos | sí | Sello del último ping (el `timestamp` de la API CABA: es el sello del lote, no la hora GPS; ver `modelo.md`). Sin `ts`, el coche no se predice. |
| `speedKmh` | entero | km/h | sí | Velocidad del último ping (`round(speed·3,6)`; la API manda m/s). |
| `agency` | string | — | sí | Nombre de la agencia (solo si es un string). |
| `recorrido` | objeto | — | sí | Recorrido del coche (`recorrido.md`). Ausente = sin `recorrido`: el coche se dibuja y no se predice. |
| `rumbo` | entero | grados, `[0, 360)`, 0 = norte, horario | sí | **[aprobada 2026-12-12]** Rumbo del coche para la flechita. Ausente = sin flecha. |
| `velObs` | número | m/s, `[0, 15]`, 1 decimal | sí | **[aprobada 2026-12-12]** Velocidad observada sobre el recorrido. Ausente = no hay. |

Todo campo ausente se omite (no `null`). La app ignora los campos que no conoce (así el caché puede agregar sin romper a N−1).

### `rumbo` — propuesta concreta

- Nombre `rumbo`; entero en grados, 0 = norte, creciendo en sentido horario (E = 90, S = 180, O = 270); el `bearing` de la API CABA vale siempre 0 y no se usa.
- Regla (ya definida en `docs/specs/avance-rumbo.md`, la calcula el servidor): rumbo de la última traslación ≥ 25 m entre dos posiciones del historial del coche, ignorando saltos > 25 m/s. Detenido, conserva el último rumbo de la ventana (≥ 20 min). Sin traslación en la ventana, se omite el campo.
- Referencia y tests en `red/` (`rumbo` pasa a Python junto al resto de las reglas del servidor).
- La app rota la flechita con el valor; no calcula rumbos ni guarda posiciones.

### `velObs` — propuesta concreta

- Una por coche, en m/s, **sobre el recorrido del candidato de mayor `p`** del `recorrido` (empate: el primero de `candidatos`, que va ordenado por `p` descendente y `shape_id` ascendente).
- Cálculo: entre los dos últimos pings del coche proyectados sobre ese recorrido, `max(0, Δd / Δt)`, acotado a 15 m/s; solo si los dos pings están a ≤ 180 s entre sí y ambos proyectan a ≤ `tol_m` del recorrido. Si no, se omite.
- Solo con candidato de sentido conocido (`adelante`). Con candidatos `sin_confirmar` o sin `recorrido`, se omite.
- Justificación de una sola: la banda de avance (`avance-rumbo.md`) la usa solo mientras no hay predicción vigente (con ETA, `v = rem_m / eta_model_s`); además solo se dibuja para coches con sentido conocido. Los candidatos de un coche son recorridos que comparten calle en su posición actual, así que sus velocidades observadas casi no difieren; una por candidato multiplicaría el campo por `n` (hasta 6 en las líneas con ramales) para un valor de reserva. Si una función necesitara una por candidato, sería un campo nuevo en el `recorrido` (versión nueva del contrato).
- Sin `velObs`, la app usa `speedKmh` (de la API), como hoy.

### Coche de adelante — propuesta concreta

**El lote no trae nada para el "coche de adelante" en la versión 1.** La entrada del modelo es `time_since_last_bus` (`tlb`) y `last_bus_found`; calcularla pide los pasos de otros coches por el punto del usuario, interpolando entre pings (historial), y el punto del usuario no lo conoce el servidor. La app no tiene historial. Con el último ping y `d_m` de los demás coches solo se sabe dónde están, no cuándo pasaron.

Por eso: **`tlb = 3600` y `last_bus_found = 0` siempre**, igual que `start_unknown = 1` y `time_since_start = 0` (INFERENCIA_PATH §5, §6: el costo medido de no tenerlo es ≈ +0,35 s de MAE sobre ≈ 103 s, < 1 %; la medición es del modelo v2b: **[a definir]** repetirla con el export vigente en F1.6). Consecuencia aprobada (2026-12-12): el ETA del producto difiere del de hoy en esa entrada; el fixture de paridad y el replay de F1.7 se arman con `last_bus_found = 0`.

Alternativa descartada: mandar por coche la lista de pasos recientes por recorrido. Es historial con otro nombre y el costo medido no lo justifica. Si una medición posterior lo pide, es un campo nuevo, con versión nueva del contrato.

### Último paso por parada — **[propuesta]**, no aprobada (medida en F1.7, 2026-11-30)

Alternativa a "`tlb = 3600` y `last_bus_found = 0` siempre" (arriba): el lote trae, por línea, cuándo pasó por última vez algún coche por cada parada, y el teléfono arma `tlb` y `last_bus_found` sin guardar historial. No cambia nada de lo anterior hasta que el usuario la apruebe; si se aprueba, es un campo nuevo del documento de línea (la app ignora los campos que no conoce).

- Campo `ultimosPasos` en `linea/<N>.json`: `{ "<shape_id>": [s, s, null, ...] }`, un valor por parada del recorrido, en el orden de las paradas del `lines/<N>.json` del `paquete` (`stops_m`). `s` es entero en **segundos antes de `snapshotTs`** en que pasó el último coche por la parada; `null` si ninguno pasó en la ventana de historial (4 h desde la decisión del usuario del 2026-12-08; la cifra de costo de abajo se midió con 20 y 60 min). Los recorridos sin paradas se omiten.
- Regla: la de `last_bus` (`red.derivados.ultimos_pasos`, igual a `path_reference.last_bus`: 0 diferencias en 17.280 filas contra el original). Cuenta a **todos** los coches de la línea, el propio incluido, porque el teléfono no puede excluirlo. Falta definir cómo trata la app un paso que sea del propio coche (con el historial del caché eso se excluye; con este campo no se puede).
- **Peso medido** (día hábil, 8:00, 129 líneas, 33.051 pares recorrido-parada, 31.412 con paso): JSON por línea p50 747 B, p95 2.353 B, máx 6.756 B (gzip 290 / 682 / 1.251 B); las 129 líneas juntas 132 KB (44 KB gzip) por lote. Son ≈ 4 B por parada en JSON y ≈ 1,3 B en gzip.
- **Costo de calcularlo** (esta PC, un proceso, 129 líneas, con la caché de proyecciones del recorrido): 3,5 s por lote (p50; p95 3,7, máx 3,95), 3,46 s de CPU, además de los 5,0 s de la identificación de recorrido en un proceso. Detalle en `docs/historial.md`, «Identificación de recorrido por lote (F1.7)».
- Decisión que pide: aprobar el campo (y subir la versión menor del contrato) o mantener `tlb = 3600` / `lbf = 0`. La medición del costo de no tenerlo con el export vigente sigue pendiente (F1.6).

## Respuesta de toda la flota (`flota.json`)

Columnar, para que pese poco (hoy ≈ 600 KB sin comprimir con todas las columnas de la API; la de la v1 trae menos):

```
{ "v": 1, "paquete": "...", "lote": 4821, "proximoLote": 1795012380, "serverTime": ..., "snapshotTs": ..., "stale": false,
  "agencies": ["<nombre>", ...], "cols": ["id","interno","plate","line","agency","lat","lon","ts","speedKmh"], "rows": [[...], ...] }
```

- `rows` sigue el orden de `cols`; `agency` es el índice en `agencies` (`-1` si no hay); `line` es el string de la línea, o `null` si el sufijo no resuelve a ninguna.
- Tipos, unidades y opcionalidad: los de "Coche". Una celda ausente es `null`.
- **[aprobada 2026-12-12]** `flota.json` no trae `recorrido`, `rumbo` ni `velObs`: sirve para dibujar marcadores y para la consola. La predicción siempre sale de `linea/<N>.json`. Motivo: con `recorrido` en los ≈ 9.000 coches el documento crece del orden del megabyte y lo bajaría todo el que abre el inicio; la app lo usa solo para marcadores. El laboratorio ve el `recorrido` de la línea abierta por `lab/linea/<N>.json`.
- Las columnas internas de la API CABA que hoy trae (`routeId`, `tripId`, `csDestino`, `csRamal`, …) salen del contrato de producto: no se usan (la línea sale solo del sufijo; lo de CuandoSubo está afuera).

## Cadencia

- El caché hace una consulta a la API CABA por lote (≈ 60 s). Con lote nuevo recalcula identificación y `recorrido` y publica; sin lote nuevo no cambia nada.
- La app pide de nuevo en `proximoLote` + 2–5 s al azar, nunca antes de 20 s ni después de 90 s desde el inicio del pedido anterior. Si la respuesta repite el `lote`, reintenta a los 10 s, hasta 2 veces seguidas. Sin `proximoLote`, cada 30 s. Pestaña oculta: no pide. (Detalle y tests: `docs/specs/servicio-historial.md`.)
- El caché publica a más tardar `T_detección + tiempo máximo del servicio de identificación de recorrido` (`recorrido.md`): la espera por el `recorrido` no puede retrasar un lote más que eso.

## Qué hace la app ante un `paquete` distinto del suyo

1. Mientras tanto muestra las **posiciones sin ETA** del lote (los marcadores se dibujan; ningún coche se predice).
2. Baja el paquete que dice el lote, entero (`manifest.json`, verificación de `sha256` y `bytes`, y los archivos que necesita), **antes de volver a predecir**. Nunca mezcla archivos de dos versiones: el paquete anterior se descarta de una vez cuando el nuevo está completo y verificado.
3. Si la descarga falla o el paquete trae un contrato que la app no sabe leer (N+1; `paquete.md`), sigue con posiciones sin ETA y reintenta con espera creciente; no vuelve al paquete anterior para predecir, porque los `shape_id` del `recorrido` son los del paquete nuevo.
4. Un lote cuyo `paquete` es el que la app tiene se usa con normalidad. Un `recorrido` de un lote con `paquete` distinto del cargado **no se usa nunca**.

## Frescura, errores y caída

- **Dato viejo:** `serverTime − snapshotTs > 180` (o `stale: true`). Producto: se muestra el último dato **atenuado, con su antigüedad**, se deja de anunciar ETA pasados `maxPingAgeS` (`parametros.json` → `ping.max_ping_age_s`, 600 s), y se reintenta con espera creciente. Nunca se llama a otra fuente. El dato viejo no queda como "cargado".
- **Tiempo de espera de la app:** 5 s por `linea/<N>.json` (`LINE_TIMEOUT_MS`), 10 s por `flota.json`.
- **Códigos del caché:**

| HTTP | Cuándo | La app |
|---|---|---|
| 200 | lote válido | usa |
| 404 | línea desconocida (no la resuelve el `LABEL_LINE_MAP` del paquete activo) | línea sin datos; no reintenta en bucle |
| 503 | sin datos todavía (arranque en frío) | reintenta con espera creciente |
| otro, o forma inválida, o `v` mayor que la suya | — | trata como caída: último dato atenuado; si es `v` mayor, además no aplica el documento y pide actualizar la app |

- **Caché caído:** el último documento bueno que sirva Cloudflare (`stale-if-error`) llega con `stale: true` o con `snapshotTs` viejo; la app aplica la regla de dato viejo.
- **Sin `recorrido` en el lote** (el servicio de identificación de recorrido no respondió a tiempo, `recorrido.md`): coches en el mapa, sin predicción, sin aviso de error en la app; el caché alerta (F2.4).
- **Laboratorio:** si el caché falla, tarda o está viejo, vuelve a la API del laboratorio (`services/lab-api`); el producto nunca.

## Versiones

- `v` = 1. La app acepta `v` 1 (y N−1 cuando exista). Un `v` mayor no se aplica.
- Agregar un campo opcional es compatible y no cambia `v` si ninguna versión anterior lo necesita para predecir bien; cambiar o quitar un campo, o hacer obligatorio uno nuevo, es versión nueva con N−1 aceptada mientras dure el cambio.

## Qué no trae

Historial de pings; `label`, `suffix`, `routeId`, `tripId`, `startTime` ni nada de CuandoSubo; candidatos del laboratorio (`diag`) en la respuesta del producto.
