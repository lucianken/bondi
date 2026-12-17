# Historial: cronologías y mediciones

Hechos fechados que explican el porqué de decisiones de comportamiento, agrupados por módulo. Las specs de `docs/specs/` citan este archivo y no lo repiten. Fuente: `CLAUDE.md` de `proyectoconsola` (producción congelada desde 2026-11-27) y el `ROADMAP.md`.

## Nombres (`ROADMAP.md`)

- 2026-11-28: el servicio de estado pasa a llamarse servicio de identificación de recorrido (pedido del usuario). El campo del lote `estado` pasa a `recorrido`, el contrato `estado.md` a `recorrido.md`, la carpeta `red/estado/` a `red/recorrido/` y el endpoint `POST /v1/estado` a `POST /v1/recorrido`. La identificación de línea (sufijo del label, `packages/identificacion`) no cambia de nombre.

## Datos en vivo y caché (`servicio-historial.md`)

- **2026-11-14, latencia del dato.** Sin caché en el servidor (Vercel serverless no comparte memoria entre instancias y había ≤ 2 usuarios). Medido 10:04–10:07: 18 requests a `/api/fleet?agency_id=56` contra la API CABA directa, con `s-maxage=20, stale-while-revalidate=40` y caché en memoria de 25 s: recepción − `fetchedAt` p50 52 s / máx 93 s; la app iba p50 60 s y hasta 122 s detrás de la API CABA. La revalidación del CDN reiniciaba el reloj con el mismo dato. Desde entonces las posiciones van con `Cache-Control: no-store`.
- **2026-11-14, timeout por agencia.** La respuesta normal tarda ~0,5 s; medido sin caché, ~1 de cada 3 pedidos Vercel→CABA no respondía y esperaba 25 s antes de servir `stale`. Se acotó a 5 s por agencia (`VEHICLES_TIMEOUT_MS`), `maxDuration` 30, región `gru1`.
- **La flota total en JSON nunca se pide:** desde Vercel falló con 502 a los 12 s. Solo la global en protobuf (~600 KB).
- **2026-11-23, servicio de historial encendido** (`"base": "https://bondi.lbasesoria.com/v1/"`); la caché local de historial queda como respaldo hasta que lleve 2 semanas estable.
- **2026-10-15 → 2026-11-10, caída de la API CABA** (ver `bondiradar`): motivó el caché como único consumidor.

## Corrimiento del sello CABA (`prediccion.md`, `pasos.md`, `avance-rumbo.md`)

- **ts CABA.** Base de `CABA_TS_OFFSET_S`: `ts_CABA − ts_CuandoSubo` del mismo punto GPS, p50 28 s / p90 30 s (50.550 puntos del 2026-11-14, 04–09 h), llevado a 60 s por una observación en campo del 2026-11-14 10:56 (línea 39, interno 93, parada Plaza de los Colegiales; una sola muestra).
- **Medición con pasos en parada (2026-12-12; valor aplicado el 2026-12-15).** 31 registros de «Pasó» (10 viajes, líneas 39, 42, 151, 166 y 168, 2026-11-14 a 2026-12-12) cruzados con los pings completos de las grabaciones de la NUC: para cada apretón, hora de sello en que el coche cruza la parada sobre su shape (interpolación entre pings de 60 s) menos la hora real del apretón. Se excluyó un apretón repetido en la misma parada (2026-11-22 15:22). Resultado con 30 registros: mediana 20 s, cuartiles 9–27 s; mediana por viaje 19 s, IC95 por viaje 15–24 s; con 60 s solo 7 de 30 intervalos son compatibles, con 20–30 s son 21 de 30. El IC no cubre los sesgos del método (interpolación, demora del apretón) y CuandoSubo da un piso de 28 s, así que el valor adoptado es **30 s** (decisión del usuario, 2026-12-15; antes 60 s). Error del dato: el reloj del iPhone estuvo ~57 s adelantado del 2026-11-14 al 2026-11-23 (`recibido_ms − serverTime`: 55 s el 11-14, 58 s el 11-23; en hora el 11-28 y el 12-12; el usuario lo corrigió); sin corregir la hora del apretón, esos 26 registros daban −32 s. El ETA mostrado no se afectó (usa `serverTime`). Cobertura: 5 líneas, de día y a la tarde-noche; no cubre cambios futuros del estampado de CABA.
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
- **2026-11-24, `officialRef`.** Primer volcado de Overpass: 1.881 relaciones, 211 con el tag. Al 2026-11-26: 184 de 646 ramales, todos los de las 27 líneas de CABA. Al 2026-12-05: 184 de 652 (vuelven 132ME, 47C y 47NO, sin el tag).

## Recorridos y paradas (`recorridos-paradas.md`)

- **2026-11-23, paradas compartidas.** Medido sobre las 129 líneas: 18.594 pares (línea, parada); 11.087 (60 %) comparten id con otra línea (4.603 ids compartidos); 1.813 tienen además otra parada de otra línea a ≤ 10 m con id distinto (3.204 pares; 660 de ellas solo por cercanía, sin id compartido); 11.747 quedan cubiertas por alguna de las dos reglas. El respaldo por 10 m fue decisión explícita del usuario.
- **2026-11-26, recorridos de CABA.** Las 27 líneas de CABA se rehicieron desde OSM (todos los recorridos con `official_ref`; los que no lo tienen se descartan; **revertido el 2026-12-05**, ver abajo). Respaldo previo: `data/backup_line_shapes_2026-11-26/`. Historial: `data/CHANGELOG_RECORRIDOS.md`.
- **2026-12-05, `official_ref` es etiqueta, no filtro** (decisión del usuario). Se revierte la regla del 2026-11-26: un recorrido que los coches hacen queda en `line_shapes` aunque no tenga `official_ref`. Vuelven 132ME (10768848, 10768850) y 47C/47NO (3075311, 4119935, 19912253, 19912254): 652 ramales. Motivo: 132ME lo sigue haciendo parte de los coches del 132B (~9 % de las idas); la 47 empeoró al sacar sus 4 recorridos (MAE del próximo coche 3–7 min 68 → 207 s; `prediccion colectivos/RESULTADOS.md`, «Recorridos nuevos en las líneas que más cambiaron»). Modelo reexportado sin reentrenar: `path_v4_l1_s1_r20261205`. Detalle: `data/CHANGELOG_RECORRIDOS.md`, 2026-12-05.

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

- **2026-11-27, el historial no viaja a la app** (decisión del usuario; ADR 0006, cambio al aprobar). El lote trae el último ping, el `recorrido`, el rumbo y la velocidad observada ya calculados en el servidor; la app no guarda historial en memoria ni en `localStorage`.
- 300–350 m por delante del último ping es lo que usa CuandoSubo como estimación; de ahí los topes de 150/350 m. Pendiente de calibrar contra el replay y los registros de "Pasó".
- Prueba en local: el servicio de historial solo permitía CORS desde el dominio de producción; en `localhost` la app caía a `/api/vehicles` (sin los 20 min de historial), así que al principio había menos coches con sentido conocido.

## Identificación (`identificacion.md`)

- Fixture 2026-07-15: 14.814 entidades, 13.685 válidas, 12.284 resueltos (12.426 era el conteo antes de validar y del bbox). 291 sufijos vigentes. 2026-11-10 de noche: ~9k coches (normal).
- Líneas 19, 133, 140 y 184 comparten `route_id`: de ahí la regla de solo sufijo.
- Fuente de la regla 1–199: `BabusNova/amba-gtfs/scripts/06_filter_amba.py` y `colectivos-label-line-map/PENDING_DISAMBIGUATION.md` ("Nacionales / CABA (líneas < 200)").
- 2026-11-14: ~1.900 sufijos pendientes + ~480 desconocidos sin resolver.

## Tests (`tests.md`)

- La paridad muestreada y el E2E en paralelo con un servidor por worker se hicieron para bajar el ciclo a ~40 s (desktop 136 tests, mobile 14). Fixture de paridad: 7.502 casos sobre las 48 líneas de v3 (20.105 casos en la corrida completa).

## Mediciones de CPU, identificación de recorrido y ETA (2026-11-27/28) (`specs/red-recorrido.md`, "Mediciones"; ROADMAP, "Decisión abierta")

**Resultado de la regla (aprobada antes de medir: ETA de todas las líneas ≤ 30 s de CPU por lote de 60 s, p95, un núcleo): no cabe; el ETA queda en el teléfono.** Peor ventana (día hábil, pico 8–9 h): V2 (sin coche de adelante) p95 37,9 s; V1 (con coche de adelante) p95 82,3 s (historial 20 min) y 96,5 s (60 min), medidos en esta PC, que es más rápida que un vCPU de VPS barato. Solo la corrida de la red (ONNX) de todas las filas ya ocupa ~28 s. En fin de semana V2 da 21,3 s, pero la regla toma el peor caso.

**Máquina:** AMD Ryzen 7 5800X3D (8 núcleos, 16 hilos), 32 GB, Windows 10, Python 3.13, numpy 2.3.3, onnxruntime 1.26.0 (`intra_op` = `inter_op` = 1, secuencial, sin spinning). Código de referencia leído de `prediccion colectivos` sin modificarlo (`inference/path_reference.py`, `v2/geo_assign.py`). Paquete `path_v4_l1_s1_r20261126` (129 líneas, 646 shapes). Los scripts de una sola vez quedaron en la carpeta temporal de la sesión, fuera de los repos. No se midió con `red` ni dentro de un contenedor, porque todavía no existen.

**Método.**
- Lotes de 1 por minuto armados con las grabaciones de la NUC (`Z:\grabaciones`) del 2026-09-15 (martes) y del 2026-09-19 (sábado). Ventanas de 8:00, 14:00 y 17:30; 60 lotes por ventana, más 5 de calentamiento que se descartan. Línea del coche: solo por sufijo del label, con `LABEL_LINE_MAP.json` de `prediccion colectivos` y `on_date` = fecha del archivo. Entra al lote el coche cuyo último ping tiene ≤ 600 s. Historial: pings de los últimos 20 o 60 min. El pedido se arma con la forma de `contratos/recorrido.md`.
- **M1:** parseo del JSON; por coche, `compatible_shapes`, `direction_from_geometry` y `_sense` (`trailing_run`) sobre cada compatible, como en `predict_from_raw`; candidatos con `p` = 1/n; rumbo y velocidad observada; serialización. Se mide la CPU de proceso (`process_time`) por lote.
- **M2:** por coche con `recorrido`, cada candidato y cada parada con `stops_m` ≥ `d_m` + 100 m, en bloques de 16 paradas. Se corta cuando el bloque pasa 2.400 s. Se usan `build_segments`, `state_vector` y `run_network` de la referencia, con filas agrupadas por línea y ordenadas por cantidad de tramos (B = 256).
  - V1: `tlb`/`lbf` con el historial de los otros coches de la línea en el lote. `last_bus` se reimplementó proyectando cada coche una sola vez por shape y por lote: 0 diferencias contra `PR.last_bus` en 2.553 filas. La original cuesta ~38 ms por fila, ~10.000 s por lote, y no es viable tal cual.
  - V2: mismas filas, con `tlb` = 3600 y `lbf` = 0.
- **Contención:** la corrida completa se hizo con 6 procesos en paralelo, y otra sesión usaba la PC al mismo tiempo; eso infló la CPU de 1,3 a 1,6 veces. Por eso las tablas usan el **costo unitario en solitario**, medido sobre 12 lotes (M1) y 4 lotes (M2) del 2026-09-15 a las 8:00 corridos solos, aplicado a los coches y filas reales de cada lote:
  - M1: 1,64 ms por coche.
  - V1: 297 µs por fila (20 min) y 348 µs (60 min).
  - V2: 136 µs por fila, de los que 103 µs son del ONNX.
  - Los números crudos con contención están en los `.jsonl` de la corrida y son cota superior.
- **Bloque B del ONNX** (1 lote, en solitario): B = 64 → 27,1 s; 256 → 27,8 s; 1.024 → 29,9 s. Se usó 256; la diferencia es chica.

**M1. Servicio de identificación de recorrido, toda la flota** (CPU s por lote, p50 / p95 / máx; reloj ≈ CPU)

| Día, ventana | Coches (p50) | Hist. 20 min | Hist. 60 min | Pedido JSON (gzip) 20 / 60 min | Respuesta |
|---|---|---|---|---|---|
| Hábil 8–9 | 6.992 | 11,4 / 11,6 / 11,6 | 11,6 / 11,7 / 11,7 | 5,8 (1,3) / 15,1 (3,6) MB | 1,5 MB (0,19 gz) |
| Hábil 14–15 | 6.422 | 10,5 / 10,6 / 10,6 | 10,6 / 10,7 / 10,7 | 5,5 (1,2) / 14,2 (3,4) MB | 1,35 MB |
| Hábil 17:30–18:30 | 6.788 | 11,1 / 11,1 / 11,1 | 11,2 / 11,3 / 11,3 | 6,0 (1,4) / 15,8 (3,8) MB | 1,5 MB |
| Sábado 8–9 | 3.672 | 6,0 / 6,2 / 6,2 | 6,1 / 6,3 / 6,3 | 3,1 (0,7) / 7,9 (1,9) MB | 0,8 MB |
| Sábado 14–15 | 3.860 | 6,3 / 6,4 / 6,4 | 6,4 / 6,5 / 6,5 | 3,3 / 8,8 MB | 0,8 MB |
| Sábado 17:30–18:30 | 3.742 | 6,1 / 6,2 / 6,2 | 6,2 / 6,3 / 6,3 | 3,0 / 8,0 MB | 0,8 MB |

- El 99 % del tiempo es el cálculo; parseo y serialización suman < 0,1 s.
- Historial de 60 min: +1–2 % de CPU, porque la regla de sentido usa 15 min.
- Fracción de un núcleo en el pico hábil: 0,19 (esta PC).
- **El reloj del lote (11,6 s) ya pasa el tope propuesto de 10 s de `recorrido.md` en esta PC.** En un VPS haría falta repartir por línea entre núcleos u optimizar la proyección; la vectorizada que usa `last_bus` acá fue unas 20 veces más rápida.
- Memoria, aproximada (pico del proceso menos el proceso base con el día cargado): paquete +40 MB; servicio con historial de 20 min ~160 MB y de 60 min ~300 MB; con la sesión ONNX (+8 MB) y las filas del ETA, ~300 MB y ~460 MB.

**M2. ETA a cada parada adelante, las 129 líneas** (CPU s por lote, p50 / p95 / máx; 20 lotes por ventana, uno cada 3)

| Día, ventana | Filas p95 | V1, 20 min | V1, 60 min | V2 | Recorrido + V2 (p95) | \|V1−V2\| p50 / p95 |
|---|---|---|---|---|---|---|
| Hábil 8–9 | 277.358 | 80,9 / 82,3 / 82,4 | 94,9 / 96,5 / 96,6 | 37,3 / 37,9 / 38,0 | 49,4 | 1,8 / 8,0 s |
| Hábil 14–15 | 245.029 | 71,2 / 72,7 / 72,8 | 83,5 / 85,3 / 85,4 | 32,8 / 33,5 / 33,5 | 44,1 | 2,9 / 9,4 s |
| Hábil 17:30 | 256.515 | 75,0 / 76,1 / 76,2 | 88,0 / 89,3 / 89,3 | 34,6 / 35,1 / 35,1 | 46,1 | 2,7 / 14,1 s |
| Sábado 8–9 | 155.878 | 45,0 / 46,2 / 46,5 | 52,7 / 54,2 / 54,5 | 20,7 / 21,3 / 21,4 | 27,5 | 2,6 / 10,8 s |
| Sábado 14–15 | 151.901 | 44,3 / 45,1 / 45,1 | 51,9 / 52,9 / 52,9 | 20,4 / 20,8 / 20,8 | 27,1 | 3,0 / 14,7 s |
| Sábado 17:30 | 144.676 | 42,1 / 42,9 / 43,0 | 49,3 / 50,3 / 50,5 | 19,4 / 19,8 / 19,8 | 25,9 | 3,4 / 15,2 s |

- Filas por coche: ~40. Tramos por fila: ~30.
- El 15–20 % de las filas cae después del horizonte, porque se evalúan bloques enteros de 16 paradas. Aun sin esas filas, el ONNX del pico hábil queda en ~23 s.
- Reparto de V1 en el pico hábil: `last_bus` 42 s, tramos y estado 8,5 s, ONNX 28 s.
- En el 2–4 % de los candidatos el ETA baja más de 1 s entre una parada y la siguiente (no es monótono).

**Por cantidad de líneas** (las de más coches en la ventana; CPU s por lote en el p95, esta PC)

| Día, ventana | Líneas | Coches | V1, 20 min | V1, 60 min | V2 |
|---|---|---|---|---|---|
| Hábil 8–9 | 1 (la 60) | 242 | 7,8 | 10,5 | 2,5 |
| | 10 | 1.330 | 29,5 | 37,2 | 10,6 |
| | 30 | 2.860 | 50,4 | 60,9 | 20,4 |
| | 60 | 4.583 | 66,8 | 79,5 | 28,8 |
| | 129 | 6.995 | 82,3 | 96,5 | 37,9 |
| Sábado 8–9 | 10 | 755 | 18,5 | 23,5 | 7,2 |
| | 30 | 1.595 | 28,8 | 35,0 | 12,0 |
| | 60 | 2.508 | 37,8 | 44,9 | 16,5 |

- La línea grande (la de más coches en el pico) es la 60, con 242 coches.
- Por línea, en el pico hábil: coches p50 48 y p95 114; V2 p50 0,22 s y p95 1,04 s; V1 (20 min) p50 0,43 s y p95 2,8 s.
- El costo se reparte por línea según el tiempo de reloj de cada línea dentro del lote.

**Líneas que se miran a la vez (estimación, no dato).**
- Supuesto: en el pico, el 10 % de los usuarios tiene la app abierta en el mismo minuto, con una línea cada uno. La popularidad de cada línea va entre proporcional a sus coches y Zipf.
- 100 usuarios → ~10 a la vez → 8–10 líneas distintas.
- 3.000 usuarios → ~300 a la vez → 80–110 líneas, casi todas.

**Factor de corrección a un vCPU de VPS barato: ×2 (rango ×1,6–×2,5), estimación.**
- Referencia reproducible en esta PC, un hilo: matmul de 1.024×1.024 en float64 ×10 en 0,39 s (55 GFLOPS); bucle Python de 5 M iteraciones en 0,36 s; operación elemento a elemento sobre 2 M ×20 en 0,34 s.
- El factor sale del rendimiento por núcleo publicado de un Zen 3 a 4,5 GHz frente a los Xeon E5 v3/v4 o EPYC compartidos de los VPS baratos.
- Hay que reemplazarlo corriendo el mismo benchmark en el servidor elegido.
- Con ×2, en el pico hábil:
  - identificación de recorrido ~23 s por lote (0,4 vCPU);
  - ETA de todas las líneas: V2 ~76 s, V1 ~165–193 s;
  - ETA de 10 líneas: V2 ~21 s, V1 ~59 s.

**Servidor (F2.2), con el ETA en el teléfono.**
- RackNerd 2,5 GB / 2 vCPU alcanza para ≤ 100 usuarios: la identificación de recorrido usa ~0,4 vCPU (0,8 con margen ×2) y ≤ 0,5 GB.
- El costo de la identificación de recorrido no crece con los usuarios. Con 3.000, la CPU de la identificación de recorrido es la misma y lo que crece es servir los archivos del caché, que no se midió.
- Lo que sí falta resolver es el tope de respuesta: un solo proceso tarda ~23 s por lote en un vCPU. Hay que paralelizar por línea en los 2 vCPU u optimizar la proyección para quedar cerca de 10 s.

**Si el ETA fuera al servidor** (descartado por la regla):
- ≤ 100 usuarios (~10 líneas) en 2 vCPU: V2 cabe (~44 de 120 vCPU-s por lote, contando la identificación de recorrido); V1 queda justo (~82 de 120, sin margen ×2).
- 3.000 usuarios (~100 líneas) en 4 vCPU: V2 ~100 de 240 vCPU-s; V1 ~190 de 240, así que haría falta más que el plan de 4 vCPU.

**No medido:**
- Dentro del contenedor con límite de 1 vCPU, el tamaño de la imagen, el arranque y el pedido HTTP de extremo a extremo: el servicio `red/recorrido/` todavía no existe.
- La CPU y la memoria del caché, y el ancho de banda con 3.000 usuarios.
- El vCPU real de RackNerd: el factor es una estimación.

## Identificación de recorrido por lote (F1.7) (2026-11-30)

Medición de `red.lote.procesar_lote` con la flota completa, contra el tope de 10 s por lote de `recorrido.md`. Reemplaza el «~23 s por lote» de arriba (era el código original, coche por coche: 11,6 s en esta PC).

**Cómo se midió.** Día hábil 2026-09-15 desde las 8:00, lote por minuto, historial de 20 min; 5 lotes de calentamiento descartados y 60 medidos. 8.247 coches del día, 129 líneas, 6.856–7.077 coches por lote (~7.000 con recorrido), 118.668 pings de historial en el primer lote. Esta PC (Ryzen 7 5800X3D), Python 3.13, numpy 2.3.3, paquete `path_v4_l1_s1_r20261126`. Corridas con `keep_awake.py`, sin otra carga pesada. Las dos corridas de procesos (1 y 2) son distintas, con el mismo día pickleado.

| | 1 proceso | 2 procesos |
|---|---|---|
| Primer lote, en frío (caché vacía, paquete recién cargado) | 29,7 s | 20,6 s |
| Lote en régimen, p50 / p95 / máx | 5,02 / 5,31 / 6,64 s | 2,80 / 3,10 / 4,29 s |
| CPU por lote (suma de todos los procesos) | 4,95 s | 4,74 s |
| Memoria (RSS) de los trabajadores | n/a (en el mismo proceso) | 161 y 163 MB |

Con el `×2` a un vCPU de VPS (estimación del apartado anterior), contra el tope de 10 s:
- **1 proceso: justo.** p50 ≈ 10,0 s, p95 ≈ 10,6 s, máx ≈ 13,3 s: **en el tope y a veces por encima**.
- **2 procesos (2 vCPU): cabe con margen.** p50 ≈ 5,6 s, p95 ≈ 6,2 s, máx ≈ 8,6 s. Con un solo vCPU real, los 2 procesos no ayudan (la CPU total sigue siendo ~4,7 s por lote ≈ 9,5 s con el ×2).
- El primer lote en frío (20–30 s, ×2 en el VPS) pasa el tope: ocurre al arrancar o al cargar un paquete y el caché tiene que tolerarlo (el timeout del servicio, `RED_TIMEOUT_LOTE_S`, es de 120 s por defecto).
- Mejora contra el original: 11,6 s → 5,0 s con un proceso (proyección incremental y vectorizada); 2,8 s con dos.

**`ultimos_pasos_linea`** (último paso de algún coche por cada parada, las 129 líneas, un proceso, con la caché de proyecciones): primer lote 28,0 s; en régimen p50 3,51 / p95 3,69 / máx 3,95 s; CPU 3,46 s por lote. Es un cálculo aparte del anterior (cada uno tiene su caché en la medición; en un servicio compartirían las proyecciones). Peso de la propuesta de campo `ultimosPasos` (`docs/contratos/lote.md`): 33.051 pares recorrido-parada, 31.412 con paso; JSON por línea p50 747 B, p95 2.353 B, máx 6.756 B, total 132.035 B; gzip 290 / 682 / 1.251 B y 44.290 B en total.

**El cuelgue de `ProcesadorLotes` (primera medición con 2 procesos).** La primera corrida con 2 procesos y la flota completa no terminó en 68 minutos (un lote tardó 3.908 s según el registro; los trabajadores casi sin CPU). Con las 4 líneas de la equivalencia no ocurría.
- No se logró reproducir el cuelgue con la flota completa: la medición final con el código nuevo (65 lotes con 2 procesos, máx 4,29 s) no se colgó; una corrida de diagnóstico con el código viejo anduvo 24 lotes normales y después murió un trabajador (con un temporizador de diagnóstico del propio test activo, que pudo causarlo), y un lote sintético de 7.000 coches con 17 pings (mensajes de ~4 MB) tampoco. La causa exacta del lote de 3.908 s queda sin confirmar.
- Lo que sí se encontró en el código: el padre escribía los pedidos a todos los trabajadores y después leía las respuestas en orden, sin límite de tiempo, y conservaba abierto el extremo de la conexión del hijo. Cuando un trabajador moría (se vio uno morir en una corrida de diagnóstico a los ~90 s), el padre recibía un error crudo (`BrokenPipeError`/`EOFError`) en Windows; en Linux, al seguir abierto el extremo del hijo, la lectura se queda esperando para siempre (razonado, no probado en el contenedor).
- Arreglo (`red.lote`): el pedido y la respuesta de cada trabajador viajan en un hilo propio; el padre cierra el extremo del hijo; todo el lote tiene `timeout_s` (120 s; variable `RED_TIMEOUT_LOTE_S` del servicio); un trabajador que muere, falla (el error se le manda al padre con su texto) o no responde hace que se cierren todos los procesos y se levante `ErrorProcesador`; el lote siguiente arranca procesos nuevos. El servicio contesta 500 con el mensaje.
- Tests: lote de 7.000 coches con 17 pings en 2 procesos y timeout (igual al de 1 proceso); trabajador muerto, error claro sin esperar al timeout y recuperación en el lote siguiente; trabajadores que no responden a tiempo, error claro.
