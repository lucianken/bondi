# Lo que NO se porta

Lista de lo que la app actual (`proyectoconsola`) hace o tiene y que `bondi` no hereda, con el motivo y la decisión del `ROADMAP.md` que lo respalda. Si el roadmap y el `CLAUDE.md` viejo se contradicen, manda el roadmap.

## CuandoSubo

| Ítem | Motivo | Decisión |
|---|---|---|
| Parche de ramal: `ramal_cuandosubo.json`, `csRamal`, `ramalCsShapes`, `opts.onlyShapes`, `sense = 'cuandosubo'`, `csRamalOf`, `build_ramal_cuandosubo.js`, `TABLA_MAPEO.csv`, `ramalMap`, `Prediccion.ramalCsNow()`, `route_id_informativo`, `fecha_route_id` | CuandoSubo no es entrada de nada de producción. Efecto medido de no tenerlo: MAE del próximo coche en la banda 3–7 min 107 s contra 94 s, en las 12 líneas que cubría (6 días; ARQUITECTURA §5). El usuario aceptó lanzar sin el parche. | "Qué vive dónde"; F1.4; Riesgos ("Lanzar sin parche de ramal"). |
| `csDestino`, `csDestinoTexto`, `SHORTNAME_DISPLAY`, `SHORTNAME_LINE`, "CS Destino: …" del popup, `cs_destino` del registro de "Pasó" | Idem. El destino de la fila sale solo del nombre del recorrido (regla OSM, ver `prediccion.md`). | "Qué vive dónde"; F0.3; F3.2. |
| Chip por `shortName` de CuandoSubo (`^\d{1,3}[A-Z]$`, longName `JCCABA…`/`JNAMBA…`, guarda "99A" en la 106) | El chip sale solo de `officialRef` o del número de línea. | F0.3. |
| `ROUTE_AGENCY_MAP.json`, `ROUTE_AGENCY_MAP.YYYY-MM-DD.json`, `build_route_map.js`, servicio `route-map-watcher` | Fuera de producción: rotación de `route_id` solo servía al parche de ramal y a `csDestino`. | F0.4 ("no portar"); "Fuera de los dos". |

## Vercel y la API CABA directa

| Ítem | Motivo | Decisión |
|---|---|---|
| `/api/lines`, `/api/vehicles`, `/api/agencies`, `/api/fleet`, `/api/fleet?all=1`, `/api/line-shapes`, `/api/feriados`, `api/`, `vercel.json`, `includeFiles`, `outputDirectory`, `maxDuration`, región `gru1`, `lib/api.js`, `lib/app.js`, `lib/vehicles.js`, `lib/lines.js`, `lib/line_shapes.js`, `lib/protobuf.js`, `lib/feriados.js`, `server.js`, `@vercel/nft`, `vercel_bundle.test.js` | El producto es estático (ADR 0002) y nunca llama a la API CABA ni a funciones propias; el dato en vivo viene solo del caché. La normalización (`normalizeRaw`, protobuf) pasa a `services/`; los feriados, al caché (F2.5); la vuelta directa, a `services/lab-api` (laboratorio, F2.3); lo estático va en el paquete. | "El producto nunca llama a la API CABA"; F0.3; F2.2; F2.3; F2.5. |
| Parámetros de entorno `VEHICLES_TTL_MS`, `VEHICLES_TIMEOUT_MS`, `GLOBAL_TIMEOUT_MS`, `BA_API_CLIENT_ID`, `BA_API_CLIENT_SECRET`, `BA_API_BASE_URL`, `PORT`, `FERIADOS_API_BASE_URL`, `POSITIONS_CACHE_CONTROL`, header `Server-Timing` | Pertenecen a las funciones de Vercel. Las credenciales de CABA viven solo en el caché y en la API del laboratorio. | "Qué vive dónde". |
| Códigos de respuesta y contrato de `/api/*` (200 con `vehicles: []`, 404 para línea no 1–199, 400, 502 con `fallback: "per-agency"`, `failedAgencies`, `stale`, `stale-while-revalidate`, `s-maxage`) | Contrato de las funciones. El contrato nuevo es el del lote del caché. | Contratos, punto 2. |
| Historial de caché en el servidor de Vercel (sin caché, `no-store`, requests simultáneos comparten una descarga en vuelo) | El caché de flota es el único consumidor de CABA. | F2.1. |
| `fetchedAt`, `unresolvedTotal`, `agencies`, `failedAgencies` en la respuesta de línea | Forma de la respuesta de `/api/vehicles`; el lote del caché tiene la suya. `unresolvedTotal` queda como diagnóstico de la identificación (caché). | Contratos, punto 2. |

## Gate viejo de arribos

`GET /api/stops/:stopId/arrivals?line=N` (que no existe), la meta `bondi-predictions`, `stop-panel`, la sección "Próximos" (hasta 8, `Llega` si ETA < 30 s, `N'`, "poco confiable"), "Recorridos que pasan" con botón ×. Motivo: es un diseño anterior a la predicción en el teléfono; la predicción vive en la lista. Decisión: F0.3 ("gate viejo de arribos").

## Asignación en el cliente

La asignación del coche (compatibilidad con recorridos, sentido por geometría y por historial, regla `trailing_run`, provisionales, `compatibleShapes`, `directionFromGeometry`, `directionFromHistory`, `forwardFraction`, `coche_fuera_del_recorrido`, la traducción 1:1 de `geo_assign.py` en `core.js`) ya no corre en el teléfono: sale del `recorrido` del coche. La regla vigente queda documentada en `prediccion.md` ("Reglas que hoy aplica la app y pasan al servicio de identificación de recorrido"). Decisión: contrato "Recorrido del coche"; ADR 0006; F1.7.

## Historial de pings en la app

Historial en memoria por línea y coche (`Prediccion.record`, `s.trails`), caché local `bondi.hist.v1.<línea>` en `localStorage` (con `CACHE_TTL_S` de 15 min, `cacheSave` y el arranque de la línea desde esa caché), campo `pings` del lote, rumbo derivado en el cliente (`window.Rumbo.heading` sobre posiciones) y velocidad de la banda calculada entre los dos últimos pings proyectados. Motivo: ADR 0006, cambio al aprobar (2026-11-27): el historial no viaja a la app. El servidor lo procesa y entrega el `recorrido`, el rumbo y la velocidad observada ya calculados; el "primer minuto ciego" desaparece del lado de la app. Decisión: contrato "Lote del caché" (F2.1); F1.4.

## Mecanismos que cambian

| Ítem viejo | Mecanismo nuevo | Decisión |
|---|---|---|
| `public/config/prediccion.json`, `public/config/servicio.json`, `public/models/`, `scripts/instalar_modelo.js`, `activeModel` como carpeta, `ORT_SRI`/CDN de jsDelivr | Paquete versionado e inmutable con `manifest.json`; el servidor activa la versión y el lote dice `paquete`; el validador toma como base `instalar_modelo.js`; onnxruntime-web desde el dominio propio. | Contrato 1; F1.6; F4.3. |
| Interruptor `"base": null` del servicio (modo sin servicio) y "estrella y Favoritas solo con servicio activo" | En el producto el caché es la única fuente, siempre activa. | "El servidor da posiciones…". |
| Vuelta automática a `/api/vehicles` cuando el servicio falla | Solo laboratorio, detrás de una opción. En el producto: dato atenuado con su antigüedad y reintento con espera creciente. | F2.1; F3.2. |
| Meta `<meta name="bondi-avance">` | Config remota única `config/app.json` (F3.7). | F3.7. |
| Reglas de "no cambiar de rama", "no tocar" archivos de datos desde el producto | Reglas de operación del repo viejo; ver `CLAUDE.md` de `bondi`. | "Transición". |
| Espejo `../prediccion colectivos/LABEL_LINE_MAP.json` | Se borra; `prediccion colectivos` lee el map de `bondi` por versión. | F0.4; F1.2. |
| `ROUTE_AGENCY_MAP.json` en el bundle de `vehicles` y carga perezosa por handler | Sin funciones. | ADR 0002. |

## Código y datos muertos

| Ítem | Motivo | Decisión |
|---|---|---|
| `lib/eta_predict.js`, `models/eta_a3_final.onnx`, modelos de `public/models/` no activos, A3 | Modelo viejo, no usado ni expuesto. | F0.4 ("no portar"). |
| `scripts/analyze_ramales.js`, `vehicles_map.js`, `RAMAL_RESEARCH.md`, `RESEARCH.md`, `OBA_IDENTIFICACION.md`, RamalEngine, `FERIADOS_PROPUESTA.md`, `ejemplos/`, scripts de análisis, benchmarks, docs de investigación | Históricos. | F0.4. |
| `data/backup_line_shapes_2026-11-26/`, `build_label_line_map.legacy.js` | Respaldo y legacy: se borra lo viejo (queda en git). | Reglas anti-deuda. |
| `Prediccion protobuf por línea` (pendiente) | Era una optimización de la función de Vercel. | ADR 0002. |

## Pendientes del `CLAUDE.md` viejo que se resuelven de otra manera

- "Ubicación del usuario en la PWA: proponer la parada más cercana" (anotado 2026-11-16): sigue siendo una mejora pedida, no un comportamiento vigente; se decide en F3.5/F3.6.
- Nombre del producto e ícono: F2.8.
- Rate limit de la API CABA: monitoreo del caché (F2.4).

## Contrato de endpoints de Vercel: formas literales (no se portan)

Reemplazados por el lote del caché y los archivos del paquete (contratos 1 y 2).

- `GET /api/lines` → `{date, lines:[{line, color:"#rrggbb", agencies:[nombre], hasShapes}]}`, `s-maxage=3600` (el catálogo pasa al paquete).
- `GET /api/vehicles?line=N` → `{line, fetchedAt(ms), serverTime(ms), stale, unresolvedTotal, agencies:[agencyId], failedAgencies?, vehicles:[{id, interno, plate?, lat, lon, ts?(s), snapshotTs?(s), speedKmh?, agency, csDestino?, csRamal?}]}`; una llamada a la API CABA por agencia con `...&json=1&agency_id=X`; `agencies:[]` y `vehicles:[]` para línea sin agencia vigente; `stale:true` si falla una agencia; 502 `{error}` si fallan todas.
- `GET /api/agencies` → `{date, agencies:[{id, name, lines:[N]}]}`.
- `GET /api/fleet?agency_id=X` → `{agencyId, date, fetchedAt, serverTime, stale, cols, agencies:[nombre], rows:[[...]]}`.
- `GET /api/fleet?all=1` → mismo formato columnar más `all:true`, `source:"protobuf-global"` y `meta:{source, region(VERCEL_REGION), upstreamBytes, downloadMs, decodeMs, entities, cached}` (`cached` siempre false); decodificada con `gtfs-realtime-bindings`; header `Server-Timing: download;dur=..., decode;dur=...`; error → `{error, fallback:"per-agency", meta:{source, region, cached:false, downloadMs, error:{name, message, causeCode}}}`. Medir desde Vercel: `curl -s -D- https://consola-transporte.vercel.app/api/fleet?all=1 -o /dev/null` o `... | jq .meta`.
- `GET /api/line-shapes?line=N` → `{color, ramales:[{name, shortName, shapeId, points, stops}]}`; caché de CDN 1 día.
- `GET /api/feriados` → `Cache-Control: public, s-maxage=86400, stale-while-revalidate=604800`.
- `GET /api/stops/:id/arrivals?line=N` → `{arrivals:[{vehicleId, interno, etaS, confidence, generatedAt}]}` (no existía; gate viejo).
- `/api/stops/:id/arrivals`, `/api/vehicles?line=N` sin `?`: ver arriba. Meta `<meta name="bondi-predictions" content="on">` del gate viejo y `<meta name="bondi-avance" content="off">` (el segundo pasa a la config remota).
- Código de la API CABA (solo caché y API del laboratorio): `https://apitransporte.buenosaires.gob.ar`, `.../colectivos/vehiclePositions?client_id&client_secret&json=1`. Variables `.env.local`.
- Detalles de implementación de las funciones: handlers `(req, res)`, `__dirname`, `api/*.js`, `api/feriados.js`, `api/vehicles.js`, `createHandlers({routeMap})`, `outputDirectory: "public"`, `.vercelignore`, `cached`, `stale:true`, `s-maxage=3600`.
- Datos de CuandoSubo en el feed: `_trip._route_id` (JSON), `trip.routeId` (protobuf), `routes[route_id]`, `routes[route_id].description`, `shape_ids` de la entrada del parche, `config/ramal_cuandosubo.json`, `public/config/ramal_cuandosubo.json`, `node scripts/build_ramal_cuandosubo.js` (`--csv`, `--out`), `../mapping_cuandosubo_osm/TABLA_MAPEO.csv`, `estado_par = PAR`, `longName|shortName|description`, `flota-historial/src/vehiculos.js` (el mismo filtro por línea en el servicio de historial), `PrediccionCore.ramalCsShapes`, `PrediccionCore.rowLabel(v, r, línea, {officialRef, ramalMap})` (en la app nueva sin `ramalMap`), `scripts/build_route_map.js`, `../.claude/skills/route_map_watcher.md`.

## Operación del repo viejo y del modelo (no se portan como están)

- Cambio de modelo: `python -m prediccion.scripts.export_path_onnx ...`, `node scripts/instalar_modelo.js <versión> --activar` (`--origen`, `--destino`, `--config`), `data/ml/export/<versión>/`, `public/models/<versión>/`. Mecanismo nuevo: `red/paquete/` (F1.6, F1.8).
- Servicio de historial: `base: null`, `../SPEC_servicio_flota_historial.md`, `https://consola-transporte.vercel.app` (único origen permitido por CORS del servicio actual), `http://localhost:3000`, `lucianken/bondi`, `../bondi/`, `../bondi/docs/ROADMAP.md`, rama `main`. El caché de `bondi` pasa a `services/cache`.
- `prediccion colectivos/grabador_cuandosubo/grabador.py`: de donde sale el bbox del grabador de la consola (el bbox figura en `consola.md`).
- Comandos y opciones de test del repo viejo: `--test-skip-pattern="bundle de api"`.

## Archivos de la app actual y su destino (referencia; el inventario completo es F0.4, `docs/porte.md`)

| Archivo actual | Destino |
|---|---|
| `public/index.html`, `public/styles.css`, `public/icon.svg`, `public/manifest.webmanifest`, `public/vendor/leaflet/` | se reescriben en `apps/web` (Vite, React, Tailwind, shadcn; Leaflet por npm; PWA de F4). |
| `public/prediccion/core.js`, `public/prediccion/`, `public/prediccion/prediccion.js` | `packages/core` (punto del usuario, ETA, agrupado, textos); la asignación no se porta. |
| `public/servicio.js`, `public/pasos.js`, `public/avance.js`, `public/rumbo.js` | `packages/core`. |
| `public/ubicacion.js`, `public/consola.js`, `public/config/caba_limite.json` | laboratorio (`apps/web/lab/`). |
| `window.Prediccion`, `window.Servicio`, `window.Avance` y el `require` de Node | formato de módulo de la implementación vieja; en `bondi` son módulos TypeScript. |
| Nombres internos de `app.js`: `applyData`, `fetchLineData`, `initServicio`, `svc`, `scheduleNext`, `openLine`, `viewPoint`, `revealStop`, `renderPredList`, `updateTracks`, `tickAvance`, `fetchGlobal` (de `consola.js`) | no son requisitos; solo referencia. |
| `public/config/prediccion.json`, `data/line_shapes/index.json` | paquete (`manifest.json` y catálogo). |

## Detalles de implementación varios

- `<script>`: la carga de onnxruntime-web con una etiqueta `<script>` desde CDN con SRI no se porta (F4.3: servido desde el dominio propio y guardado en el service worker).
- `setInterval`: el refresco por `setInterval` del modo sin servicio no se porta; el producto usa solo la cadencia del lote (`servicio-historial.md`).
- `scripts/build_paradas_compartidas.js`: se mueve tal cual a `red/datos/` (F0.4); la regla está en `recorridos-paradas.md`.
- `☆/★`: la estrella de favorita (`inicio.md`) se escribe `☆` y `★`.
