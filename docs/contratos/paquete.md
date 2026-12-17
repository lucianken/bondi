# Contrato: paquete de datos (versión 1)

**Estado: aprobado por el usuario (2026-12-12), con todas las propuestas como estaban** (marcadas abajo **[aprobada 2026-12-12]**). Escrito 2026-11-27 por F1.1. Las decisiones que son una propuesta (no salen de una fuente) están marcadas **[aprobada 2026-12-12]**; las cifras que faltan, **[a definir]**.

Parte: **red** (lo produce `red/paquete/`) y **backend** (lo activa el servidor). Lo consume la app, el caché y el servicio de identificación de recorrido.

## Qué es

Un corte, inmutable y versionado, de todo lo que describe la red. Lo que cambia con el tiempo y no depende del usuario viaja acá y en ningún otro lado: `LABEL_LINE_MAP`, recorridos, paradas, catálogo de líneas, modelo ONNX, parámetros del punto del usuario, calidad y habilitación por línea. Con un paquete y un lote, la app tiene todo para mostrar y predecir.

El paquete no tiene reglas de la app ni código: son datos. La app no lo interpreta más allá de lo que dice este contrato.

## Identificador

`paquete` es un string `AAAAMMDD-NN` (fecha de armado en UTC y número de armado del día, dos dígitos): `20261127-01`. **[aprobada 2026-12-12]** Es el valor que viaja en el lote y que nombra la carpeta. Se compara por igualdad, nunca por orden: "el más nuevo" lo decide el servidor, no la app.

## Estructura de carpetas

```
<base>/paquetes/<paquete>/
  manifest.json
  label_line_map.json
  catalogo.json
  parametros.json
  calidad.json
  recorridos/<línea>.json            un archivo por línea (1–199)
  paradas_compartidas/<línea>.json   un archivo por línea
  modelo/
    manifest.json                    manifest del modelo (contrato de modelo, ver modelo.md)
    path_eta.onnx
```

- `<base>` es la URL del almacenamiento de objetos (ADR 0002, Cloudflare R2) delante del dominio propio. La app la toma de su config; el servidor y el servicio de identificación de recorrido, de la suya.
- `manifest.json` es el **último** archivo que se sube. Una carpeta sin `manifest.json` no existe para nadie.
- La carpeta es inmutable: nunca se reescribe un archivo de un paquete publicado. Un cambio es un paquete nuevo. Cada archivo se sirve con `Cache-Control: public, max-age=31536000, immutable`.
- **Un solo conjunto de recorridos:** `recorridos/<línea>.json` es el archivo que usa el modelo (celdas y paradas por tramo), el servicio de identificación de recorrido (asignación) y la app (dibujo y paradas). No hay otra copia en el paquete ni en ningún otro lado (ver "Regla de los recorridos").

## `manifest.json`

| Campo | Tipo | Obligatorio | Significado |
|---|---|---|---|
| `contrato` | entero | sí | Versión de este contrato con que se armó el paquete (hoy `1`). |
| `paquete` | string | sí | Identificador (arriba). Igual al nombre de la carpeta. |
| `creado` | string ISO 8601 UTC | sí | Cuándo se armó. |
| `red` | string | sí | Versión del paquete Python `red` con que se armó (tag de git, p. ej. `red-0.3.0`). Es la versión de las reglas, del export y del validador. |
| `contratos` | objeto | sí | Versión de cada contrato con que es compatible el contenido: `{ "paquete": 1, "lote": 1, "recorrido": 1, "modelo": "2.3" }`. `modelo` conserva la numeración del contrato de inferencia (ver `modelo.md`). |
| `modelo` | objeto | sí | `{ "version": "path_v4_l1_s1_r20261205", "contrato": "2.3", "lineas": 129 }`: la versión del modelo (hoy `activeModel` de `prediccion.json`), el contrato de modelo que cumple y la cantidad de líneas que trae. |
| `fuentes` | objeto | sí | De dónde salieron los datos, para auditar: `{ "label_line_map": { "sha256": "..." }, "recorridos": { "commit": "...", "fecha": "AAAA-MM-DD" }, "checkpoint": { "path": "...", "sha256": "..." } }`. Informativo: la app lo ignora. En el paquete v0 `commit` es el del repo `proyectoconsola` (`reshaped_from.shapes_repo_commit` del manifest del modelo). |
| `lineas` | objeto | sí | `{ "total": 129, "habilitadas": 118 }`. Debe coincidir con `recorridos/`, `modelo/manifest.json` y `calidad.json` (lo verifica el validador). |
| `archivos` | objeto | sí | Un campo por archivo del paquete, salvo `manifest.json`: `"<ruta relativa>": { "sha256": "<hex 64>", "bytes": <entero> }`. Es la lista completa: lo que no figura acá no es parte del paquete. |

La app baja `manifest.json` primero, verifica el `sha256` y los `bytes` de cada archivo que baja y rechaza el paquete entero ante cualquier diferencia.

## Archivos

### `label_line_map.json`

`LABEL_LINE_MAP` vigente, con su forma actual (versión 3 del mapa: `{ version, description, lines: { "<línea>": { agencies: [{agencyId, agencyName, from, to}], suffixes: [...] } }, other_lines }`). Es la única verdad de sufijo → línea, igual para entrenar y servir. La línea de un coche sale solo de acá, por el sufijo del label. Lo usa `packages/identificacion` del caché con la fecha del lote. La app no lo usa para identificar (el lote ya trae la línea); lo baja solo el laboratorio. **[aprobada 2026-12-12]** El producto no baja este archivo: `archivos` lo lista, pero la app solo baja lo que su versión necesita, y el manifest permite saltearlo. (Los pendientes, `pending_label_work.json`, no viajan: son trabajo de la red, no dato publicado.)

### `catalogo.json`

Catálogo de líneas para el inicio y la hoja de la línea.

```
{ "lineas": { "<línea>": { "color": "<hex 6, sin #>", "agencias": ["<nombre>", ...], "nombres_cortos": ["<ref>", ...] } } }
```

| Campo | Tipo | Opcional | Significado |
|---|---|---|---|
| `color` | string `[0-9a-f]{6}` | no | Color de la línea (el `color` de `line_shapes/<N>.json`). |
| `agencias` | string[] | no | Nombres de las agencias vigentes de la línea (del `LABEL_LINE_MAP`, a la fecha de armado). |
| `nombres_cortos` | string[] | no | `shortNames` del índice de recorridos. |

El `officialRef` de cada recorrido va dentro de `recorridos/<línea>.json` (por recorrido), no acá. Solo líneas 1–199 (la 148 está en el `LABEL_LINE_MAP` y no tiene recorridos: no figura en el catálogo).

### `recorridos/<línea>.json`

Un archivo por línea. Es el `lines/<línea>.json` del export del modelo (contrato 2.3) **más** lo que necesita la app para dibujar. Una sola lista de recorridos por línea:

```
{ "line": "<línea>", "shapes": [ <recorrido>, ... ] }
```

| Campo del recorrido | Tipo | Opcional | De dónde sale hoy | Quién lo usa |
|---|---|---|---|---|
| `id` | string | no | `shapeId` | todos |
| `name` | string | no | `name` del recorrido (OSM: "Línea 39 - Ramal 1: Barracas → …") | app (destino), laboratorio |
| `short_name` | string | no | `shortName` | app |
| `official_ref` | string | sí | `officialRef` (tag `official_ref` de OSM); ausente si OSM no lo tiene | app (chip) |
| `length_m` | número | no | largo del recorrido | modelo, recorrido, app |
| `points` | número[] | no | `[lat, lon, lat, lon, …]`, 6 decimales | todos (dibujo y proyección) |
| `n_cells` | entero | no | cantidad de celdas de 250 m | modelo |
| `cells` | número[] | no | `[lat, lon, …]` puntos medios de las celdas de 250 m | modelo |
| `stops_m` | número[] | no (con `stops_feature`) | paradas proyectadas, metros desde el inicio, ordenadas, `stops.decimals` decimales | modelo (paradas por tramo) |
| `stops` | objeto[] | no | `{ "id", "name", "lat", "lon" }` por parada, en el orden del recorrido (`ramales[].stops`) | app (paradas, encabezado), `paradas_compartidas` |

`stops_m` es la proyección de `stops` sobre `points`: es una derivada, y el validador la recalcula.

### `paradas_compartidas/<línea>.json`

Índice de paradas compartidas de la línea: por id de parada de la línea, las otras líneas que paran ahí.

```
{ "<id de parada>": [ { "line": "<línea>", "stopId": "<id>" }, ... ] }
```

Mismo id de nodo OSM; respaldo: parada de otra línea a ≤ 10 m con otro id (regla de `build_paradas_compartidas.js`). Una parada no compartida está bien: la pertenencia de una parada a un recorrido es la de la relación OSM, nunca por geometría.

### `parametros.json`

Parámetros que la app necesita para ubicar el punto del usuario y presentar el ETA. La app no tiene constantes propias de reglas: todo lo que no es de presentación viene de acá.

```
{
  "punto_usuario": { "tol_m": 45, "margin_m": 20, "stop_max_perp_m": 100, "stop_fallback_perp_m": 25 },
  "eta": { "ts_offset_s": 30, "min_rem_m": 100, "terminal_zone_m": 300, "stopped_mps": 0.5 },
  "ping": { "max_ping_age_s": 600 }
}
```

| Campo | Unidad | Valor v0 | De dónde sale |
|---|---|---|---|
| `punto_usuario.tol_m` | m | 45 | `assignment.tol_m` del manifest del modelo |
| `punto_usuario.margin_m` | m | 20 | `assignment.margin_m` |
| `punto_usuario.stop_max_perp_m` | m | 100 | `assignment.stop_max_perp_m` |
| `punto_usuario.stop_fallback_perp_m` | m | 25 | `assignment.stop_fallback_perp_m` |
| `eta.ts_offset_s` | s | 30 | (60 hasta 2026-12-15; medición en `historial.md`) hoy `CABA_TS_OFFSET_S` en `public/prediccion/core.js` **[aprobada 2026-12-12]**: pasa al paquete para que corregirlo no toque la app (ver `modelo.md`). |
| `eta.min_rem_m` | m | 100 | `constants.min_rem_m` del modelo |
| `eta.terminal_zone_m` | m | 300 | `constants.terminal_zone_m` (cabecera) |
| `eta.stopped_mps` | m/s | 0,5 | `constants.stopped_mps` (coche quieto) |
| `ping.max_ping_age_s` | s | 600 | `maxPingAgeS` de `prediccion.json` |

Los parámetros de la **asignación del coche** (`history_window_s`, `direction_rule`, `min_near_pings`, `min_forward_frac`, `min_net_forward_m`, `step_moving_m`, `step_jump_m`, `heading_tol_deg`) no van a la app: los lee el servicio de identificación de recorrido de `modelo/manifest.json` (`assignment`). Ver `recorrido.md`.

### `calidad.json`

Calidad por línea y habilitación. Es la lista que hoy es `enabledLines` de `prediccion.json`.

```
{ "lineas": { "<línea>": { "habilitada": true, "calidad": "baja", "nota": "motivo medido", "fantasma_pct": 12.5, "no_anunciado_pct": 8.0 } } }
```

| Campo | Tipo | Opcional | Significado |
|---|---|---|---|
| `habilitada` | booleano | no | Se predice solo si es `true` y la línea está en `modelo/manifest.json` `lines` (estados `habilitada`, `no_habilitada`, `sin_modelo`: ver `docs/specs/prediccion.md`). Cambiar de modelo no habilita líneas. |
| `calidad` | `"baja"` | sí | Aviso de calidad (hoy `quality`). Ausente = sin aviso. La línea predice igual. **Provisorio** (ADR 0009): los avisos vigentes se decidieron con el MAE del próximo coche, que ya no se usa; se revisan con la capa 1. |
| `nota` | string | sí | Motivo medido, sin punto final (hoy `qualityNote`). Opcional también con `calidad`: sin `nota`, la app muestra el aviso sin motivo (decisión del usuario 2026-12-17; hasta entonces era obligatorio con `calidad`; en producción 61, 88 y 164 llevan aviso sin motivo desde 2026-12-15). Provisorio, como `calidad`. |
| `fantasma_pct` | número (%) | sí | Bondi fantasma de la capa 1 de la línea (ADR 0009, ARQUITECTURA §5 de `prediccion colectivos`). **[a definir]**: el paquete v0 no lo trae; lo llena F1.6 cuando exista la vara. El motor de destino (F7) lo pondera. |
| `no_anunciado_pct` | número (%) | sí | Bondi no anunciado de la capa 1 de la línea. Ídem, **[a definir]**. |

El campo `mae_proximo_s` (MAE del próximo coche de la vara de producto) se quitó el 2026-12-03 (ADR 0009); ningún paquete lo trajo.

Una línea del modelo ausente de `calidad.json` es `no_habilitada`. La lista de habilitadas del paquete v0 son las 118 de `enabledLines`.

## Regla de los recorridos

**Los recorridos de dibujo son los recorridos del modelo: mismos archivos.** `recorridos/<línea>.json` es el único lugar donde existen. El modelo no tiene una copia propia (el `lines/` del export se arma desde esta fuente y se publica una sola vez). Motivo (2026-11-25/27, 42 y Trambus): con dos copias, la app dibujó el recorrido nuevo y el modelo siguió con el viejo; los coches quedaban fuera del recorrido del modelo y la app decía que no venía ninguno.

Consecuencia: si cambian los recorridos, el modelo se reexporta en el mismo armado (celdas y `stops_m` salen de los recorridos nuevos; los pesos son los mismos, F1.8). No existe un paquete con recorridos nuevos y modelo viejo.

## Cómo se publica

1. `red/paquete/` arma la carpeta localmente (export ONNX con verificación contra el checkpoint, recorridos de la fuente vigente, `manifest.json`) y corre el validador.
2. Sube los archivos al almacenamiento de objetos y al final `manifest.json`.
3. **Propone** el paquete al servidor. **[aprobada 2026-12-12]** La forma de la propuesta (llamada a un endpoint del caché desde la CI, o un archivo `propuestas/<paquete>` en el almacenamiento) la fija F2.1; el contrato solo exige que publicar no active.

Nada se borra: los paquetes viejos quedan para volver atrás. Retención **[aprobada 2026-12-12]**: se conservan los últimos 10 y los que estuvieron activos en los últimos 30 días (lo implementa F2.1).

## Quién activa

**El servidor es el dueño de la versión activa.** Secuencia:

1. El caché baja el paquete propuesto, verifica `sha256` y `bytes`, y lo carga.
2. El servicio de identificación de recorrido lo carga (`recorrido.md`, sección "Carga de paquetes") y confirma.
3. El caché valida de nuevo lo que necesita (contratos compatibles, líneas, `LABEL_LINE_MAP` sin solapamientos) y recién entonces cambia.
4. Desde el lote siguiente, cada respuesta dice `paquete: "<id>"`. El lote que identificó con el paquete A y calculó el recorrido con A dice A; nunca mezcla.

`actual.json` (`{ "activo": "<id>", "anterior": "<id>" }`) es un archivo **interno del servidor** (estado en disco del caché): no se publica ni lo lee la app. Volver atrás es poner `anterior` como `activo` y reiniciar la secuencia con ese paquete (ya está en el almacenamiento y fue validado).

**La app no elige versión:** sigue la del lote. Si `lote.paquete` no es el que tiene, baja ese paquete entero (ver `lote.md`).

## Compatibilidad N / N−1

- Cada contrato tiene número de versión. La app acepta la versión **actual y la anterior** de cada contrato (`paquete`, `lote`, `recorrido`) y rechaza la siguiente sin romperse.
- El manifest declara con qué versiones se armó (`contrato` y `contratos`). La app compara con las que sabe leer:
  - todas conocidas (N o N−1): usa el paquete;
  - alguna mayor que la suya (N+1 o más): **no lo carga**; sigue con el paquete que tenía y muestra las posiciones sin ETA hasta que se actualice la app (es la misma situación que un lote con un `paquete` que no puede leer; ver `lote.md`). No mezcla.
- `modelo` conserva su numeración (`2.3`): la app acepta el mismo mayor (`2`) y un menor igual o superior al que implementó; rechaza otro mayor (regla heredada de `checkContract`; ver `modelo.md`).
- Un paquete N−1 sigue siendo válido mientras dure el cambio: `red/paquete/` puede armar paquetes en N−1 hasta que la app nueva esté en uso.

## Qué valida el validador (F1.6)

El paquete no se propone si falla alguno. Lo corre `red/paquete/` antes de publicar y el caché al cargarlo.

1. `manifest.json` completo y de forma válida; `contratos` con versiones que el código de `red` conoce.
2. Cada archivo de `archivos` existe, con su `sha256` y `bytes`; no hay archivos fuera de `archivos` (salvo `manifest.json`).
3. Solo líneas 1–199 en `recorridos/`, `catalogo.json`, `calidad.json` y `modelo/manifest.json`.
4. Cada línea habilitada de `calidad.json` está en `modelo/manifest.json` `lines` y tiene `recorridos/<línea>.json`.
5. Si el modelo declara `stops_feature`, cada recorrido trae `stops_m`, y `stops_m` coincide con la proyección de `stops` sobre `points`.
6. **Recorridos de dibujo idénticos a los del modelo:** las celdas (`cells`, `n_cells`) y los `stops_m` de cada recorrido son los que se calculan desde `points` y `stops`; la cantidad de recorridos y de celdas coincide con `n_shapes` y `n_cells` del manifest del modelo; los pesos del ONNX no dependen de la geometría (el export lo verifica contra el checkpoint, como hoy).
7. Colores del catálogo: seis dígitos hexadecimales, uno por línea con recorridos.
8. `LABEL_LINE_MAP` sin solapamientos de vigencia (`from`/`to`) entre asignaciones del mismo sufijo, y toda línea con recorridos presente en el mapa.
9. `paradas_compartidas`: toda línea referida existe en el paquete.
10. Paridad: el ONNX contra la referencia numpy sobre un conjunto fijo de casos (tolerancia de `modelo.md`).

## Paquete v0

El paquete v0 se arma a mano con lo que existe hoy (F1.1), antes de que exista `red/paquete/`, y se verifica con el mismo validador cuando F1.6 lo tenga. Fuentes actuales (solo lectura):

| Pieza del paquete | Archivo actual | Transformación |
|---|---|---|
| `modelo/path_eta.onnx`, `modelo/manifest.json` | `prediccion colectivos/data/ml/export/path_v4_l1_s1_r20261205/` (copia en `proyectoconsola/public/models/path_v4_l1_s1_r20261205/`, 2,65 MB el ONNX; el `activeModel` vigente de `proyectoconsola/public/config/prediccion.json`) | Se copian. Del manifest se quita `files` (pasa al manifest del paquete). |
| `recorridos/<línea>.json` | `…/path_v4_l1_s1_r20261205/lines/<línea>.json` (14 MB en total, 129 líneas, 652 shapes) + `proyectoconsola/data/line_shapes/<línea>.json` | Del export se toman `id`, `name`, `short_name`, `length_m`, `n_cells`, `points`, `cells`, `stops_m`; de `line_shapes` se agregan `stops` (`ramales[].stops`) y `official_ref` (`ramales[].officialRef`). Se verifica que los `shapeId` y los `points` de ambos coincidan (el modelo se reexportó con `--reshape` desde `line_shapes` en el commit `d0fc327` de proyectoconsola, 2026-12-05; el anterior, `path_v4_l1_s1_r20261126`, desde `e92df37`, 2026-11-27). |
| `paradas_compartidas/<línea>.json` | `proyectoconsola/public/data/paradas/<línea>.json` (1,3 MB) | Se copian (las genera `build_paradas_compartidas.js`). |
| `catalogo.json` | `color` de `proyectoconsola/data/line_shapes/<línea>.json`, `shortNames` de `data/line_shapes/index.json`, agencias de `LABEL_LINE_MAP.json` (`lines[<línea>].agencies`, vigentes a la fecha de armado) | Se arma. La forma de calcular las agencias vigentes es la de `lib/agencies.js`/`js/labelLineMapUtil.js`. |
| `label_line_map.json` | `proyectoconsola/LABEL_LINE_MAP.json` (versión 3) | Se copia. |
| `parametros.json` | `assignment` y `constants` del manifest del modelo; `CABA_TS_OFFSET_S` de `proyectoconsola/public/prediccion/core.js`; `maxPingAgeS` de `prediccion.json` | Se arma con los valores de la tabla de arriba. |
| `calidad.json` | `enabledLines` (con `quality` y `qualityNote`) de `proyectoconsola/public/config/prediccion.json` | `line` → clave; `quality` → `calidad`; `qualityNote` → `nota`; `habilitada: true`. Las líneas del modelo no habilitadas (61, 88, 49, 97, 119, 153, 154, 163, 185, 193, 164) van con `habilitada: false`. Sin `fantasma_pct` ni `no_anunciado_pct`. |

Lo que **no** entra en el paquete: `ROUTE_AGENCY_MAP*.json`, `ramal_cuandosubo.json` y todo lo de CuandoSubo; `pending_label_work.json`; los volcados de OSM (`data/osm/`); los modelos anteriores.

Mientras `proyectoconsola` esté en producción sus archivos siguen siendo la fuente (Roadmap, "Transición"): el paquete v0 y los siguientes hasta el corte leen de ahí. Se mudan a `red/datos/` en F1.2 y F1.3.

## Qué cambia con cada cambio

| Cambio | Efecto en el paquete |
|---|---|
| `LABEL_LINE_MAP` nuevo | paquete nuevo |
| Recorridos o paradas nuevos | paquete nuevo, con el modelo reexportado (F1.8) |
| Modelo nuevo, mismas entradas | paquete nuevo |
| Calidad o habilitación de una línea | paquete nuevo |
| Entradas nuevas del modelo | paquete nuevo y versión nueva del contrato de modelo (se porta cómo se arman) |
| Forma de un archivo del paquete | versión nueva de este contrato, con N−1 aceptada |
