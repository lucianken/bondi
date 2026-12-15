# Inventario de porte (F0.4)

**Qué es.** La lista, archivo por archivo, de qué se muda a `bondi`, adónde, cómo y en qué tarea del roadmap (`docs/ROADMAP.md`). Se armó el 2026-11-27 leyendo los tres repos de origen; la clasificación preliminar de F0.4 se verificó fila por fila (las diferencias están en "Correcciones al roadmap", más abajo).

**Cómo se usa.** Una fila por archivo (los directorios de datos homogéneos van en una fila con la cantidad). El agente que porta toma filas por tarea del roadmap (columna "Tarea"), lee la fila y el archivo de origen, y no toca nada que no esté en su fila. Lo que no tiene fila no se porta. Un archivo partido tiene una fila acá y su partición por función o bloque en la sección de partición. Los archivos partidos se cuentan en su destino principal.

**Categorías** (el destino es siempre una de estas):

| Categoría | Qué es |
|---|---|
| `packages/core` | ETA en el teléfono, punto del usuario, agrupado, textos, motor de destino, pasos, rumbo, avance (TS, sin DOM ni red) |
| `packages/identificacion` | aplica `LABEL_LINE_MAP` a cada coche (lo usan el caché y la API del laboratorio) |
| `packages/contratos` | tipos y validadores de los contratos (paquete, lote, recorrido del coche) |
| `apps/web` | la app del producto (los dos builds comparten esto) |
| `apps/web/lab` | solo el build del laboratorio |
| `services/cache` | caché de flota (único consumidor de la API CABA) |
| `services/lab-api` | vuelta directa a la API CABA, solo laboratorio |
| `red/datos` | datos fuente y sus scripts (`LABEL_LINE_MAP`, pendientes, recorridos, paradas, OSM). **Se mudan en el corte (F1.2, F1.3), nunca antes** (ver "Transición" del roadmap) |
| `red/python` | paquete Python `red`: asignación, sentido, carga del map, entradas del modelo, referencia de inferencia |
| `red/recorrido` | servicio de identificación de recorrido (contenedor) |
| `red/paquete` | export ONNX, fixture de paridad, armado, validación y publicación del paquete |
| `docs/contratos` | contratos versionados |
| `no portar` | no entra a `bondi`. En `proyectoconsola` y `flota-historial` se archivan con el repo (queda en git); en `prediccion colectivos` significa "se queda donde está" |
| `decidir con el usuario` | no encaja claramente; no se porta hasta que el usuario conteste (sección "Para decidir con el usuario") |

**Columna "Cómo":** *mover tal cual* (mismo código, solo cambian rutas y nombres de paquete), *portar a TS* (mismo comportamiento, con paridad o tests portados), *reescribir* (se escribe de nuevo contra la spec; el archivo viejo es referencia), *partir* (cada parte a su destino; ver partición).

**Reglas de lectura que valen para todo el inventario.**
- Nada que dependa de CuandoSubo entra (`ROUTE_AGENCY_MAP*`, `csDestino`, `csRamal`, `ramal_cuandosubo.json`, `build_route_map.js`, `build_ramal_cuandosubo.js`).
- La asignación del coche no se porta a TS: la hace el servicio de identificación de recorrido con el Python original (`geo_assign.py`, `trailing_run`). Del código JS de asignación solo sobrevive lo que sirve al punto del usuario.
- Los tests que son contrato de comportamiento viajan con su código; los que prueban la implementación vieja (`vercel_bundle`, CuandoSubo) no.
- Las rutas de origen de las tablas son relativas a la raíz de cada repo.

---

## Correcciones al roadmap (verificado archivo por archivo)

El F0.4 del roadmap acierta en lo grueso. Lo que no cierra:

1. **El export necesita más módulos que los que lista el roadmap.** Faltan `prediccion/inference/path_onnx.py` (`export_onnx`, `run_onnx`, `segment_inputs_from_rows`, `input_names`), `prediccion/models/geo.py` (`ShapeGeo`), `prediccion/models/stops.py` completo (el roadmap solo nombra `stop_features_np`; el export usa también `project_stops`, `STOP_DECIMALS`, `STOP_NEXT_CAP_M`) y `ShapeIndex` de `prediccion/pipeline/projector.py` (lo usa `project_stops`). Ver "Grafo de dependencias".
2. **`path_eta.py` arrastra código del A3 y de un experimento de tránsito.** Importa `CityGridEncoder` y `TimeEncoder` de `prediccion/models/a3_eta.py` y `TrafficTable` y otras cuatro cosas de `prediccion/v2/traffic/feature.py`, aunque el modelo en producción no usa tránsito. El roadmap no lo menciona.
3. **`shapes_io.py` mezcla lo que se muda con lo del A3.** Las funciones del map (`load_label_line_data`, `resolve_label_line_index`, `resolve_label_line_map`, `load_label_line_map`) se mudan; `load_shapes`, `get_shape_points`, `build_label_line_map` y `DEFAULT_SHAPES_PATH` son del pipeline viejo (A3) y se quedan.
4. **`v2/shapes.py` no se muda**: lo que usa producción de ahí es una sola constante (`DEFAULT_LINE_SHAPES_DIR`, apuntada a `../proyectoconsola/data/line_shapes`), y en `red` esa ruta tiene que ser argumento.
5. **`encode_time_np` está en `v2/rows.py`**, que importa `pipeline/features.py` y `v2/pairs.py` (entrenamiento). Se extrae la función; el archivo no se muda. La referencia de inferencia tiene su propio `encode_time` escalar.
6. **El replay no usa `path_reference.py` ni `geo_assign.py` vivos**: usa copias fijadas en `prediccion/replay/pinned/`. La prueba de F1.5 ("replay igual con el paquete importado") no ejercita lo que se muda mientras `pinned/` siga existiendo. Ver "Riesgos de F1.5".
7. **`public/prediccion/prediccion.js` y `public/servicio.js` no son enteramente portables al `core`**: tienen carga de ONNX por `<script>` desde CDN (F4.3 lo cambia), un caché de historial en `localStorage` que deja de tener sentido (el lote ya trae los pings de 20 min) y la vuelta a `/api/vehicles` (laboratorio). Ver las filas.
8. **`scripts/instalar_modelo.js` requiere `public/prediccion/core.js` (`checkContract`).** El validador de `red/paquete/` no puede depender del cliente: el validador del manifest va a `packages/contratos` y `red/paquete` lo usa.
9. **`flota-historial` tiene su propia copia de la identificación** (`src/vehiculos.js`, "lógica copiada de `proyectoconsola/lib/vehicles.js`") y de `protobuf.js`. Hoy hay dos implementaciones de sufijo → línea; `packages/identificacion` las unifica.
10. **El caché hoy lee `ROUTE_AGENCY_MAP.json` (CuandoSubo)** del clon del `route-map-watcher` (`src/mapas.js`) y agrega `csDestino`/`csRamal` a cada coche. Todo eso sale en F2.1; el `LABEL_LINE_MAP` pasa a venir del paquete activo.

---

## 1. `proyectoconsola` (727 archivos versionados; `git ls-files`, sin `node_modules`)

Nota: `data/backup_line_shapes_2026-11-26/` existe en la carpeta pero no está versionado (untracked); no se porta ni se cuenta.

### 1.1 Raíz, documentos y datos del map

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `CLAUDE.md` | definición completa del comportamiento de la app (80 KB) | `no portar` | fuente de F0.3: se extrae a `docs/specs/` | F0.3 | F0.3 verifica que cada identificador entre comillas aparezca en una spec o en la lista de lo que no se porta |
| `readme.md` | readme de una línea | `no portar` | — | — | |
| `.gitignore` | ignorados | `no portar` | — | — | |
| `package.json` | dependencias y scripts | `no portar` | se rehace por paquete de `bondi` | F0.1 | conservar: `onnxruntime-web` 1.24.3 exacta, `gtfs-realtime-bindings`, Playwright, axe |
| `package-lock.json` | lockfile | `no portar` | — | — | |
| `playwright.config.js` | proyectos desktop y móvil de Playwright | `apps/web` | reescribir (base) | F0.1, F3.1 | la CI de `bondi` agrega WebKit en perfil iPhone |
| `server.js` | arranque local con Express | `no portar` | — | — | lo reemplaza el servidor de prueba de los E2E |
| `vercel.json` | config de Vercel | `no portar` | — | — | producto estático, ADR 0002 |
| `LABEL_LINE_MAP.json` | fuente única sufijo → línea (schema v3) | `red/datos` | mover tal cual, **en el corte** | F1.2 | hasta el corte sigue acá. La app y el caché lo reciben solo dentro del paquete |
| `pending_label_work.json` | sufijos sin resolver (`scope`, candidatas) | `red/datos` | mover tal cual, en el corte | F1.2 | |
| `PENDING_LABEL_WORK.md` | vista generada de lo pendiente | `red/datos` | mover tal cual (se regenera con `promote_pending.js --render-only`) | F1.2 | |
| `data/CHANGELOG_RECORRIDOS.md` | historial de actualizaciones de recorridos y paradas | `red/datos` | mover tal cual, en el corte | F1.3 | |
| `data/line_shapes/{N}.json` (129 archivos) | recorridos por línea: ramales, puntos, paradas, `officialRef`, `color` | `red/datos` | mover tal cual, en el corte | F1.3 | fuente única para el modelo, el servicio de identificación de recorrido y la app. ~16 MB. Hasta el corte, el armado del paquete de `bondi` lee de acá |
| `data/line_shapes/index.json` | índice `{lines:{N:{ramales, shortNames}}}` | `red/datos` | mover tal cual | F1.3 | derivado: lo regenera `build_line_shapes_index.js`; se versiona solo si el armado lo necesita como fuente |
| `data/osm/official_ref_2026-11-24.json` | volcado de relaciones OSM `route=bus` (tags) | `red/datos` | mover tal cual | F1.3 | superado por el del 2026-11-26; se conserva por el changelog |
| `data/osm/official_ref_2026-11-26.json` | ídem, el vigente (default de `build_official_ref.js`) | `red/datos` | mover tal cual | F1.3 | |
| `AGENCY_FILTER.json` | agencias del interior a excluir de la UI | `no portar` | — | — | verificado: ningún `.js` ni `.html` lo lee |
| `ROUTE_AGENCY_MAP.json` | route_id → ruta de CuandoSubo | `no portar` | — | F2.1 | CuandoSubo. Lo mantiene `route-map-watcher` (fuera del producto) |
| `ROUTE_AGENCY_MAP.2026-08-03.json` | copia fechada | `no portar` | — | — | |
| `NEW_AGENCIES_REFERENCE.md` | vista generada de sufijos pendientes post-reorg 2026-06 | `decidir con el usuario` | — | F1.2 | ver "Para decidir" (P7) |
| `FERIADOS_PROPUESTA.md` | propuesta de feriados (investigación, 2026-11-23) | `no portar` | — | F2.5 | lo vigente está en el `CLAUDE.md` (F0.3) y en `lib/feriados.js` |
| `OBA_IDENTIFICACION.md` | estudio de identificación vía CuandoSubo con la API caída | `no portar` | — | — | plan de respaldo documentado en el README de `bondiradar` y en el skill `oba_identificacion` |
| `RAMAL_RESEARCH.md` | investigación de ramales | `no portar` | — | — | |
| `RESEARCH.md` | investigación de performance (2026-03) | `no portar` | — | — | |
| `analisis_grabacion_mensual.md` | análisis de grabación mensual | `no portar` | — | — | existe también en `prediccion colectivos` |
| `informacion de wikipedia.txt` | notas | `no portar` | — | — | |
| `benchmark_results.json`, `benchmark_delta_results.json` (2) | salidas de benchmarks | `no portar` | — | — | |
| `ejemplos/` (5 archivos) | respuestas de ejemplo de OBA/CuandoSubo | `no portar` | — | — | `example apis.txt` trae una key de CuandoSubo: no copiarla |
| `models/eta_a3_final.onnx` | modelo A3 viejo | `no portar` | — | — | |

### 1.2 `public/` (frontend)

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `public/index.html` | HTML de la SPA | `apps/web` | reescribir | F3.1, F3.4 | |
| `public/styles.css` | estilos | `apps/web` | reescribir (Tailwind y sistema de diseño) | F3.3 | |
| `public/app.js` | SPA: router, home, línea, mapa, hoja, lista, destino, avance, "Pasó", reportes (1402 líneas) | `apps/web` | reescribir contra las specs de F0.3 | F3.4-F3.6 | lo que haga con `csDestino`, `csRamal`, `ramalMap`, `ramalCsNow`, `track`, el fallback a `/api/*` y la asignación no se reescribe. El panel por coche y el "Pasó" completo van al laboratorio |
| `public/consola.js` | modo consola: tabla de flota, filtros, descarga JSON, panel de predicción (509 líneas) | `apps/web/lab` | reescribir | F3.8 | pide al caché y a `lab-api`; panel de diagnóstico con candidatos del `recorrido` |
| `public/ubicacion.js` | filtro de ubicación de la consola (bbox del grabador, límite de CABA) | `apps/web/lab` | portar a TS (puro) | F3.8 | el test es `ubicacion.test.js` |
| `public/config/caba_limite.json` | polígono del límite de CABA | `apps/web/lab` | mover tal cual | F3.8 | solo lo usa la consola |
| `public/avance.js` | banda de avance del coche entre pings | `packages/core` | portar a TS | F3.2 | `shape` con `{n, lat, lon, cum}`; la posición del coche sobre el recorrido sale de `recorrido.candidatos[].d_m` y no de `trackOnShape` |
| `public/rumbo.js` | rumbo derivado de las posiciones | `packages/core` | portar a TS | F3.2 | |
| `public/pasos.js` | registro "Pasó" en `localStorage` (storage inyectado) | `packages/core` | portar a TS | F3.2, F5.4 | la lógica es una sola; el botón y el exportar JSON completos son del laboratorio, el "Pasó / No pasó" simple va dentro de "Reportar" |
| `public/servicio.js` | cliente del caché: cadencia, reintentos, antigüedad, normalización del lote | `packages/core` | portar a TS | F3.2, F2.1 | el lote nuevo (contrato 2) lo valida `packages/contratos`. La vuelta (`fallback()` a `/api/vehicles`) queda detrás de una opción que solo activa el laboratorio. Sin base configurada ya no existe el modo apagado en el producto: el producto solo habla con el caché |
| `public/manifest.webmanifest` | manifest de la PWA | `apps/web` | reescribir | F4.1, F4.2 | lo genera `vite-plugin-pwa`; nombre e íconos dependen de F2.8 |
| `public/icon.svg` | ícono | `decidir con el usuario` | — | F2.8 | ver "Para decidir" (P4) |
| `public/vendor/leaflet/` (7 archivos) | Leaflet vendorizado (JS, CSS, 5 imágenes) | `no portar` | se instala por npm (`leaflet`) | F3.1 | verificar la versión de `leaflet.js` antes de fijarla |

### 1.3 `public/prediccion/`, `public/config/`, `public/models/`, `public/data/`

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `public/prediccion/core.js` | geometría, normalizaciones, asignación, ETA, textos (645 líneas) | `packages/core` | **partir** (ver 1.7) | F3.2 | la parte del punto del usuario y del ETA se porta a TS; la asignación del coche y lo de CuandoSubo no |
| `public/prediccion/prediccion.js` | `window.Prediccion`: config, manifest, carga diferida de ONNX, historial cliente, `predict`, `track` | `packages/core` | **partir** | F3.2, F4.3 | portar: `lineStatus`, `overview`, `prepare`/`loadLineBundle`, `snap`, `predict` (consumiendo `recorrido`), `shapeLabel`, `dependsOnText`, `versionInfo`. A `apps/web`: `loadOrt`/`loadSession` (hoy `<script>` con SRI desde jsdelivr; F4.3 lo sirve del dominio propio). No portar: `loadRamalCs`/`ramalCsNow`, `cacheLoad`/`cacheSave`/`record`/`forget` (historial en `localStorage` `bondi.hist.v1.*`, el lote ya trae 20 min) y `track` |
| `public/config/prediccion.json` | `activeModel`, `maxPingAgeS`, `enabledLines` con `quality`/`qualityNote` | `decidir con el usuario` | — | F1.1, F3.7 | la calidad por línea va al paquete (contrato 1), pero no está dicho dónde vive la fuente (P3) |
| `public/config/servicio.json` | URL base del caché | `no portar` | — | F3.7 | lo reemplaza la config remota única |
| `public/config/ramal_cuandosubo.json` | tabla ramal CuandoSubo → shapes | `no portar` | — | F1.4 | CuandoSubo |
| `public/models/path_v2c_l1_s1/` (14 archivos) | modelo v2c, 12 líneas | `no portar` | — | F1.1 | el paquete v0 sale del export de `prediccion colectivos/data/ml/export/` |
| `public/models/path_v3_l1_s1/` (50 archivos) | modelo v3, 48 líneas | `no portar` | — | F1.1 | ídem |
| `public/models/path_v4_l1_s1/` (131 archivos) | modelo v4 con los shapes del entrenamiento | `no portar` | — | F1.1 | ídem |
| `public/models/path_v4_l1_s1_r20261205/` (131 archivos) | modelo en producción desde 2026-12-05 (reexportado con los recorridos del 2026-12-05; antes `path_v4_l1_s1_r20261126`, 2026-11-27 → 2026-12-05) | `no portar` | — | F1.1 | el `.onnx` es idéntico al de `prediccion colectivos/data/ml/export/path_v4_l1_s1_r20261205/`. La fuente del paquete v0 es ese export |
| `public/data/paradas/{N}.json` (129 archivos) | índice de paradas compartidas por línea (generado) | `no portar` | — | F1.1, F1.3 | derivado de `line_shapes`: lo regenera el armado con `build_paradas_compartidas.js` y viaja en el paquete |

### 1.4 `lib/`, `js/`, `api/`

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `lib/vehicles.js` | normalización de entidades, identificación por sufijo, descarga por agencia y global, caché de stale | `services/cache` | **partir** (ver 1.8) | F2.1, F2.3 | también a `packages/identificacion`, `services/lab-api`; lo de CuandoSubo no |
| `lib/protobuf.js` | decodifica GTFS-RT | `services/cache` | mover tal cual | F2.1 | duplicado en `flota-historial/src/protobuf.js`: queda una sola copia. `services/lab-api` también la necesita (P2) |
| `js/labelLineMapUtil.js` | `buildSuffixEntries`, `buildLineAgencyIndex` (schema v3, vigencias) | `packages/identificacion` | portar a TS | F2.1 | la app no lo usa; lo usan caché y `lab-api`. Absorbe `indiceSufijos` de `flota-historial/src/vehiculos.js` |
| `lib/feriados.js` | feriados nacionales (ArgentinaDatos + Ley 27.399) | `services/cache` | portar | F2.5 | `createHolidayLoader` del cliente (en `core.js`) queda para el respaldo en `localStorage` |
| `lib/paradas_compartidas.js` | `buildSharedIndex` (lógica pura) | `red/datos` | mover tal cual | F1.3 | |
| `lib/lines.js` | catálogo de líneas para el home (une `index.json` con el map, color normalizado) | `red/paquete` | reescribir (armado del catálogo del paquete: colores, agencias, `officialRef`) | F1.1, F1.6 | |
| `lib/agencies.js` | agencias vigentes del map | `services/lab-api` | portar | F2.3 | la consola pide la flota por agencia |
| `lib/api.js` | handlers `/api/vehicles`, `/api/fleet`, `/api/lines`, `/api/agencies`, `/api/line-shapes`, `/api/feriados` | `services/lab-api` | **partir**: `vehicles` y `fleet` (por agencia y global) a `lab-api`; `feriados` al caché; `lines`, `agencies` (para el home), `line-shapes` no se portan (viajan en el paquete) | F2.3, F2.5 | |
| `lib/line_shapes.js` | lee `data/line_shapes/{N}.json` | `no portar` | — | — | lo reemplaza el paquete |
| `lib/eta_predict.js` | VP + features de ETA del cliente A3 | `no portar` | — | — | |
| `lib/app.js` | Express con los handlers | `no portar` | — | — | |
| `api/vehicles.js`, `api/fleet.js`, `api/lines.js`, `api/line-shapes.js`, `api/agencies.js`, `api/feriados.js` (6) | envoltorios de Vercel de los handlers | `no portar` | — | — | |

### 1.5 `scripts/`

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `scripts/resolve_pending.js` | resolución interactiva de sufijos pendientes | `red/datos` | mover tal cual, en el corte | F1.2 | |
| `scripts/promote_pending.js` | valida solapamientos, regenera el MD, sincroniza el espejo | `red/datos` | mover tal cual, quitando la sincronización del espejo `../prediccion colectivos/LABEL_LINE_MAP.json` | F1.2 | el espejo se borra en F1.2. Revisar la línea que dice "resueltos contra ROUTE_AGENCY_MAP fresco" (CuandoSubo) |
| `scripts/build_line_shapes_index.js` | regenera `index.json` y las paradas compartidas | `red/datos` | mover tal cual | F1.3 | la salida de paradas pasa de `public/data/paradas/` al armado del paquete |
| `scripts/build_paradas_compartidas.js` | genera el índice de paradas compartidas | `red/datos` | mover tal cual | F1.3 | ídem |
| `scripts/build_official_ref.js` | agrega `officialRef` a los recorridos desde el volcado OSM | `red/datos` | mover tal cual | F1.3 | probado en `official_ref.test.js` |
| `scripts/instalar_modelo.js` | valida el manifest de un export (contrato 2.x, `assignment`, sha256, tamaños) y lo instala | `red/paquete` | reescribir (base del validador) | F1.6 | hoy hace `require('../public/prediccion/core.js')` para `checkContract`: ese chequeo pasa a `packages/contratos`. Origen por defecto `../prediccion colectivos/data/ml/export/` |
| `scripts/prune_candidates.js` | poda candidatas del pending por eliminación | `decidir con el usuario` | — | F1.2 | ver "Para decidir" (P7) |
| `scripts/build_new_agencies_ref.js` | genera `NEW_AGENCIES_REFERENCE.md` desde el map y `ROUTE_AGENCY_MAP.json` | `decidir con el usuario` | — | F1.2 | ver P7 |
| `scripts/build_route_map.js` | arma `ROUTE_AGENCY_MAP.json` desde CuandoSubo | `no portar` | — | — | CuandoSubo |
| `scripts/build_ramal_cuandosubo.js` | arma `ramal_cuandosubo.json` | `no portar` | — | — | CuandoSubo |
| `scripts/vehicles_map.js` | arma un HTML de depuración desde fixtures | `no portar` | — | — | |
| `scripts/fetch_live_vp.js` | baja VP en vivo y cruza con `ROUTE_AGENCY_MAP` | `no portar` | — | — | análisis |
| `scripts/analyze_ramales.js`, `analyze_new_suffixes.js`, `analyze_multiline_suffixes.js` (3) | análisis sobre snapshots | `no portar` | — | — | |
| `scripts/benchmark_delta.js`, `benchmark_agencies_sub200.js` (2) | benchmarks de la API | `no portar` | — | — | |
| `scripts/update_agencies_2026-06.js`, `fix_agency_by_live_feed.js` (2) | correcciones de una sola vez tras la reorganización de flota del 2026-06-11 | `no portar` | — | — | sin scripts de una sola vez (reglas anti-deuda) |
| `scripts/build_label_line_map.legacy.js` | generador de un schema viejo | `no portar` | — | — | marcado "LEGACY, no usar" |

### 1.6 `test/`

Los tests de comportamiento viajan con su código. Los que dependen de la API vieja (`/api/*`) se reescriben contra el servicio correspondiente.

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `test/backend/avance.test.js` | banda de avance | `packages/core` | portar a TS | F3.2 | |
| `test/backend/rumbo.test.js` | rumbo | `packages/core` | portar a TS | F3.2 | |
| `test/backend/pasos.test.js` | registro "Pasó" | `packages/core` | portar a TS | F3.2 | |
| `test/backend/servicio.test.js` | cliente del servicio de historial | `packages/core` | portar a TS | F3.2 | agregar casos del lote nuevo (`paquete`, `recorrido`) |
| `test/backend/prediccion_texto.test.js` | `describeEta` ("ahora", "Viene", etc.) | `packages/core` | portar a TS | F3.2 | |
| `test/backend/prediccion_fila.test.js` | `rowLabel` (chip, ramal, destino) | `packages/core` | portar a TS, sacando los casos de CuandoSubo (chip por `shortName`, `csDestino`) | F3.2 | conservar los de `official_ref` y destino OSM |
| `test/backend/prediccion_calidad.test.js` | `lineQuality` y aviso de calidad | `packages/core` | portar a TS | F3.2 | |
| `test/backend/prediccion_paridad.test.js` | paridad JS contra Python (7.502 casos + ajustes al recorrido) con `onnxruntime-web` | `packages/core` | portar a TS, contra el fixture que genera F1.6 y dado el `recorrido` | F3.2, F1.6 | el fixture no se versiona |
| `test/backend/tiempos_ping.test.js` | `ts_age_s`, `snapshotTs`, ETA con `CABA_TS_OFFSET_S`, `Cache-Control: no-store` | `packages/core` | **partir**: `ts_age`, descuento y offset a `core`; `snapshotTs` por coche y `no-store` de `/api/vehicles` a `lab-api` | F3.2, F2.3 | |
| `test/backend/vehicles_identification.test.js` | cada línea devuelve exactamente los coches de su sufijo; 19/133/140/184 no se mezclan | `packages/identificacion` | reescribir contra la API de identificación | F2.1 | contrato de "línea solo por sufijo" |
| `test/backend/vehicles_vigencias.test.js` | vigencias por fecha de Buenos Aires y bordes horarios | `packages/identificacion` | reescribir | F2.1 | el caso de `/api/lines` informando la fecha va al paquete |
| `test/backend/vehicles_cs_destino.test.js` | `csDestino`, `csRamal` | `no portar` | — | — | CuandoSubo. Rescatar el caso "la línea se decide por sufijo aunque el route_id sea de cualquier otra cosa" (ya cubierto por 19/133/140/184) |
| `test/backend/fleet_global.test.js` | equivalencia JSON/protobuf, `/api/fleet?all=1`, timeouts, sin fallback servidor | `services/lab-api` | reescribir | F2.3 | los casos de normalización JSON = protobuf van a `services/cache` (P2) |
| `test/backend/fleet.test.js` | `/api/fleet` por agencia, `/api/agencies` | `services/lab-api` | reescribir | F2.3 | |
| `test/backend/vehicles_agency.test.js` | pide solo `agency_id`, varias agencias, stale por agencia | `services/lab-api` | reescribir | F2.3 | |
| `test/backend/vehicles_cache.test.js` | descarga compartida, stale, 502, timeout | `services/lab-api` | reescribir | F2.3 | |
| `test/backend/vehicles_contract.test.js` | forma y tipos de `/api/vehicles`, datos sucios, 404/400, `/api/lines`, path traversal de `line-shapes` | `services/lab-api` | **partir**: forma, datos sucios, `no-store`, línea inexistente y parámetro malicioso a `lab-api`; `/api/lines` y `line-shapes` no se portan | F2.3 | |
| `test/backend/feriados.test.js` | feriados y `dow` | `services/cache` | portar | F2.5 | la parte `dow = domingo` en feriado (usa `core.js`) va a `packages/core` |
| `test/backend/instalar_modelo.test.js` | validación del manifest y la instalación | `red/paquete` | reescribir con el validador | F1.6 | |
| `test/backend/official_ref.test.js` | `build_official_ref.js` | `red/datos` | mover tal cual | F1.3 | |
| `test/backend/paradas_compartidas.test.js` | `lib/paradas_compartidas.js` | `red/datos` | mover tal cual | F1.3 | |
| `test/backend/ubicacion.test.js` | filtro de ubicación | `apps/web/lab` | portar a TS | F3.8 | |
| `test/backend/ramal_cuandosubo.test.js` | parche de ramal de CuandoSubo | `no portar` | — | — | CuandoSubo |
| `test/backend/vercel_bundle.test.js` | el bundle de `api/` de Vercel | `no portar` | — | — | |
| `test/e2e/app.spec.js` | 52 tests de la SPA (home, línea, mapa, hoja, a11y con axe) | `apps/web` | reescribir contra el arranque nuevo (servidor de prueba y caché falso); mantener `data-testid` | F3.4-F3.6 | son el contrato de comportamiento. Un test que haya que cambiar de fondo se discute en la tarea |
| `test/e2e/prediccion.spec.js` | 36 tests de predicción (incluye 39 y 180 sin errores de consola) | `apps/web` | reescribir; intercepta el CDN y sirve `onnxruntime-web` desde `node_modules` | F3.6 | los casos de coche con ramal de CuandoSubo no |
| `test/e2e/servicio.spec.js` | 20 tests del servicio de historial en la app | `apps/web` | reescribir contra el lote nuevo | F3.6 | los de la vuelta a `/api/vehicles` van al laboratorio |
| `test/e2e/suavidad.spec.js` | sin parpadeo (9) | `apps/web` | reescribir | F3.5 | |
| `test/e2e/transicion.spec.js` | transición entre líneas (4) | `apps/web` | reescribir | F3.5 | |
| `test/e2e/zoom.spec.js` | zoom (2) | `apps/web` | reescribir | F3.5 | |
| `test/e2e/consola.spec.js` | modo consola (23) | `apps/web/lab` | reescribir | F3.8 | |
| `test/support/fake_ba_api.js` | API CABA falsa que sirve `vp_live_2026-07-15.json` en JSON y protobuf | `services/cache` | portar | F2.1 | también la usan `lab-api` y los E2E de la app |
| `test/support/harness.js` | arma la app Express con la API falsa | `services/lab-api` | reescribir | F2.3 | |
| `test/support/mapwalk.js` | lee el map para derivar la expectativa de cada test | `packages/identificacion` | portar | F2.1 | soporte de los tests de identificación |
| `test/support/e2e-env.js` | entorno de Playwright | `apps/web` | reescribir | F3.1 | |
| `test/support/e2e-server.js` | servidor de los E2E (Express + API falsa) | `apps/web` | reescribir (servidor de prueba y caché falso) | F3.4 | |
| `test/support/run_full.js` | corre todo en serie | `no portar` | — | — | lo reemplaza la CI |
| `test/fixtures/vp_live_2026-07-15.json` | flota real del 2026-07-15 (14 MB, 14.814 entidades) | `services/cache` | mover | F2.1 | fixture de la API falsa. 14 MB: ver P8 |
| `test/fixtures/path_parity.json` | fixture de paridad JS/Python (35 MB) | `no portar` | — | F1.6 | se genera en CI, sin archivos grandes versionados |
| `test/fixtures/vp.json`, `vp_live.json` (2) | snapshots VP (idénticos entre sí) | `no portar` | — | — | solo los usan scripts de análisis |
| `test/fixtures/vp_live_2026-04-17.json`, `vp_live_2026-07-12.json`, `vp_snap2.json`, `vps.json` (4) | snapshots VP | `no portar` | — | — | solo scripts de análisis |
| `test/fixtures/cs_agency_56.json`, `ramal_analysis.json` (2) | CuandoSubo y análisis de ramales | `no portar` | — | — | |
| `test/fetch_fixtures.js` | baja fixtures de la API real | `no portar` | — | — | |
| `test/test_server_lineshapes.js` | prueba `/api/line-shapes` | `no portar` | — | — | |

### 1.7 Partición de `public/prediccion/core.js` (645 líneas)

Regla: lo que decide a qué recorrido y sentido va un coche se hace en el servicio de identificación de recorrido (Python); en el teléfono queda lo que depende del punto del usuario y del ETA, **dado el `recorrido`** (`candidatos: [{shape_id, p, sentido, d_m}]`).

| Bloque (líneas) | Destino | Cómo | Notas |
|---|---|---|---|
| Constantes: `CONTRACT_MAJOR_SUPPORTED`, `FALLBACK_TLB_S`, `PROJECT_TIE_M`, `FALLBACK_M`, `CABA_TS_OFFSET_S`, `LLEGANDO_UMBRAL_S` (14-29) | `packages/core` | portar a TS | `CABA_TS_OFFSET_S = 30` (medido con pasos en campo, 2026-12-15; antes 60): pasa a parámetro del paquete o de la config remota |
| `DIRECTION_RULE`, `ASSIGNMENT_KEYS` (26-30) | `packages/contratos` | portar el chequeo; el teléfono lee del manifest solo `tol_m`, `margin_m`, `stop_max_perp_m`, `stop_fallback_perp_m` | el resto de `manifest.assignment` es del servicio de identificación de recorrido |
| `checkContract` (33) | `packages/contratos` | portar a TS | lo usan el teléfono y el validador de `red/paquete` |
| `Shape` (49-128): proyección sobre el recorrido, `latlonAt`, empate `PROJECT_TIE_M` | `packages/core` | portar a TS | espejo de `path_reference.Shape` (paridad) |
| `buildBundle` (132) | `packages/core` | portar a TS | construye shapes desde manifest + `lines/<N>.json` del paquete |
| `angleDiffDeg` (129), `forwardFraction` (240), `directionFromGeometry` (266), `directionFromHistory` (291) | `no portar` | — | asignación del coche: la hace `red/recorrido` con `geo_assign.py` |
| `compatibleShapes` (254) | `packages/core` | portar a TS, **solo para el punto del usuario** | el mismo criterio (T, M) que `geo_assign.compatible_shapes`: dos implementaciones de una regla, con test de paridad contra Python (excepción aceptada en "Qué queda en el teléfono") |
| `userShapes` (318) | `packages/core` | portar a TS | parada: shapes que la tienen en su lista; punto: los compatibles |
| `snapToRoute` (527) | `packages/core` | portar a TS | |
| `encodeTime`, `baDate`, `DOW_DOMINGO` (148-163) | `packages/core` | portar a TS | `dow` = domingo en feriado; la referencia Python no tiene el parámetro de feriados (ver riesgos) |
| `createHolidayLoader` (165) | `packages/core` | portar a TS (fetch y storage inyectados) | respaldo en `localStorage` (F2.5) |
| `clip`, `stateVector`, `lowerBound`, `stopFeatures`, `buildSegments` (182-239) | `packages/core` | portar a TS | entradas del ONNX; paridad con `path_reference` |
| `lastBus` (341) | `packages/core` | portar a TS | coche de adelante, con los pings de los otros coches del lote |
| `predictFromRaw` (396-479), parte de asignación: `pos`, `geo`, `own`, el ciclo por shape con `directionFromHistory`, `onlyShapes`, `csSense`, descartes `coche_fuera_del_recorrido`, `sentido_incoherente` | `no portar` | — | lo reemplaza `recorrido.candidatos` |
| `predictFromRaw`, parte de ETA: `rem`/`ya_paso`/`llegando`, `lastBus`, `buildSegments`, `runNet`, descuento (`age + tsOffsetS`), `en_cabecera`, `eta_consumed`, grupo `seguro`/`puede_venir`/`provisional` | `packages/core` | reescribir como función que recibe `candidatos` del `recorrido` | el grupo sale de `p` y `sentido` en vez de salir de la asignación local |
| `ramalCsShapes` (384), `csDestinoTexto` (589) | `no portar` | — | CuandoSubo |
| `trackOnShape` (481) | `no portar` | — | el avance usa `recorrido.candidatos[].d_m` |
| `makeOrtRunner` (499) | `packages/core` | portar a TS | `ort` inyectado |
| `describeEta` (540), `normFlechas` (560), `osmDestino` (566), `lineQuality` (639) | `packages/core` | portar a TS | |
| `rowLabel` (611) | `packages/core` | portar a TS **sin** la rama de CuandoSubo | chip: `officialRef` del recorrido asignado si es seguro; si no, el número de la línea; destino: el de OSM |

### 1.8 Partición de `lib/vehicles.js` (354 líneas)

| Bloque | Destino | Cómo | Notas |
|---|---|---|---|
| `todayBA` | `packages/identificacion` | portar | fecha de vigencia en `America/Argentina/Buenos_Aires`, reloj inyectado |
| `entriesFor`, `agenciesFor` (cachés por fecha de `buildSuffixEntries` y `buildLineAgencyIndex`) | `packages/identificacion` | portar | |
| `isNum`, `hasOwn`, `toNum`, `rawFromJson`, `rawFromProto`, `normalizeRaw`, `maxTs`, `normalizeEntity`, `normalizeProtoEntity`, `BBOX` | `services/cache` | portar | validación (label con guion, lat/lon no cero, bbox AMBA). `lab-api` necesita lo mismo: P2 |
| `fetchUpstream`, `download`, `downloadGlobal`, `snapshot` (en vuelo compartido, stale, timeouts, credenciales) | `services/lab-api` | portar | el caché ya tiene su descarga con pedidos de respaldo (`crearDescargaCaba`) |
| `forLine`, `columnar`, `fleet`, `fleetGlobal`, `FLEET_COLS` | `services/lab-api` | portar | quitar `csDestino`/`csRamal` de las filas |
| `SHORTNAME_DISPLAY`, `SHORTNAME_LINE`, `lineOfShortName`, `routeFor`, `csDestinoOf`, `csRamalOf`, `routes()`/`getRouteMap` | `no portar` | — | CuandoSubo |

---

## 2. `prediccion colectivos` (1.982 archivos versionados; solo se listan los de producción)

Todo archivo que no aparece en esta sección **se queda** (grabadores, datasets, entrenamiento, evaluación, replay, experimentos, `legacy/`, `docs_old/`, código del A3, `data/ml`). En esta tabla `no portar` significa "se queda donde está". Los archivos que se mudan se borran del repo recién cuando F1.5 pasa su prueba de equivalencia, y dejan un `import` del paquete `red` por versión.

**Ventana de F1.5:** mientras dure no se tocan `prediccion/v2/geo_assign.py`, `prediccion/inference/path_reference.py`, `prediccion/scripts/export_path_onnx.py`, `gen_path_parity_fixture.py` ni `prediccion/pipeline/shapes_io.py`. Esta lista agrega los que el roadmap no nombra y que la mudanza también toca: `prediccion/models/stops.py`, `prediccion/models/path_eta.py`, `prediccion/models/geo.py`, `prediccion/models/a3_eta.py`, `prediccion/inference/path_onnx.py`, `prediccion/pipeline/projector.py`, `prediccion/v2/rows.py`, `prediccion/replay/pinned/`.

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `prediccion/v2/geo_assign.py` | asignación de ping a recorrido y sentido (T, M, `trailing_run`, sentido por geometría); 228 líneas, solo numpy | `red/python` | mover tal cual | F1.5 | lo usan también el pipeline (`v2/build.py`, `v2/day.py`, `scripts/run_v2c.py`, `pipeline/projector.py`) y el replay: quedan importando `red` |
| `prediccion/inference/path_reference.py` | referencia numpy de la inferencia (`predict_from_raw`, `load_bundle`, `snap_to_route`, `user_shapes`, `last_bus`, `build_segments`, `encode_time`); 411 líneas | `red/python` | mover tal cual, adoptando los extras de la copia fijada del replay (ver riesgos R4) | F1.5 | de `prediccion` solo importa `models.stops.stop_features_np` y `v2.geo_assign`; trae su propia `Shape` y no usa `ShapeIndex` |
| `prediccion/pipeline/shapes_io.py` | helpers de `line_shapes.json` y `LABEL_LINE_MAP.json` | `red/python` | **partir**: `load_label_line_data`, `resolve_label_line_index`, `resolve_label_line_map`, `load_label_line_map` a `red`; `load_shapes`, `get_shape_points`, `build_label_line_map`, `DEFAULT_SHAPES_PATH` (A3, `data/line_shapes.json`) se quedan | F1.5, F1.2 | las funciones del map las usan `v2/build.py`, `v2/day.py`, `v2/select_lines.py`, `v2/compare_*.py`, `replay/run.py` y varios experimentos; las del A3 las usan `models/trainer.py`, `train.py`, `serve.py`, `scripts/validate_projection.py` |
| `prediccion/models/stops.py` | paradas por tramo: `project_stops`, `load_shape_stops`, `stop_features_np`, `STOP_DECIMALS`, `STOP_NEXT_CAP_M` | `red/python` | mover tal cual (66 líneas) | F1.5 | lo usan `path_reference` (`stop_features_np`), el export, `path_eta` y `train_path.py`, `v2/stop_targets.py`: el entrenamiento importa `red`. `project_stops` necesita `ShapeIndex` (P1) y `load_shape_stops` la ruta de recorridos (argumento, no `DEFAULT_LINE_SHAPES_DIR`) |
| `prediccion/v2/rows.py` | filas de entrenamiento v2 | `red/python` | **partir**: solo `encode_time_np` (9 líneas) a `red`; el resto se queda (importa `pipeline/features.py` y `v2/pairs.py`) | F1.5 | junto con `encode_time` de `path_reference`, en un módulo de tiempo; test de que ambos dan lo mismo |
| `prediccion/v2/shapes.py` | `LineShapes`, `ShapeInfo`, constantes de rutas (`DEFAULT_LINE_SHAPES_DIR` = `../proyectoconsola/data/line_shapes`) | `no portar` | — | F1.5 | lo de producción que usa es la ruta: en `red` es un argumento. Lo usan unos 25 módulos de entrenamiento |
| `prediccion/pipeline/projector.py` | `ShapeIndex`, `haversine_m`, `polyline_length_m`, proyección de viajes, `best_shape_for_trip` | `decidir con el usuario` | — | F1.5, F1.6 | el export necesita `ShapeIndex` (vía `project_stops`); el resto es del pipeline (P1) |
| `prediccion/models/path_eta.py` | definición del modelo por tramos (`PathETAModel`, `build_path_segments`, `build_shape_table`, `build_stop_key`, `stop_features`, `IndexMaps`) más código de entrenamiento (`table_to_batch`, `PathETADataset`, `pinball`, `band_*`, `predict_path`, `path_traffic_coverage`); 569 líneas | `red/paquete` | **partir**: definición del modelo y helpers de tramos (hasta la línea ~360) a `red`; lo de entrenamiento (desde `PATH_COLS`) se queda e importa la definición de `red` | F1.5, F1.6 | arrastra `a3_eta` y `v2/traffic/feature.py` (P5). `load_shape_points` usa `DEFAULT_LINE_SHAPES_DIR` |
| `prediccion/models/a3_eta.py` | encoders y modelo del A3 | `red/paquete` | **partir**: solo `TimeEncoder` y `CityGridEncoder` (los importa `path_eta`); `TrajectoryEncoder`, `FleetEncoder`, `A3ETAModel` se quedan | F1.6 | código del A3: dependencia de producción hacia el A3 (P5) |
| `prediccion/v2/traffic/feature.py` | tabla y features de tránsito (experimento) | `decidir con el usuario` | — | F1.6 | `path_eta` importa `TrafficTable`, `last_complete_window`, `N_NORM`, `N_POOLED`, `SPEED_NORM_MPS`, `TRAFFIC_DIM` aunque el modelo de producción no usa tránsito (P5) |
| `prediccion/models/geo.py` | `ShapeGeo` (recorrido con distancia acumulada), `ShapeGeoStore`, `geo_coords` | `red/paquete` | **partir**: `ShapeGeo` a `red` (lo usa el export); `ShapeGeoStore` y `geo_coords` (A3, `eta_dataset.py`) se quedan | F1.6 | el roadmap no lo nombra |
| `prediccion/inference/path_onnx.py` | envoltorio exportable (`PathETAOnnx`), `export_onnx`, `run_onnx`, `segment_inputs_from_rows`, `input_names` | `red/paquete` | mover tal cual | F1.6 | el roadmap no lo nombra; el export no corre sin él |
| `prediccion/scripts/export_path_onnx.py` | del checkpoint a `path_eta.onnx` + `manifest.json` + `lines/<N>.json`; `--reshape` | `red/paquete` | mover, con la ruta de recorridos como argumento obligatorio y sin `_git_head` fijo a `proyectoconsola` | F1.6, F1.8 | `--reshape` es la base de F1.8. `experiments/recorridos_nuevos_42/reexport.py` lo importa |
| `prediccion/scripts/gen_path_parity_fixture.py` | fixture de paridad JS/Python | `red/paquete` | mover y reescribir: que genere casos dado el `recorrido` y se corra en CI sin versionar el JSON | F1.6, F3.2 | hoy escribe por defecto en `../proyectoconsola/test/fixtures/path_parity.json`. Usa `G.angle_diff_deg`, `G.shape_heading` y `G.direction_from_geometry` para armar casos |
| `prediccion/INFERENCIA_PATH.md` | contrato de inferencia v2.3 (24 KB) | `docs/contratos` | mover y actualizar a la arquitectura nueva | F1.1, F1.4 | hoy describe la asignación en el cliente (§4); eso pasa a ser el contrato de recorrido (ADR 0006) |
| `prediccion/label_map/scan_suffix_changes.py` | scan de sufijos nuevos y desaparecidos en las grabaciones | `decidir con el usuario` | — | F1.2 | el roadmap lo manda a `red/datos`, pero depende de `Z:\grabaciones` (P6) |
| `prediccion/label_map/apply_scan_results.py` | aplica el scan al map y al pending | `decidir con el usuario` | — | F1.2 | escribe en `../proyectoconsola` y lee `ROUTE_AGENCY_MAP` (P6) |
| `LABEL_LINE_MAP.json` (raíz) | espejo del map | `no portar` | se **borra** en F1.2 | F1.2 | lo leen `grabador_cuandosubo/config.py` y unas 17 referencias a `DEFAULT_LABEL_MAP`: repuntar antes de borrar. En el árbol está modificado y sin commitear |
| `prediccion/replay/pinned/geo_assign.py` | copia fijada de `geo_assign.py` (idéntica a la viva al 2026-11-27) | `decidir con el usuario` | — | F1.5 | ver P9 |
| `prediccion/replay/pinned/path_reference.py` | copia fijada de `path_reference.py` con `snapshot_ts`, `ts_offset_s`, `eta0_s` | `decidir con el usuario` | — | F1.5 | ver P9 |
| `prediccion/tests/test_geo_assign.py` | 24 tests de las primitivas de asignación | `red/python` | **partir**: los de primitivas (compatibilidad, sentido por historial y geometría, máscaras) a `red`; los 4 de `geometry_for_trip` (pipeline `geo3`, usan `v2/day.py`) se quedan; el rechazo de un export con otros parámetros (usa `load_bundle`) va a `red` | F1.5 | usa `ShapeIndex` para armar los casos |
| `prediccion/tests/test_shapes_io.py` | 6 tests del loader de vigencias del map | `red/python` | mover tal cual | F1.5 | todos prueban las funciones del map |
| `prediccion/tests/test_stops_feature.py` | 11 tests de paradas por tramo y export | `red/paquete` | mover | F1.5, F1.6 | depende de `path_eta`, `path_onnx` y `path_reference` |
| `prediccion/tests/test_export_reshape.py` | 3 tests del `--reshape` | `red/paquete` | mover | F1.6, F1.8 | |
| `prediccion/tests/test_path_export.py` | 21 tests de ONNX vs PyTorch y de `predict_from_raw` | `red/paquete` | reescribir con un modelo y datos sintéticos | F1.6 | hoy usa `data/ml/export/path_v2b_s0` y `data/ml/v2b/eval` (no existen en `bondi`; el test se saltea si faltan) |
| `prediccion/tests/test_path_eta.py` | 14 tests del modelo y de la pérdida | `red/paquete` | **partir**: los del modelo y tramos a `red`; los de `pinball` y `band_*` se quedan | F1.6 | |
| `prediccion/replay/` (16 archivos, salvo `pinned/`) | replay | `no portar` | — | F1.5 | importa `pinned/`; cuando P9 se resuelva, importa `red` |
| `prediccion/inference/{__init__,predictor,fleet_cache,shape_loader}.py`, `prediccion/api/` (3), `prediccion/serve.py` (8 archivos) | servidor del A3 | `no portar` | — | — | A3, no es producción |
| `grabador_cuandosubo/identity.py` | loader mínimo del map (copia) | `no portar` | — | F1.2 | el grabador (NUC) lee el espejo del map: al borrarlo, repuntar `config.py` |

### 2.1 Grafo de dependencias de lo que se muda

Notación: `A -> B (nombres)` = `A` importa esos nombres de `B`. "Usa el entrenamiento" = también lo importan módulos que se quedan; esos pasan a importar `red`, no a tener copia.

```
prediccion/v2/geo_assign.py                      [red/python]
  -> numpy
  exporta: constantes (TOL_M, MARGIN_M, HISTORY_WINDOW_S, MIN_NEAR_PINGS, MIN_FORWARD_FRAC, MIN_NET_FORWARD_M,
           STEP_MOVING_M, STEP_JUMP_M, HEADING_TOL_DEG, STOP_MAX_PERP_M, STOP_FALLBACK_PERP_M, MIN_COMPAT_FRAC,
           DIRECTION_RULE, REASON_NO_DIRECTION, REASON_INCOHERENT), manifest_params, compat_limit, compat_masks,
           project_all, compatible_shapes, angle_diff_deg, shape_heading, direction_from_geometry,
           forward_fraction, direction_from_history
  usa el entrenamiento: v2/build.py, v2/day.py (compat_masks, MIN_COMPAT_FRAC, TOL_M, manifest_params),
           pipeline/projector.py (forward_fraction), scripts/run_v2c.py, replay/ (por la copia fijada)

prediccion/inference/path_reference.py           [red/python]
  -> numpy, onnxruntime (solo en run_network)
  -> prediccion.models.stops (stop_features_np)
  -> prediccion.v2.geo_assign as G (TOL_M, MIN_FORWARD_FRAC, STOP_MAX_PERP_M, STOP_FALLBACK_PERP_M,
        REASON_NO_DIRECTION, compatible_shapes, direction_from_geometry, direction_from_history,
        forward_fraction, manifest_params)
  funciones: load_bundle, Shape, Bundle, encode_time, state_vector, build_segments, run_network,
        eta_on_shape(s), forward_fraction, user_shapes, snap_to_route, last_bus, predict_from_raw
  sin dependencia del entrenamiento ni del A3 (ya no importa ShapeIndex ni nada de pipeline/)
  usa el entrenamiento: replay (copia fijada), scripts/gen_path_parity_fixture.py, ~15 scripts de
        data/ml/replay y experiments/

prediccion/models/stops.py                       [red/python]
  -> numpy
  -> prediccion.pipeline.projector (ShapeIndex)          solo en project_stops   [P1]
  -> prediccion.v2.shapes (DEFAULT_LINE_SHAPES_DIR)      solo en load_shape_stops [pasa a argumento]
  usa el entrenamiento: models/path_eta.py, train_path.py, v2/stop_targets.py, scripts/run_stop_targets.py

prediccion/models/path_eta.py (definición)       [red/paquete]
  -> numpy, torch
  -> prediccion.models.a3_eta (CityGridEncoder, TimeEncoder)                        [A3]
  -> prediccion.v2.traffic.feature (N_NORM, N_POOLED, SPEED_NORM_MPS, TRAFFIC_DIM,
        TrafficTable, last_complete_window)                                          [experimento de tránsito]
  -> (diferidos) models.geo (ShapeGeo), models.stops (STOP_NEXT_CAP_M), v2.shapes (DEFAULT_LINE_SHAPES_DIR),
        v2.traffic.grid (cell_index, grid_from_encoder), pyarrow (solo en el código de entrenamiento)
  usa el entrenamiento: train_path.py, eval.py, scripts/run_traffic.py, v2/traffic/feature.py (importa
        build_shape_table y load_shape_points: dependencia circular, diferida), data/ml/*/build_and_eval.py

prediccion/models/a3_eta.py (TimeEncoder, CityGridEncoder)   [red/paquete]
  -> torch, math. Sin otros imports de prediccion.
  Las otras tres clases (TrajectoryEncoder, FleetEncoder, A3ETAModel) son del A3 y se quedan.
  v2/traffic/grid.py importa `a3_eta` (diferido).

prediccion/models/geo.py (ShapeGeo)              [red/paquete]
  -> numpy
  -> prediccion.v2.shapes (DEFAULT_LINE_SHAPES_DIR), solo en ShapeGeoStore (se queda)
  usa el entrenamiento: models/path_eta.py (diferido), models/eta_dataset.py (A3)

prediccion/inference/path_onnx.py                [red/paquete]
  -> torch
  -> prediccion.models.path_eta (SEG_BASE_M, PathETAModel, build_path_segments, stop_features)
  -> prediccion.models.stops (STOP_NEXT_CAP_M)
  funciones: input_names, PathETAOnnx, segment_inputs_from_rows, export_onnx, run_onnx
  solo lo usan el export y los tests

prediccion/scripts/export_path_onnx.py           [red/paquete]
  -> numpy; diferidos: torch, onnxruntime
  -> models.path_eta (STOP_KEY_SPAN, PathETAModel, build_stop_key, load_shape_points, shape_cell_midpoints,
        MAX_SEG, SEG_BASE_M, STOPPED_MPS)
  -> models.stops (load_shape_stops, STOP_DECIMALS, STOP_NEXT_CAP_M, project_stops)
  -> models.geo (ShapeGeo)
  -> inference.path_onnx (OUTPUT_NAMES, export_onnx, input_names, run_onnx, segment_inputs_from_rows)
  -> v2.geo_assign (manifest_params)
  -> v2.shapes (DEFAULT_LINE_SHAPES_DIR)                       [pasa a argumento]
  indirecto: pipeline.projector.ShapeIndex (por project_stops)  [P1]

prediccion/scripts/gen_path_parity_fixture.py    [red/paquete]
  -> inference.path_reference (load_bundle, predict_from_raw, snap_to_route)
  -> v2.geo_assign as G (TOL_M, angle_diff_deg, compatible_shapes, direction_from_geometry, shape_heading)
  sin dependencia del entrenamiento

prediccion/pipeline/shapes_io.py (parte del map) [red/python]
  -> json, pathlib. Sin otros imports de prediccion.
  usa el entrenamiento: v2/build.py, v2/day.py, v2/select_lines.py, v2/compare_old.py, v2/compare_segmenters.py,
        v2/validate_segmenter_v2.py, v2/diag/d3_extract_hist.py, replay/run.py, scripts/diag_trip_id.py,
        ~8 experimentos

prediccion/v2/rows.py (solo encode_time_np)      [red/python]
  -> numpy, math. El resto del archivo importa pipeline.features y v2.pairs y se queda.

prediccion/label_map/*.py                        [decidir, P6]
  -> stdlib. Rutas fijas: Z:\grabaciones, ../proyectoconsola, experiments/
```

**Dependencias de producción hacia el A3 o código viejo (marcadas):**
1. `models/path_eta.py` -> `models/a3_eta.py` (`CityGridEncoder`, `TimeEncoder`): código del A3.
2. `models/path_eta.py` -> `v2/traffic/feature.py` y `v2/traffic/grid.py`: experimento de tránsito (§11.1 de ARQUITECTURA), no usado por el modelo en producción pero obligatorio para importar el módulo.
3. `models/stops.py` y `export_path_onnx.py` -> `pipeline/projector.py` (`ShapeIndex`): módulo del pipeline de entrenamiento, que a su vez importa `geo_assign.forward_fraction` (ciclo `red` <-> investigación si no se resuelve P1).
4. Cuatro módulos con la ruta fija `../proyectoconsola/data/line_shapes` (`v2/shapes.py`, `models/stops.py`, `models/geo.py`, `models/path_eta.py`) y el default de `export_path_onnx.py`.
5. `replay/pinned/` y `data/ml/` (export vigente, checkpoint) como insumos de los tests y del export.
6. `inference/path_reference.py`: **sin** dependencias viejas (ya no importa `ShapeIndex`; el docstring que dice "no importa nada del entrenamiento" es verdad salvo `stop_features_np` y `geo_assign`).

### 2.2 Riesgos de la mudanza de reglas (F1.5)

- **R1. `path_eta.py` no se puede mover limpio**: mezcla la definición del modelo con el entrenamiento, y su definición importa `a3_eta` y `v2/traffic/feature.py`. Opciones (P5): llevar `TimeEncoder`, `CityGridEncoder` y las 6 constantes de tránsito a `red/paquete` tal cual; o quitar el tránsito de la clase (rompe la carga de checkpoints `traffic_feature`, que son experimentales). Hasta decidir no se puede cerrar F1.6.
- **R2. El export necesita `ShapeIndex`** (por `project_stops`), que vive en `pipeline/projector.py`. Si se copia a `red`, hay dos `ShapeIndex` (uno con `scipy` y `project_many`); si `red` lo exporta y el pipeline lo importa de `red`, el entrenamiento depende de `red` también para proyectar. Mismo riesgo para `ShapeGeo`.
- **R3. Rutas fijas a `proyectoconsola`** (ver arriba). En la ventana de transición la fuente sigue en `proyectoconsola`; después, `red/datos`. Si `red` las lee por defecto de un lado, el entrenamiento (que las usa en `v2/shapes.py`) y el export pueden leer fuentes distintas: el error de la 42.
- **R4. La referencia viva y la copia fijada del replay ya divergen.** `replay/pinned/path_reference.py` agrega `snapshot_ts`, `ts_offset_s` y `eta0_s` (18 líneas de diferencia); `geo_assign` fijado es idéntico al vivo. El JS (`core.js`) tiene `snapshotTs`, `tsOffsetS` y `holidays` (feriado = domingo); la referencia viva no tiene ni feriados ni offset, así que **el fixture de paridad hoy no cubre `CABA_TS_OFFSET_S`, `snapshotTs` ni feriados** (el `dow` de feriado se prueba aparte en `feriados.test.js`). `red/python` debe adoptar el superset (con defaults idénticos) y el fixture debe cubrirlo.
- **R5. La prueba de F1.5 no ejercita lo que se muda** mientras el replay use `pinned/`: el replay no importa `inference/path_reference.py` ni `v2/geo_assign.py`. La equivalencia hay que medirla (a) del pipeline `v2` (`geo_assign`, `shapes_io`, `encode_time_np`) sobre un día fijo y (b) del replay con `pinned/` reemplazado por `red` (P9). Si no, el "mismos resultados" no dice nada sobre `path_reference`.
- **R6. Los tests de la referencia dependen de datos que `bondi` no tiene** (`data/ml/export/path_v2b_s0`, `data/ml/v2b/eval`, torch). `red/paquete` necesita un modelo sintético mínimo para que la CI pruebe export y referencia sin los 17 MB del export ni el dataset.
- **R7. El espejo `LABEL_LINE_MAP.json`** lo leen el grabador de la NUC (`grabador_cuandosubo/config.py`, con `LABEL_LINE_MAP` por entorno) y unas 17 referencias (`DEFAULT_LABEL_MAP`, `build_dataset.py`, etc.). Borrarlo en F1.2 sin repuntar rompe la grabación (insumo de todo).
- **R8. Árbol sin commitear en `prediccion colectivos`**: `ARQUITECTURA.md`, `CLAUDE.md`, `LABEL_LINE_MAP.json`, `prediccion/replay/core.py`, `prediccion/replay/run.py` modificados; `prediccion/replay/prior_ramal.py` y `prediccion/tests/test_prior_ramal.py` sin versionar (la versión commiteada de `replay/core.py` no importa `prior_ramal`, la del árbol sí); `data/ml/export/path_v4_l1_s1_shapes20261126/` sin versionar. `replay/core.py` y `replay/run.py` no están en la lista de la ventana pero son los que se tocan en F1.5 (P9): conviene commitear o descartar antes de empezar.
- **R9. `gen_path_parity_fixture.py` genera con `predict_from_raw`, que asigna el coche.** En la arquitectura nueva el teléfono recibe el `recorrido`: el fixture tiene que partir de `candidatos` (shape, `p`, sentido, `d_m`) y verificar ajuste al recorrido y ETA por candidato. Es un cambio de forma, no solo de ubicación.
- **R10. Contrato 2.3 vs. ADR 0006.** `INFERENCIA_PATH.md` §4 define la asignación del cliente; al mudarlo hay que separar el contrato del modelo (entradas del ONNX, `manifest`) del contrato de recorrido (`docs/contratos/recorrido.md`).

---

## 3. `flota-historial` (60 archivos versionados; sin `node_modules`; corre en VMagente)

Va a `services/cache` (F2.1) salvo lo marcado. `src/` es el caché; lo que cambia es el origen de los mapas (paquete activo, no el clon del watcher), la salida (`paquete`, `recorrido`) y que no hay CuandoSubo.

| Archivo | Qué es | Destino | Cómo | Tarea | Notas |
|---|---|---|---|---|---|
| `src/fase.js` | planificador de fase: ventana de 5 s alineada con la publicación de CABA | `services/cache` | mover tal cual | F2.1 | sin reloj ni red; tests en `tests/fase.test.js` |
| `src/anillo.js` | historial de 20 min por coche, sin repetir `ts` | `services/cache` | mover tal cual | F2.1 | el comentario menciona `csDestino`/`csRamal` |
| `src/servicio.js` | escritor: consulta, lote, anillo, persistencia (`estado.json.gz`), vigilancia, respuestas; `crearDescargaCaba` | `services/cache` | portar: agregar `paquete`, `recorrido` por coche, versión activa, espera al servicio de identificación de recorrido | F2.1, F1.4 | quitar `csDestino`, `csRamal` de la lista de campos |
| `src/servidor.js` | `/v1/linea/<N>.json`, `/v1/flota.json`, `/v1/health` | `services/cache` | portar | F2.1 | CORS fijo a `consola-transporte.vercel.app`: pasa al dominio de F2.8 (producto y laboratorio) |
| `src/vehiculos.js` | normalización, línea por sufijo, `csDestino`/`csRamal`, resolutor de coche | `services/cache` | **partir**: `normalizarEntidad`, `maxTs`, `esLineaAmba`, `fechaBA` al caché; `indiceSufijos` y `crearResolutor` a `packages/identificacion`; `lineOfShortName`, `routeFor`, `csDestinoOf`, `csRamalOf` no | F2.1 | copia de `proyectoconsola/lib/vehicles.js`: se unifica |
| `src/mapas.js` | lee `LABEL_LINE_MAP.json` y `ROUTE_AGENCY_MAP.json` una vez por día del clon del watcher o por HTTPS, con copia de respaldo | `services/cache` | reescribir: el map viene del paquete activo; sin `ROUTE_AGENCY_MAP` | F2.1 | |
| `src/protobuf.js` | decodifica GTFS-RT (copia de `proyectoconsola/lib/protobuf.js`) | `services/cache` | mover tal cual | F2.1 | una sola copia (la otra se descarta) |
| `src/config.js` | configuración por variables de entorno | `services/cache` | portar | F2.1 | `MAPAS_DIR`/`MAPAS_BASE_URL` y CORS cambian |
| `src/cli.js` | `daemon`, `status`, `health` | `services/cache` | mover tal cual | F2.1 | |
| `src/avisos.js` | webhook de Home Assistant y ping a healthchecks.io | `services/cache` | mover tal cual | F2.4 | |
| `src/log.js` | log JSON por línea | `services/cache` | mover tal cual | F2.1 | |
| `tests/fase.test.js`, `tests/servicio.test.js`, `tests/descarga.test.js`, `tests/vehiculos.test.js` (4) | 47 tests de comportamiento, sin red real | `services/cache` | mover; adaptar a `recorrido`/`paquete` y sin `cs*` | F2.1 | el de `vehiculos` parte como `vehiculos.js` |
| `tests/support/fakes.js` | reloj falso, API CABA falsa (protobuf real), mapas de fixture | `services/cache` | mover | F2.1 | se unifica con `test/support/fake_ba_api.js` de `proyectoconsola` |
| `Dockerfile` | imagen del caché | `services/cache` | portar al monorepo | F2.2 | |
| `docker-compose.yml` | caché y túnel (perfil `tunnel`), red `flota_net`, DNS Pi-hole/router, `extra_hosts`, monta el clon del watcher | `services/cache` | reescribir como el Compose de F2.2 (caché, servicio de identificación de recorrido, API del laboratorio) | F2.2 | los DNS de la casa y el montaje de `route-map-watcher` son de VMagente: no aplican al servidor pago |
| `package.json`, `package-lock.json` (2) | `gtfs-realtime-bindings` 2.2.0, Node >= 22 | `services/cache` | mover | F2.1 | |
| `.gitattributes`, `.gitignore` (2) | atributos e ignorados de git | `services/cache` | mover | F2.1 | |
| `.env.example` | variables del caché | `services/cache` | reescribir | F2.1 | |
| `README.md` | estructura, API, planificador, persistencia, avisos | `services/cache` | mover y actualizar al contrato del lote | F2.1 | la spec de fase y descarga con respaldo se conserva |
| `tunnel.env.example` | token del túnel de Cloudflare | `decidir con el usuario` | — | F2.2 | ver P10 |
| `CLOUDFLARE_PASOS.md` | pasos manuales del túnel, caché y límites en el dashboard de Cloudflare (`bondi.lbasesoria.com`) | `decidir con el usuario` | — | F2.2, F2.8 | ver P10 |
| `deploy/flota-tunnel-update.service`, `deploy/flota-tunnel-update.timer` (2) | timer semanal de systemd que actualiza `cloudflared` | `decidir con el usuario` | — | F2.2 | ver P10 |
| `scripts/actualizar-tunnel.sh`, `scripts/firewall.sh` (2) | actualización del túnel; aislamiento de `flota_net` respecto de la LAN (DOCKER-USER) | `decidir con el usuario` | — | F2.2 | ver P10 |
| `SIMULACION.md` | simulación del servicio contra la app (elección de parámetros del planificador) | `decidir con el usuario` | — | F2.1 | ver P11 |
| `VERIF_FRESCURA.md` | medición de frescura servicio vs directa | `decidir con el usuario` | — | F2.1 | ver P11 |
| `sim/` (24 archivos: 7 de código, 17 de datos y resultados) | simulador y barridos del planificador | `decidir con el usuario` | — | F2.1 | ver P11 (34 MB) |
| `verif/` (4 archivos) | mediciones de frescura | `decidir con el usuario` | — | F2.1 | ver P11 |

---

## 4. Para decidir con el usuario

Cada pregunta trae una recomendación. **El usuario contestó las 11 el 2026-12-12** (respuesta debajo de cada una).

**P1. `ShapeIndex` (`prediccion/pipeline/projector.py`) y `ShapeGeo` (`prediccion/models/geo.py`): ¿viven en `red` y el entrenamiento los importa de ahí?** El export necesita proyectar paradas sobre el recorrido (`project_stops`). Si se copian, hay dos implementaciones de una proyección que debe dar los mismos metros que usó el entrenamiento. Recomendación: mover solo la clase `ShapeIndex` (y `haversine_m`, `polyline_length_m`) a `red/python`, y que `projector.py` la importe de `red`. Costo: el entrenamiento depende de `red` también para proyectar.

> **Respuesta (2026-12-12): sí, como propone. Ya hecho en F1.5: `ShapeIndex`, `ShapeGeo`, `haversine_m` y `polyline_length_m` viven en `red.geometria`.**

**P2. ¿La normalización de entidades CABA y la decodificación protobuf se comparten entre `services/cache` y `services/lab-api`?** Hoy están en `lib/vehicles.js` y `lib/protobuf.js` (y copiadas en `flota-historial`). Los dos servicios necesitan lo mismo y no deben importarse entre sí. Recomendación: ponerlas en `packages/identificacion` (o un paquete hermano `packages/caba`) que ambos importan; si no, se duplican con un test de equivalencia (como `fleet_global.test.js`).

> **Respuesta (2026-12-12): sí, como propone: un paquete compartido en `packages/` que importan `services/cache` y `services/lab-api`.**

**P3. ¿Dónde vive la fuente de `enabledLines` y la calidad por línea (`quality`, `qualityNote`)?** Hoy en `public/config/prediccion.json`; el contrato 1 dice que la calidad viaja en el paquete, pero no dice de dónde sale. Recomendación: `red/datos/calidad_por_linea.json` (fuente editable, versionada, que el armado copia al paquete), con las 22 líneas de calidad baja y las líneas habilitadas; `activeModel` desaparece (lo reemplaza la versión activa del servidor).

> **Respuesta (2026-12-12): sí, como propone: `red/datos/calidad_por_linea.json`; `activeModel` desaparece.**

**P4. `public/icon.svg` y el nombre del manifest.** El ícono y el nombre definitivos son F2.8 (decisión del usuario). ¿Se reusa `icon.svg` como provisorio en `apps/web` o se empieza sin ícono?

> **Respuesta (2026-12-12): reusar `icon.svg` como provisorio hasta F2.8.**

**P5. Dependencias de `path_eta.py` hacia el A3 y el tránsito.** Para que el export corra hay que llevar a `red/paquete` `TimeEncoder` y `CityGridEncoder` (de `a3_eta.py`) y las constantes y `TrafficTable` de `v2/traffic/feature.py`, o quitar el tránsito de `PathETAModel`. Opciones: (a) llevarlos tal cual (cero riesgo de comportamiento, `red` queda con código del experimento de tránsito); (b) quitar `traffic_feature` de la clase en `red` y que el experimento de tránsito use una subclase en `prediccion colectivos` (limpio, pero hay que tocar el entrenamiento y los checkpoints de tránsito dejan de cargar en `red`). Recomendación: (b) si los checkpoints de tránsito son solo experimentales; (a) si se piensa retomar tránsito en producción.

> **Respuesta (2026-12-12): (a) llevar todo tal cual (`TimeEncoder`, `CityGridEncoder`, constantes y `TrafficTable`).**

**P6. `prediccion/label_map/` (scan de sufijos y aplicación del resultado).** El roadmap lo manda a `red/datos`, pero `scan_suffix_changes.py` lee las grabaciones de la NUC (`Z:\grabaciones`, fechas fijas de julio 2026) y `apply_scan_results.py` escribe en `../proyectoconsola`, usa `ROUTE_AGENCY_MAP` (CuandoSubo) y `experiments/`. ¿Se mudan a `red/datos` reescritos (leyendo del grabador por parámetro, sin CuandoSubo) o se quedan en `prediccion colectivos` y escriben en `red/datos` por ruta?

> **Respuesta (2026-12-12): quedan en `prediccion colectivos` y escriben en `red/datos` por ruta.**

**P7. Herramientas del ciclo de pendientes que no están en la lista del roadmap:** `scripts/prune_candidates.js` (poda las candidatas por eliminación; idempotente) y `scripts/build_new_agencies_ref.js` + `NEW_AGENCIES_REFERENCE.md` (vista de pendientes post-reorg 2026-06, usa `ROUTE_AGENCY_MAP`). ¿Son parte del ciclo vigente (`red/datos` junto a `resolve_pending`/`promote_pending`) o son de la reorganización de junio y se descartan? `build_new_agencies_ref` sin CuandoSubo pierde las pistas.

> **Respuesta (2026-12-12): descartar las dos (`prune_candidates.js` y `build_new_agencies_ref.js` + `NEW_AGENCIES_REFERENCE.md`).**

**P8. `test/fixtures/vp_live_2026-07-15.json` (14 MB).** Es el fixture de la API falsa de los tests del caché y de la identificación. ¿Se versiona entero en `services/cache` (peso en el repo), se recorta a las líneas que prueban los tests (p. ej. 15 líneas) o se genera sintético?

> **Respuesta (2026-12-12): recortar el fixture a las líneas que prueban los tests.**

**P9. `prediccion/replay/pinned/` (copias fijadas de `geo_assign.py` y `path_reference.py`) y los cambios sin commitear de `replay/core.py` y `replay/run.py`.** La "vara de producto" usa copias fijadas para no depender de cambios posteriores. Si el replay pasa a importar `red` por versión (tag), el pin es el tag y las copias se borran; si no, quedan dos copias de la regla. ¿El replay importa `red@tag` y `pinned/` se borra? ¿Se commitean o descartan antes los cambios del árbol?

> **Respuesta (2026-12-12): el replay importa `red@tag` y `pinned/` se borra. Ya hecho en F1.5.**

**P10. Despliegue de `flota-historial` en la casa:** `tunnel.env.example`, `CLOUDFLARE_PASOS.md`, `deploy/` (timer de `cloudflared`), `scripts/actualizar-tunnel.sh`, `scripts/firewall.sh`. Son de VMagente (túnel de Cloudflare, aislamiento de la LAN). F2.2 pasa a un servidor pago con Compose, Cloudflare delante y despliegue desde la CI. ¿Se descartan los cinco archivos (el servidor pago no necesita túnel ni firewall de LAN) o se conserva alguno? `CLOUDFLARE_PASOS.md` son pasos manuales, que contradicen la regla de no dejar nada a mano: si F2.2 usa Cloudflare, ¿se lo reescribe como configuración automatizada?

> **Respuesta (2026-12-12): descartar los cinco archivos.**

**P11. Evidencia de diseño del planificador de fase:** `SIMULACION.md`, `VERIF_FRESCURA.md`, `sim/` (24 archivos, 34 MB) y `verif/` (4 archivos, 2,7 MB). Respaldan los parámetros de `src/fase.js` (ventana de 5 s, tope de 48 consultas, etc.). Regla del roadmap: los análisis van a `prediccion colectivos/experiments/`. ¿Se mudan allá, se conservan solo los dos MD en `bondi/docs/`, o se archivan con el repo viejo?

> **Respuesta (2026-12-12): todo a `prediccion colectivos/experiments/` (los dos MD, `sim/` y `verif/`).**

---

## 5. Conteo

Archivos por categoría y por repo de origen. Un archivo partido cuenta una vez, en su destino principal; las filas de directorio cuentan sus archivos. En `prediccion colectivos` solo se cuentan los archivos listados (los 1.982 versionados no listados se quedan).

| Categoría | proyectoconsola | prediccion colectivos | flota-historial | Total |
|---|---:|---:|---:|---:|
| `packages/core` | 15 | 0 | 0 | 15 |
| `packages/identificacion` | 4 | 0 | 0 | 4 |
| `packages/contratos` | 0 | 0 | 0 | 0 |
| `apps/web` | 13 | 0 | 0 | 13 |
| `apps/web/lab` | 5 | 0 | 0 | 5 |
| `services/cache` | 6 | 0 | 24 | 30 |
| `services/lab-api` | 8 | 0 | 0 | 8 |
| `red/datos` | 144 | 0 | 0 | 144 |
| `red/python` | 0 | 7 | 0 | 7 |
| `red/recorrido` | 0 | 0 | 0 | 0 |
| `red/paquete` | 3 | 10 | 0 | 13 |
| `docs/contratos` | 0 | 1 | 0 | 1 |
| `no portar` | 524 | 27 | 0 | 551 |
| `decidir con el usuario` | 5 | 6 | 36 | 47 |
| **Total listado** | **727** | **51** | **60** | **838** |

Control: `proyectoconsola` 727 de 727 versionados; `flota-historial` 60 de 60 versionados; `prediccion colectivos` 51 listados de 1.982 versionados (1931 sin fila: se quedan).

`packages/contratos` y `red/recorrido` no tienen archivos de origen: son código nuevo (los validadores salen de `checkContract` y `servicio.js`/`core.js` ya contados en `packages/core`; el servicio de identificación de recorrido se escribe sobre `red/python`). Los destinos `decidir con el usuario` son 47 archivos en 11 preguntas.

