# Contrato: recorrido del coche (versión 1)

**Estado: aprobado por el usuario (2026-12-12), con todas las propuestas como estaban** (marcadas **[aprobada 2026-12-12]**). Escrito 2026-11-27. Lo escribe F1.4 (ADR 0006) y lo implementa F1.7 (servicio) y F2.1 (caché). Marcas: **[aprobada 2026-12-12]** decisión que sale de este documento; **[a definir]** cifra que falta.

Parte: **red** (`red/recorrido/` lo calcula con `red/python/red/`) y **backend** (el caché lo pide y lo adjunta). La app lo consume sin saber cómo se calculó.

## Qué es

Para cada coche, qué recorrido puede estar haciendo, en qué sentido y a qué distancia del inicio. Asignación y ramal juntos. Por dentro puede ser el juego de reglas de hoy (v0), un prior de ramal o un modelo: nada de eso es parte del contrato.

## Forma de `recorrido`

```
recorrido: { candidatos: [ { shape_id, p, sentido, d_m }, ... ], version: 1, diag?: { ... } }
```

| Campo | Tipo | Unidad | Opcional | Significado |
|---|---|---|---|---|
| `candidatos` | objeto[] | — | no | Recorridos del paquete activo que el coche puede estar haciendo. Vacío = el servicio evaluó al coche y no tiene ninguno (fuera del recorrido, sin sentido, sin `ts`). Ordenados por `p` descendente y, a igual `p`, por `shape_id` ascendente (comparación numérica). |
| `candidatos[].shape_id` | string | — | no | `id` de un recorrido de `recorridos/<línea>.json` del `paquete` del lote. Siempre de la línea del coche. |
| `candidatos[].p` | número | `(0, 1]`, 3 decimales | no | Probabilidad de que el coche esté haciendo ese recorrido hacia adelante. Los `p` de un coche suman ≤ 1 (con redondeo); el resto, 1 − Σ p, es la probabilidad de que no haga ninguno (quieto en la cabecera, viaje que se corta, fuera de servicio) (ADR 0009). v0 suma 1. |
| `candidatos[].sentido` | `"adelante"` \| `"sin_confirmar"` | — | no | Ver "Valores de `sentido`". |
| `candidatos[].d_m` | número | metros, 1 decimal | no | Posición del coche medida desde el inicio del recorrido: proyección del último ping sobre el recorrido. |
| `version` | entero | — | no | Versión de este contrato (`1`). **[aprobada 2026-12-12]** No es la versión de las reglas del servicio (esa va en `diag.servicio`). |
| `diag` | objeto | — | sí | Detalle de diagnóstico, solo en la respuesta del laboratorio (ver abajo). |

Un coche **sin `recorrido`** (la clave ausente del coche en el lote) se dibuja en el mapa y no se predice. `recorrido` con `candidatos: []` tampoco se predice; la diferencia es que el servicio sí respondió (el laboratorio ve el motivo en `diag`).

**Invariante:** los candidatos de un coche son todos `adelante` o todos `sin_confirmar`; nunca mezclados (regla 5 de la asignación: un coche solo es provisional si ningún recorrido tiene sentido conocido).

## Valores de `sentido`

| Valor | Significado | Estado de hoy (`geo_assign.py`, `path_reference.py`) |
|---|---|---|
| `adelante` | El coche recorre ese recorrido en el sentido en que crece `d_m`. Es un candidato real: se predice. | Hacia adelante **por geometría** (ningún recorrido compatible es de doble sentido en ese punto y los rumbos locales coinciden dentro de `heading_tol_deg`) **o por historial** (regla `trailing_run`: racha final de pings, `forward_fraction` y avance neto), o `sin_sentido` por historial con sentido por geometría. |
| `sin_confirmar` | No se sabe en qué sentido va por ese recorrido: el sentido no sale de la geometría ni del historial. El recorrido es compatible con la posición del coche. Se predice como "Sentido sin confirmar" (ETA provisional). | Shapes compatibles con `sin_sentido` cuando ningún shape tiene sentido conocido. |

- **Cómo se representa "provisional" con ambos sentidos:** el ida y la vuelta de una misma calle son dos recorridos distintos del paquete (un `shape_id` cada uno). El coche provisional trae **ambos** como candidatos, cada uno con `sentido: "sin_confirmar"`. La app evalúa los dos con las reglas del punto del usuario y toma el ETA mínimo (el error grave es que llegue antes de lo anunciado). No existe un valor "ambos".
- **`p` de `sin_confirmar`:** reparto parejo entre los candidatos `sin_confirmar` del coche (1/n). No expresa certeza sobre el sentido: eso lo dice `sentido`.
- Un recorrido con `sentido_incoherente` (el historial lo contradice) **no es candidato**, aunque la geometría dé el sentido.
- **Por qué solo dos valores:** la fuente del sentido (geometría o historial) no la usa ninguna función del producto; la necesita el panel de diagnóstico y viaja en `diag.fuente_sentido`. Si el producto la necesitara, se agrega un campo con versión nueva del contrato.

## `diag` (solo laboratorio) **[aprobada 2026-12-12]**

Campo opcional de `recorrido`. El caché lo guarda en memoria hasta el próximo lote y lo incluye **únicamente** en `lab/linea/<N>.json`; nunca en `linea/<N>.json` ni en `flota.json`. El producto no lo recibe ni lo conoce: un `recorrido` válido para el producto es el mismo sin `diag`.

```
diag: {
  servicio: "v0 · red-0.3.0",
  motivo?: "sin_ts" | "ping_viejo" | "coche_fuera_del_recorrido" | "sin_sentido",
  fuente_sentido?: "geometria" | "historial",
  evaluados: [ { shape_id, perp_m, sentido?: "adelante"|"sin_confirmar", descartado?: "sin_sentido"|"sentido_incoherente"|"coche_fuera_del_recorrido" } ],
  historial: { n_pings, ventana_s, racha, forward_fraction?, avance_neto_m? }
}
```

| Campo | Significado |
|---|---|
| `servicio` | Versión de las reglas del servicio y de `red`. |
| `motivo` | Por qué `candidatos` está vacío (solo en ese caso). |
| `fuente_sentido` | `geometria` si el sentido salió de la geometría en la posición del coche; `historial` si salió de `trailing_run`. Ausente si no hay sentido conocido. |
| `evaluados` | Cada recorrido de la línea evaluado, con su perpendicular (m) y su resultado. Es lo que alimenta "shapes con sí o no: motivo" del panel de predicción (`docs/specs/consola.md`). Los motivos `no_sirve_parada`, `paralela`, `usuario_fuera_del_recorrido` y `ya_paso` no están acá: los decide la app. |
| `historial` | Cuántos pings usó, la ventana, el largo de la racha final y las métricas de `trailing_run`. |

El tamaño por coche es del orden de los cientos de bytes; el caché lo retiene para toda la flota. Si pesa de más (**pendiente**: medir el tamaño del pedido y de `diag` con la flota real; aprobado medirlo, 2026-12-12), el pedido del caché al servicio lleva `diag: false` y el laboratorio recibe `diag` solo de la línea abierta.

## Qué decide el servicio y qué decide la app

| Decisión | Quién | Cómo |
|---|---|---|
| `coche_fuera_del_recorrido` | servicio | Ningún recorrido compatible con la posición del coche: `candidatos: []`. |
| `sin_sentido` | servicio | Sin sentido por geometría ni historial suficiente: el recorrido pasa a `sin_confirmar`. |
| `sentido_incoherente` | servicio | El historial contradice el sentido: el recorrido se descarta (no es candidato). |
| `sin_ts` / ping viejo | servicio | Sin `ts`, o `snapshotTs − ts > max_ping_age_s`: `candidatos: []`. La app, además, deja de anunciar ETA pasados `max_ping_age_s` con su propio reloj. |
| `no_sirve_parada` | app | Con parada elegida: el recorrido no figura en la lista de la parada (por nombre y `stop_max_perp_m`; respaldo `stop_fallback_perp_m`). |
| `paralela`, `usuario_fuera_del_recorrido` | app | Con punto (GPS o toque): el recorrido no es compatible con la posición del usuario (`tol_m`, `margin_m` del paquete). |
| `ya_paso` | app | `rem = d_T − d_m < 0` para el recorrido. `0 ≤ rem < min_rem_m` es "llegando". |
| Grupos (`seguro`, `puede_venir`, `provisional`), ETA, textos | app | Sobre los candidatos del `recorrido` que sirven el punto. |

## Cómo el caché llama al servicio

Una llamada por lote nuevo, **HTTP por la red interna del Compose, nunca expuesto**: el servicio no publica puertos; el caché lo alcanza por su nombre de servicio (`http://recorrido:8080`). Nada fuera de `services/cache` y `services/lab-api` lo llama (lo verifica la CI). Los DNS de la casa no se tocan: el nombre se resuelve con el DNS del Compose.

### Pedido: `POST /v1/recorrido`

Cuerpo JSON (gzip permitido):

```
{
  "v": 1, "paquete": "20261127-01", "lote": 4821, "snapshotTs": 1795012290, "serverTime": 1795012322, "diag": true,
  "coches": [ { "id": "1234", "line": "39", "lat": -34.6, "lon": -58.4, "ts": 1795012287, "speedKmh": 23 }, ... ],
  "historial": { "1234": [ [ts, lat, lon, speedKmh], ... ] }
}
```

| Campo | Significado |
|---|---|
| `paquete` | Paquete con el que se identificó el lote. El servicio calcula con ese paquete; si no lo tiene cargado, responde `409` y el caché lo trata como "no respondió". |
| `coches` | Los coches del lote con línea resuelta (los sin línea no se mandan). Es toda la flota del lote, no solo una línea: el servicio la necesita completa para versiones futuras (prior de ramal). |
| `historial` | Por coche, sus pings ordenados por `ts` (los mismos del anillo del caché): **4 h** (decisión del usuario, 2026-12-08, para el filtro de ramal; la regla de sentido sigue usando 15 min). Formato `[ts, lat, lon, speedKmh]` (el de `Prediccion.record`). Incluye el ping actual. |
| `diag` | Si el servicio incluye `diag` en cada `recorrido`. |

Es **sin estado**: cada pedido lleva todo. **[aprobada 2026-12-12]** Alternativa descartada: mandar solo el ping nuevo y que el servicio mantenga su historial; obliga a sincronizar dos copias, y al reiniciar el servicio se pierde el historial de 4 h. Costo de la propuesta: ≈ miles de coches × ≈ 240 pings por lote (4 h; antes ≈ 20+ con 20 min) por red interna (del orden de varios MB sin comprimir por lote; **[a definir]** medirlo en F1.7; con gzip en un Compose local es despreciable frente a los 60 s).

### Respuesta: `200`

```
{ "v": 1, "paquete": "20261127-01", "recorridos": { "1234": { "candidatos": [...], "version": 1, "diag": {...} }, ... }, "ms": 1480 }
```

**[propuesta, F1.7]** La respuesta trae además `"derivados": { "1234": { "rumbo": 90, "velObs": 6.3 }, ... }`: los campos `rumbo` y `velObs` de `lote.md`, calculados con el mismo historial (D2 de `specs/red-recorrido.md`). Un coche sin ninguno de los dos no figura. Implementado así en `red.servicio`; se aprueba junto con este contrato.

`recorridos` trae una entrada por coche del pedido que el servicio evaluó. Un coche ausente en `recorridos` queda sin `recorrido` en el lote. El servicio **valida** que sus `shape_id` pertenezcan al `paquete` que le pidieron.

### Carga de paquetes (para la activación de `paquete.md`)

- `POST /v1/paquetes/<paquete>/cargar`: el servicio baja el paquete del almacenamiento (o lo lee de un volumen), verifica `sha256` y `bytes`, y responde `200` cuando puede calcular con él, o `422` con el motivo. Puede tener cargados el activo y el anterior a la vez.
- `GET /v1/salud`: `{ "ok": true, "paquetes": ["..."], "servicio": "v0 · red-0.3.0" }`.

### Tiempo máximo de respuesta

**10 s por lote** **[aprobada 2026-12-12]** (conexión y respuesta, tope duro del caché). Medido en F1.7 (2026-11-30, toda la flota): 2 procesos p95 3,1 s en la PC (≈ 6,2 s en 2 vCPU de VPS); 1 proceso queda justo (≈ 10 s). Ver `docs/historial.md`. Motivo contra la cadencia de 60 s:
- El caché no puede publicar el lote hasta tener el `recorrido`, y todo segundo de espera es un segundo más de antigüedad del dato para cada usuario. La app descuenta la edad del ping del ETA, así que el efecto es de frescura, no de error; igual conviene que sea chico.
- 10 s es 1/6 del ciclo: con la consulta a la API CABA y la publicación (hoy unos pocos segundos de `proximoLote`), el lote se publica antes de que llegue el siguiente con holgura de varios segundos, y un servicio lento no se acumula entre lotes (el pedido del lote N se abandona al llegar el N+1).
- Si la medición de F1.7 da que el servicio responde en menos de 2 s con la flota completa, el tope se baja a ~5 s para acotar la demora peor posible.

### Si el servicio no responde a tiempo

El caché **publica el lote sin `recorrido`** (todos los coches, sin la clave `recorrido`): coches en el mapa, sin predicción; y alerta (F2.4, "lotes sin `recorrido`"). No reutiliza el `recorrido` del lote anterior (las posiciones cambiaron, los `d_m` quedarían desfasados). Mismo tratamiento ante `409`, `422`, error de red o respuesta inválida. El lote siguiente vuelve a intentar.

## Regla de la versión 0 (F1.7)

El servicio v0 aplica la asignación vigente tal cual, con las constantes de `modelo/manifest.json` `assignment` del paquete (`tol_m` 45 m, `margin_m` 20 m, `history_window_s` 900 s, `min_near_pings` 2, `min_forward_frac` 0,6, `min_net_forward_m` 40 m, `step_moving_m` 30 m, `step_jump_m` 5000 m, `heading_tol_deg` 45°). La referencia ejecutable es `red/python/red/` (origen: `geo_assign.py`; la regla de sentido, `path_reference.py`). Ante duda manda el código de referencia.

1. **Shapes compatibles del coche** (`compatible_shapes(lat, lon, shapes)`): perpendicular ≤ `tol_m` y ≤ (mínima perpendicular entre todos los shapes de la línea) + `margin_m`. Ida y vuelta por la misma calle son ambas compatibles. Ninguno: `candidatos: []`, motivo `coche_fuera_del_recorrido`.
2. **Sentido por geometría** (`direction_from_geometry`): con `lim = min(tol_m, mínima perp + margin_m)`, ≥ 1 compatible, ninguno de doble sentido en ese punto, y rumbos locales de todos los compatibles dentro de `heading_tol_deg` entre sí → todos `adelante`, `fuente_sentido = geometria`.
3. **Sentido por historial** (`direction_from_history`, `trailing_run`): con los pings propios de los `history_window_s` anteriores al ping actual más el actual, proyectados sobre cada shape compatible, se toma la racha final de pings consecutivos a ≤ `tol_m`:
   - racha < `min_near_pings` → `sin_sentido`;
   - `forward_fraction` < `min_forward_frac`, o avance neto ≤ −`min_net_forward_m` → `sentido_incoherente`;
   - avance neto < +`min_net_forward_m` → `sin_sentido`;
   - si no, hacia adelante. `fuente_sentido = historial`.
   La ventana se mide respecto del ping actual, no de la hora de la consulta.
4. **Resultado por shape compatible:** hacia adelante por historial, o `sin_sentido` con sentido por geometría → candidato `adelante`. `sentido_incoherente` descarta el shape aunque la geometría dé el sentido. `sin_sentido` sin geometría deja el shape para el provisional.
5. **Provisional:** un coche sin ningún shape de sentido conocido tiene como candidatos `sin_confirmar` los compatibles con `sin_sentido` (ambos sentidos). Los `sentido_incoherente` no participan. Sin ninguno: `candidatos: []`, motivo `sin_sentido`.
6. **Sin ramal por CuandoSubo:** el ramal queda desconocido salvo que un solo shape sea compatible. El servicio no usa `csRamal`.
7. **`d_m`** = metros de la proyección del ping sobre el shape, desde el inicio (`Shape.project` de `modelo.md`).
8. **`p` = 1/n** entre los candidatos de sentido conocido (`adelante`); entre los `sin_confirmar`, 1/n entre ellos (el provisional no tiene candidatos conocidos con los que repartir).
9. Sin `ts`, o `snapshotTs − ts > max_ping_age_s` (`parametros.json`): `candidatos: []`.

La prueba de F1.7: replay de un día con el servicio contra la app actual, mismos grupos y candidatos. (Excepción prevista: la entrada de "coche de adelante", `lote.md`, que el servicio ya no puede usar; el ETA puede diferir en ese efecto.)

### Mejoras futuras (otra versión del servicio, mismo contrato)

Prior de ramal, asignación probabilística unificada (ARQUITECTURA §11, ítem 3), modelo. Si cambian solo las reglas o `p`, el contrato no cambia y la app no se toca. Si el agrupado de la app pasa a depender de un umbral de `p` (hoy pendiente de definir, `docs/specs/prediccion.md`), se define en la spec de la app, no acá.

## Primitivas geométricas que usa la app

La app usa de estas reglas solo `compatible_shapes` para el punto del usuario cuando es una ubicación o un toque en el mapa, con `tol_m` y `margin_m` de `parametros.json`. Misma función, misma definición. La proyección (`Shape.project`) está definida en `modelo.md`. El resto (rumbo local, doble sentido, `trailing_run`) lo usa solo el servicio.

## Versiones

`version` = 1. La app acepta 1 (y N−1 cuando exista); un `recorrido` con `version` mayor se ignora (el coche no se predice). Cambia la forma de `candidatos` o el significado de un valor: versión nueva, con N−1 aceptada mientras dure el cambio.
