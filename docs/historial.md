# Historial: cronologías y mediciones

Hechos fechados que explican el porqué de decisiones de comportamiento, agrupados por módulo. Las specs de `docs/specs/` citan este archivo y no lo repiten. Fuente: `CLAUDE.md` de `proyectoconsola` (producción congelada desde 2026-11-27) y el `ROADMAP.md`.

## Datos en vivo y caché (`servicio-historial.md`)

- **2026-11-14, latencia del dato.** Sin caché en el servidor (Vercel serverless no comparte memoria entre instancias y había ≤ 2 usuarios). Medido 10:04–10:07: 18 requests a `/api/fleet?agency_id=56` contra la API CABA directa, con `s-maxage=20, stale-while-revalidate=40` y caché en memoria de 25 s: recepción − `fetchedAt` p50 52 s / máx 93 s; la app iba p50 60 s y hasta 122 s detrás de la API CABA. La revalidación del CDN reiniciaba el reloj con el mismo dato. Desde entonces las posiciones van con `Cache-Control: no-store`.
- **2026-11-14, timeout por agencia.** La respuesta normal tarda ~0,5 s; medido sin caché, ~1 de cada 3 pedidos Vercel→CABA no respondía y esperaba 25 s antes de servir `stale`. Se acotó a 5 s por agencia (`VEHICLES_TIMEOUT_MS`), `maxDuration` 30, región `gru1`.
- **La flota total en JSON nunca se pide:** desde Vercel falló con 502 a los 12 s. Solo la global en protobuf (~600 KB).
- **2026-11-23, servicio de historial encendido** (`"base": "https://bondi.lbasesoria.com/v1/"`); la caché local de historial queda como respaldo hasta que lleve 2 semanas estable.
- **2026-10-15 → 2026-11-10, caída de la API CABA** (ver `bondiradar`): motivó el caché como único consumidor.

## Corrimiento del sello CABA (`prediccion.md`, `pasos.md`, `avance-rumbo.md`)

- **ts CABA.** Base de `CABA_TS_OFFSET_S`: `ts_CABA − ts_CuandoSubo` del mismo punto GPS, p50 28 s / p90 30 s (50.550 puntos del 2026-11-14, 04–09 h), llevado a 60 s por una observación en campo del 2026-11-14 10:56 (línea 39, interno 93, parada Plaza de los Colegiales; una sola muestra). Falta validar con más observaciones en parada (`analisis_latencia_fuentes/INFORME.md` de `prediccion colectivos`). El botón "Pasó" existe para eso.
- **`ts_age_s`.** Se mide contra `snapshotTs` (máximo `ts` de la misma descarga), como en entrenamiento (`frame_ts − ts_ping`); la hora actual suma publicación y cachés.

## Feriados y `dow` (`prediccion.md`)

- Medido: lunes feriado 12-oct-2026, MAE 58,5 s tratado como lunes y 43,6 s como domingo.
- **2026-11-23:** los puentes y no laborables turísticos cuentan como feriado (decisión del usuario); son los únicos tipos de ArgentinaDatos 2025–2027. Los regionales (10-nov CABA, 11-nov PBA 2026) no figuran en ninguna fuente.
- Propuesta y comparación de fuentes: `FERIADOS_PROPUESTA.md` de `proyectoconsola`.

## Modelo y habilitación (`prediccion.md`)

- Modelo vigente `path_v4_l1_s1` (contrato 2.3). Informe: `prediccion colectivos/data/ml/v4_sub/runs/INFORME.md`. El modelo anterior `path_v3_l1_s1` (48 líneas) quedó para volver atrás cambiando `activeModel` y `enabledLines`.
- **2026-11-15, líneas con calidad baja:** 180 y 197 (muchos coches anunciados no pasan), 188, 29 y 98 (suele llegar antes de lo anunciado), 28 (omite muchos coches), 7 (a veces anuncia coches que no vienen), 194 (suele llegar bastante después). Base: `prediccion colectivos/data/ml/replay/V3_PRODUCCION.md`.
- **2026-11-16, regla `trailing_run` (contrato 2.3).** Reemplazó la regla anterior de dirección por historial; un manifest 2.2 se rechaza (no hay compatibilidad con la regla anterior). Caso que la motivó, con el parche de ramal: interno 30 de la 39, ramal R1 a Barracas, que aparecía en "Sentido sin confirmar" a 150 m de la parada.
- **2026-11-25/27, recorridos de la 42 y Trambus.** Con los desvíos del Trambus, los recorridos de dibujo de la 42 se rehicieron y los del modelo de v4 siguieron siendo los viejos; la app dibujaba el recorrido correcto y decía que no venía ningún coche, porque los coches quedaban fuera del recorrido del modelo. Se arregló reexportando el modelo a mano. Origen del contrato "los recorridos del dibujo y del modelo son los mismos archivos del mismo paquete".
- Parche de ramal de CuandoSubo (2026-11-15): 34 filas PAR, 34 ternas, líneas 26, 39, 42, 50, 92, 106, 107, 108, 124, 132, 151, 168. Efecto medido de no tenerlo: MAE del próximo coche en la banda 3–7 min 107 s contra 94 s (6 días, ARQUITECTURA §5).
- **2026-11-23, filtro por línea de CuandoSubo.** CuandoSubo asignaba rutas de la 65 a coches de la 151; solo se usaba la ruta si la línea de su `shortName` era la del coche ("99A" → 106 por excepción). Salió con `csDestino`.

## Fila, chip, destino, textos (`prediccion.md`)

- **2026-11-24:** fila siempre en dos renglones, sin corchetes; regla de destino con prioridad de `csDestino` (salió después, ver `no-portado.md`) y destino del `name` OSM; chip por `officialRef`.
- **2026-11-24, "ahora".** Reemplazó a "llegando" y "llegando o recién pasó": una sola palabra para "está en tu parada, acaba de pasar o está por pasar".
- **2026-11-24, `officialRef`.** Primer volcado de Overpass: 1.881 relaciones, 211 con el tag. Al 2026-11-26: 184 de 646 ramales, todos los de las 27 líneas de CABA.

## Recorridos y paradas (`recorridos-paradas.md`)

- **2026-11-23, paradas compartidas.** Medido sobre las 129 líneas: 18.594 pares (línea, parada); 11.087 (60 %) comparten id con otra línea (4.603 ids compartidos); 1.813 tienen además otra parada de otra línea a ≤ 10 m con id distinto (3.204 pares; 660 de ellas solo por cercanía, sin id compartido); 11.747 quedan cubiertas por alguna de las dos reglas. El respaldo por 10 m fue decisión explícita del usuario.
- **2026-11-26, recorridos de CABA.** Las 27 líneas de CABA se rehicieron desde OSM (todos los recorridos con `official_ref`; los que no lo tienen se descartan). Respaldo previo: `data/backup_line_shapes_2026-11-26/`. Historial: `data/CHANGELOG_RECORRIDOS.md`.

## Pantalla de línea (`linea.md`)

- **2026-11-23, hoja sin conteo.** La cantidad dibujada queda como estado en `#sheet[data-count]`.
- **2026-11-23, encabezado.** Sin rótulo "PARADA"/"TU PUNTO" ni ícono encima del título; "Líneas en esta parada" con el índice de paradas compartidas; ya no hay panel aparte con "Recorridos que pasan" ni botón ×.
- **2026-11-23, vista al abrir.** Antes: `setView` inicial + `fitBounds` (y en mobile un `invalidateSize` diferido que volvía a mover), y con `?parada=` se encuadraba el recorrido entero y después se volaba a la parada. Ahora un solo `fitBounds`. Paradas sin nombre sobre el mapa.
- **2026-11-23, transición entre líneas.** Antes el mapa quedaba sin recorrido mientras llegaban las capas nuevas; ahora `.is-leaving`.

## Mapa (`mapa.md`)

- **2026-11-23, zoom.** Medido en un iPhone emulado (Chromium; sin WebKit en la PC), "Mi ubicación" de z12 a z16: el punto azul pasaba de 12 a 192 px, el elegido de 16 a 256, las paradas a 160 y el trazo del recorrido (4 px) a 64 px, y al terminar el redibujo los devolvía de golpe a su tamaño (el "refresh"). Con botones +/−, rueda y doble toque pasaba lo mismo ×2. Un vuelo de 4 niveles estiraba la tesela vieja hasta ×16 (la nueva tarda ~200 ms y el vuelo dura 0,6 s). Resultado: marcadores `divIcon`, compensación del grosor con `--vs`, `warmTiles` (máximo ×3, medido con servidor de teselas con 200 ms de demora y caché).
- **2026-11-23, parpadeo.** Antes: `clearLayers` y recrear el punto del dispositivo y el elegido en cada lectura; `s.tracks = new Map()` en cada refresco borraba y recreaba los chevrons (reiniciaba la animación); la lista y los chips se vaciaban. Correr el modelo, ONNX y la predicción junto a un vuelo congelaba los cuadros 190–250 ms y la animación se veía como salto. Antes de la espera, al abrir una línea desde el home se veía un instante la vista de la visita anterior y saltaba.
- **Secuencia de "Mi ubicación".** No `fitBounds` animado: en desktop la transición CSS del zoom se revertía al zoom anterior, también si el punto no quedaba sobre el recorrido.

## Consola (`consola.md`)

- **2026-11-27, medición.** Con la API real ("Todas"): 13.707 coches, 4.334 en CABA. Límite de CABA: relación OSM 1224652 bajada de Nominatim el 2026-11-27.
- La consola vieja pedía por agencia; la global (`/api/fleet?all=1`, protobuf) se agregó para evitar el 502 de la flota total en JSON.

## Avance y rumbo (`avance-rumbo.md`)

- **2026-11-27, el historial no viaja a la app** (decisión del usuario; ADR 0006, cambio al aprobar). El lote trae el último ping, el `estado`, el rumbo y la velocidad observada ya calculados en el servidor; la app no guarda historial en memoria ni en `localStorage`.
- 300–350 m por delante del último ping es lo que usa CuandoSubo como estimación; de ahí los topes de 150/350 m. Pendiente de calibrar contra el replay y los registros de "Pasó".
- Prueba en local: el servicio de historial solo permitía CORS desde el dominio de producción; en `localhost` la app caía a `/api/vehicles` (sin los 20 min de historial), así que al principio había menos coches con sentido conocido.

## Identificación (`identificacion.md`)

- Fixture 2026-07-15: 14.814 entidades, 13.685 válidas, 12.284 resueltos (12.426 era el conteo antes de validar y del bbox). 291 sufijos vigentes. 2026-11-10 de noche: ~9k coches (normal).
- Líneas 19, 133, 140 y 184 comparten `route_id`: de ahí la regla de solo sufijo.
- Fuente de la regla 1–199: `BabusNova/amba-gtfs/scripts/06_filter_amba.py` y `colectivos-label-line-map/PENDING_DISAMBIGUATION.md` ("Nacionales / CABA (líneas < 200)").
- 2026-11-14: ~1.900 sufijos pendientes + ~480 desconocidos sin resolver.

## Tests (`tests.md`)

- La paridad muestreada y el E2E en paralelo con un servidor por worker se hicieron para bajar el ciclo a ~40 s (desktop 136 tests, mobile 14). Fixture de paridad: 7.502 casos sobre las 48 líneas de v3 (20.105 casos en la corrida completa).
