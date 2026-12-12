# Contrato: modelo de ETA (versión 2.3)

**Estado: aprobado por el usuario (2026-12-12), con las propuestas como estaban** (marcadas **[aprobada 2026-12-12]**). Sale de `prediccion colectivos/prediccion/INFERENCIA_PATH.md` (contrato de inferencia 2.3, vigente) separando el modelo de la asignación. No cambia ningún valor ni regla: lo que cambia es dónde vive cada cosa. Marcas: **[aprobada 2026-12-12]** decisión nueva; **[a definir]** cifra que falta.

Parte: **red** (export y referencia en Python, `red/paquete/` y `red/python/red/`) y **`core`** (la parte del punto del usuario en TypeScript, si el ETA se calcula en el teléfono) o **servicio** (si se calcula en el servidor). Ante duda manda la referencia ejecutable: `predict_from_raw` en `red/python/red/` (hoy `prediccion/inference/path_reference.py`), probada contra el pipeline de evaluación.

**Numeración.** Este contrato conserva la numeración heredada (2.3): mayor si cambia el significado de una salida o de un campo existente; menor con agregados compatibles. La app acepta el mismo mayor y un menor igual o superior al que implementó; rechaza otro mayor y un manifest sin los campos que exige. (Hoy `checkContract` exige 2.2 o mayor, `stops.next_cap_m` y `stops_m` con `stops_feature`.) **[aprobada 2026-12-12]** Con la asignación fuera del contrato, `assignment.direction_rule = trailing_run` deja de ser exigencia de la app: la verifica el servicio de identificación de recorrido al cargar el paquete (`recorrido.md`).

**Asignación.** La asignación de un ping a recorrido y sentido (ex §4 de `INFERENCIA_PATH.md`: shapes compatibles del coche, sentido por geometría, sentido por historial, provisionales, motivos de descarte del coche) **pasó a `recorrido.md`**. Este contrato recibe, por coche, los candidatos del `recorrido` (`shape_id`, `d_m`, `sentido`, `p`) como entrada y no sabe de dónde salen.

## Dónde corre el ETA (decidido: en el teléfono)

Decidido (2026-11-28, confirmado 2026-12-12): el ONNX corre en el teléfono (`onnxruntime-web` 1.24.3, WASM); motivo y mediciones en el Roadmap. Alternativa descartada por ahora: el servidor calcula el ETA de cada coche a cada parada que tiene adelante en cada lote. Este contrato está escrito para que valga igual en los dos lugares:

- Se define **una función pura**: `eta(candidato, punto, coche, contexto) → eta_modelo_s`, con entradas y salidas de abajo. No depende del DOM, de la red ni del reloj: todo lo variable es parámetro.
- Si corre en el teléfono: el `punto` es el del usuario (parada, toque o ubicación). Si corre en el servidor: el `punto` es cada parada del recorrido que el coche tiene adelante (`stops[i]` proyectada sobre el recorrido) y la app interpola entre paradas para un punto cualquiera.
- Lo que depende del lugar de cálculo es solo "ahora" (ver "ETA a anunciar") y quién baja el ONNX.
- La referencia en Python y el fixture de paridad cubren los dos casos: son la misma función.

## Archivos del modelo (dentro del paquete)

`modelo/path_eta.onnx` y `modelo/manifest.json` (`paquete.md`). Los recorridos y las celdas están en `recorridos/<línea>.json`: son los **mismos archivos que dibuja la app** (regla de los recorridos).

| Archivo | Contenido |
|---|---|
| `modelo/path_eta.onnx` | Red, opset 17, `B` (candidatos) y `N` (tramos) dinámicos. Hoy 2,65 MB. El mapa de la ciudad (grilla de 500 m con embeddings) está dentro del ONNX. |
| `modelo/manifest.json` | `contract_version`, `model_version`, `checkpoint`, `onnx` (entradas, salidas, `dtypes`, `state_columns`), tabla `lines` línea → `line_idx`, `start_unknown`, `stops_feature`, `constants`, `assignment` (para el servicio de identificación de recorrido), `stops` (`decimals`, `next_cap_m`, `n_stops`, `rule`), `n_shapes`, `n_cells`, y opcional `reshaped_from` (informativo, la app lo ignora). Sin `files`: el tamaño y el `sha256` de cada archivo viven en el manifest del paquete. |
| `recorridos/<línea>.json` | Por recorrido: `id`, `points`, `cells`, `n_cells`, `stops_m`, `length_m` (más lo de dibujo). `cells` son los puntos medios (lat, lon) de las celdas de 250 m (la celda `j` cubre `[250j, 250(j+1)]` m; la última es parcial y su punto medio se satura al largo del shape), exactamente los del entrenamiento. `stops_m` son las paradas del recorrido proyectadas sobre el shape, en metros desde su inicio, ordenadas, a `stops.decimals` decimales. El cliente no recalcula nada de esto. |

`--reshape` del export (reconstruir `seg_lat`, `seg_lon`, `shape_off` y `stop_key` con los recorridos actuales sin reentrenar; el ONNX queda idéntico) es el mecanismo de F1.8. El campo `reshaped_from` es informativo y no cambia la versión del contrato.

### Versiones del contrato

- **2.1** agrega el sentido por geometría y el ajuste del punto del usuario al recorrido.
- **2.2** agrega las paradas por tramo: `manifest.stops_feature`, `manifest.stops`, `stops_m` por recorrido, y las entradas `seg_stop_n` y `seg_stop_next` del ONNX. Un manifest con `stops_feature = true` declara 2.2 o mayor. Un cliente 2.1 sobre un modelo 2.2 falla (el ONNX pide entradas que no arma).
- **2.3** cambia la regla de sentido por historial (`trailing_run`); el ONNX y los recorridos no cambian. Hoy es parte de `recorrido.md`.

## Inventario de entradas

| Entrada | Entrenamiento | Tiempo real |
|---|---|---|
| línea → `line_idx` | sufijo del label vía `LABEL_LINE_MAP` | la línea del lote; `line_idx` de `modelo/manifest.json` `lines` (nunca `route_id` ni `trip_id`) |
| `shape_id` / recorrido | etiqueta elegida ex post sobre el viaje completo; cada fila es "ETA si va por este recorrido" | **no existe**: se calcula el ETA de cada candidato del `recorrido` |
| posición del coche `d_P` | proyección del ping sobre el shape | `d_m` del candidato en el `recorrido` |
| punto `T` (`rem = d_T − d_P`) | par futuro del mismo viaje | punto proyectado sobre cada candidato (usuario o parada) |
| tramos de 250 m, celda → embedding | derivados de (shape, `d_P`, `d_T`) | derivables con `recorridos/` |
| paradas por tramo | de `stops_m` y del tramo recortado | derivables con `stops_m` |
| hora y día | hora local BA del ping, sin/cos continuo | `ts` del ping, UTC−3 fijo |
| `speed_mps` del ping | campo `speed` de la API (m/s) | `speedKmh / 3,6` del coche del lote |
| `ts_age_s` | `min(frame_ts − ts_p, 600)` | `min(snapshotTs − ts, 600)` |
| `time_since_start` | `ts_p − inicio del viaje` | **0 siempre** (§ `start_unknown`) |
| `start_unknown` | 1 si el viaje no arranca en cabecera | **1 siempre** |
| `time_since_last_bus`, `last_bus_found` | tiempo desde que el viaje anterior de otro coche pasó por T | **3600 y 0 siempre** [propuesta, abajo] |
| escala de la suma de tramos | `log1p(suma)/8` | la calcula el ONNX |
| flota / tránsito / `schedule_dev` | no entran | — |

Medido sobre 20.000 filas de eval (v2b, MAE de la red): real 102,4 s; forzando `start_unknown = 1` y `time_since_start = 0` 103,1 s (+0,65); además sin coche de adelante 103,5 s. Las condiciones de producción cuestan < 1 % del error. **Pendiente (aprobado 2026-12-12):** repetir la medición con el export vigente (v4) al armar F1.6.

### `start_unknown` y coche de adelante en producción

Se envía siempre `start_unknown = 1` y `time_since_start = 0` (la rama que el modelo entrenó con ≈ 16 % de las filas); aunque el cliente haya visto salir al coche, no se usa: un solo camino. **[aprobada 2026-12-12]** Con el historial fuera de la app, el "coche de adelante" tampoco se arma: `time_since_last_bus = 3600 s` y `last_bus_found = 0` siempre (costo medido ≈ +0,35 s de MAE; ver `lote.md`, "Coche de adelante"). La referencia, el fixture y la implementación de `core` usan esos valores; `last_bus` queda en `red/` solo para la investigación (replay, entrenamiento).

## Cálculo por candidato

Dado un recorrido candidato con `d_P` (m desde su inicio), `rem = d_T − d_P ≥ 100 m` (`min_rem_m`), la línea, el ping del coche y el contexto:

1. **Constantes** (`modelo/manifest.json` `constants`): `seg_base_m = 250`, `max_seg = 160`. (El resto de `constants` son las normalizaciones de abajo.)
2. **Tramos** (`build_segments`, float64): `step = 250 · max(1, ceil(rem / (250 · 158)))` (250 m salvo caminos de más de 39,5 km); `d1 = d_P + rem`; `k0 = floor(d_P / step)`; `k1 = max(k0, ceil(d1 / step) − 1)`; para `k = k0..k1`: `len_k = min((k+1)·step, d1) − max(k·step, d_P)`, `mid_m = (k + 0,5)·step`, celda `c = clamp(floor(mid_m / 250), 0, n_cells − 1)`, `(seg_lat, seg_lon) = cells[c]`. La suma de `len_k` es `rem`.
3. **Estado** (9 floats, en el orden de `onnx.state_columns`): `clip(speed/30, 0, 2)`; `1 si speed < 0,5 sino 0`; `clip(ts_age/600, 0, 1,5)`; `clip(tss/3600, 0, 4)` (0 con inicio desconocido); `clip(d_P/50000, 0, 2)`; `log1p(clip(tlb, 0, 3600))/log1p(3600)`; `last_bus_found` (0/1); `log1p(clip(rem, 0, 80000))/log1p(80000)`; `start_unknown` (0/1). `speed` nulo = 0.
4. **Tiempo**: `hour = ((ts_ping − 10800) mod 86400) / 3600`; `h_sin = sin(2π·hour/24)`, `h_cos = cos(2π·hour/24)`; `dow` (ver "`dow` y feriados"). Se usa el `ts` del **ping** del coche, no la hora actual.
5. **ONNX** (float32 salvo `line_idx` y `dow`, int32): `seg_lat, seg_lon, seg_mid_m, seg_len, seg_mask` `(B, N)` (relleno 0, máscara 0; `N` = máximo de tramos entre candidatos, ≤ 160); con `stops_feature`, también `seg_stop_n, seg_stop_next` `(B, N)` (relleno 0); `line_idx (B)`; `dow, h_sin, h_cos (B)`; `state (B, 9)`. Salidas `eta`, `seg_sum`, `adj` `(B)` en segundos. Un solo `run` con todos los candidatos del coche.
6. **ETA del modelo** = `max(eta, 0)`, medido desde el instante del ping.

### Paradas por tramo (`stops_feature`, 2.2)

Por cada tramo del paso 2, con `lo = max(k·step, d_P)` y `hi = min((k+1)·step, d1)` (los que dan `len_k = hi − lo`) y `stops_m` del shape (ordenado):

- `seg_stop_n` = cantidad de paradas con `lo ≤ parada < hi` (`lower_bound` izquierdo: la parada exactamente en `hi` es del tramo siguiente; la que está en `lo`, de este).
- `seg_stop_next` = `min(p − lo, stops.next_cap_m)` con `p` = primera parada `≥ lo`; sin parada `≥ lo`: `next_cap_m` (1000 m). Va en metros; el ONNX la divide por `next_cap_m`.

Un shape sin paradas (`stops_m = []`) da `seg_stop_n = 0` y `seg_stop_next = next_cap_m` en todos los tramos. Referencia: `stop_features_np`. El cliente toma `next_cap_m` del manifest. Una parada es de un recorrido por pertenencia a la relación OSM, no por geometría.

## ETA a anunciar y `ts_age_s`

- **`ts_age_s`** = `min(snapshotTs − ts, 600)`, con `snapshotTs` del lote (el máximo `ts` de la misma descarga de la API CABA), igual que en entrenamiento. No es la hora actual. Sin `snapshotTs` en el lote, el máximo `ts` de los coches de la respuesta.
- **ETA a anunciar** = `max(0, eta_modelo − (ahora − ts) − ts_offset_s)`, con `ts_offset_s` = 60 s (`parametros.json` → `eta.ts_offset_s`; hoy `CABA_TS_OFFSET_S`). Es el corrimiento estimado del sello `timestamp` de la API CABA respecto de la hora real del GPS: la hora real del ping es `ts − 60`. Base: `ts_CABA − ts_CuandoSubo` del mismo punto GPS, p50 28 s, p90 30 s, llevado a 60 s por una observación en campo del 2026-11-14 (línea 39, interno 93, parada Plaza de los Colegiales; una sola muestra). Falta validarlo con más observaciones en parada.
- **Dónde afecta:** solo al ETA anunciado. `ts_age_s` y la hora del día (paso 4) usan horas de CABA, igual que en entrenamiento. `predict_from_raw` no aplica el corrimiento (el test de paridad pasa `ts_offset_s = 0`).
- **"Ahora"** = `serverTime` del lote más el tiempo local desde el último pedido (en el teléfono). Si el servidor calcula, "ahora" es el `serverTime` del lote y el resto lo descuenta la app al mostrarlo.
- Un coche de ETA de un recorrido = mínimo entre los candidatos que pasan, descontada la antigüedad del ping. Sin `ts` o con ping de más de `max_ping_age_s`: no se predice.

## `dow` y feriados

- `dow` = `(floor((ts_ping − 10800)/86400) + 3) mod 7`: fecha de Buenos Aires del ping (UTC−3 fijo, sin horario de verano); 0 = lunes … 6 = domingo, igual que `encode_time_np`. **Si esa fecha es feriado nacional, `dow = 6`.**
- **Fuente de feriados**: el caché publica una vez por día el archivo (Roadmap F2.5); su ruta y su forma las fija F2.5. La forma vigente (la de `/api/feriados`): `{ year, years, tiposComoDomingo, dates, tipos }`. `dates` trae las fechas de los tipos de `tiposComoDomingo` (`inamovible`, `trasladable` y `puente`: los puentes cuentan como feriado, decisión del usuario 2026-11-23); `tipos` trae todas las fechas con su tipo. Origen: ArgentinaDatos del año BA actual y el siguiente; los `trasladable` se mueven según la Ley 27.399 (martes/miércoles al lunes anterior, jueves/viernes al lunes siguiente; idempotente). Solo feriados nacionales. Si una medición lo pide, se quita `puente` de `tiposComoDomingo`: el cliente no cambia.
- La app pide el archivo una vez al arrancar y guarda el último bueno en `localStorage` (clave `bondi.feriados.v1`, con `try/catch`); sin red o con `dates` vacío usa ese; sin nada, calendario normal. Si el ETA lo calcula el servidor, el servidor usa el archivo del día directamente.

## Proyección y punto del usuario

### Proyección de un punto sobre un shape (`Shape.project`)

Distancia acumulada con ángulo pequeño: `dy = Δlat · 111320`, `dx = Δlon · 111320 · cos(lat media del segmento)` (`m_per_deg_lat` de `constants`). Segmento de menor distancia perpendicular con `t` recortado a [0, 1]; devuelve `(metros desde el inicio, perp)`. Con empate (perp a ≤ 1e-6 m de la mínima, típico de un recorrido que repite la misma calle) gana el primer segmento: el ruido de coma flotante no decide el tramo (`PROJECT_TIE_M`). Se recorren todos los segmentos (≤ ≈ 720 puntos por shape). La usan el servicio (para `d_m`) y `core` (para el punto del usuario).

### Ajuste del punto del usuario al recorrido (`snap_to_route`)

GPS o toque en el mapa: el punto más cercano entre los shapes de la línea (`project` y `latlon_at`). Con perp ≤ `tol_m` (`parametros.json` → `punto_usuario.tol_m`) el punto ajustado es el del usuario (`on_route`); si no, no se usa: el toque no se acepta ("Tocá sobre el recorrido.") y la ubicación tampoco ("Tu ubicación no está sobre el recorrido. Elegí una parada o tocá sobre el recorrido."). Las paradas no se ajustan.

### Recorridos que sirven el punto (`user_shapes`)

- **Parada elegida:** los shapes cuyo nombre figura en los recorridos de la parada (con perp ≤ `stop_max_perp_m`); sin coincidencia por nombre, los shapes a ≤ `stop_fallback_perp_m`. El resto: `no_sirve_parada`.
- **Ubicación GPS o toque (`punto`):** los shapes compatibles con la posición (`compatible_shapes` de `recorrido.md`, con `tol_m` y `margin_m`); el resto: `paralela` o, si perp > `tol_m`, `usuario_fuera_del_recorrido`.

### `rem`, llegando y ya pasó

Para cada candidato del `recorrido` que sirve el punto: `rem = d_T − d_m`. `rem < 0`: no pasa (`ya_paso`). `0 ≤ rem < min_rem_m` (100 m): pasa como "llegando" (ETA 0; el modelo no se entrenó por debajo de 100 m). `rem ≥ min_rem_m`: candidato con ETA. Ningún candidato pasa: `pasado` si alguno tenía `rem < 0`; si no, `sin_candidatos`. El agrupado ("Viene", "Puede venir", "Sentido sin confirmar") y los textos son presentación y están en `docs/specs/prediccion.md`.

## Casos límite

- **Línea fuera del modelo** (`manifest.lines`) o no habilitada (`calidad.json`): no se predice. El índice 0 ("desconocida") no se usa en producción.
- **Coche quieto en cabecera** (`speed < stopped_mps` y `d_P < terminal_zone_m`, con sentido conocido): el modelo no predice cuándo sale; mostrar "en cabecera" y el ETA como cota inferior. Con `sin_confirmar`: ETA provisional con la marca "en cabecera".
- **Ping viejo**: se descuenta la antigüedad. Con más de `max_ping_age_s` (600 s) no se predice.
- **Camino de más de 39,5 km**: tramos de múltiplo de 250 m; sigue válido.
- **Hora**: siempre la del ping en UTC−3.
- **Provisional** (`sentido: sin_confirmar`): se evalúan los candidatos igual que los conocidos y se toma el ETA mínimo entre los que pasan (el error grave es que llegue antes de lo anunciado).

## Paridad

Dos verificaciones:

1. **Export:** ONNX contra PyTorch sobre 1.000 filas seen y 1.000 heldout (diferencia máxima observada 0,002 s; tolerancia 0,5 s), y referencia numpy desde lat/lon crudos contra la evaluación (< 0,5 s en las filas reconstruibles). La hace `red/paquete/` en cada armado.
2. **`core` contra la referencia:** con el `recorrido` como entrada, `packages/core` da lo mismo que la referencia Python (ajuste al recorrido y ETA de cada candidato) con el fixture de paridad que genera `red/paquete/` en CI (hoy `gen_path_parity_fixture.py`): ±0,5 s (diferencia observada ≤ 0,003 s). Con shapes superpuestos el desempate del mínimo puede variar por ruido de float32: se acepta si el shape de Python queda a ≤ 0,5 s del mínimo. Si el ETA corre en el servidor, el mismo fixture se prueba contra el servicio.

Los casos de asignación del fixture actual (sentido por geometría, provisionales, ya pasó con historial, etc.) pasan a verificarse contra el servicio de identificación de recorrido (`recorrido.md`); este contrato solo cubre lo que ocurre dado el `recorrido`.
