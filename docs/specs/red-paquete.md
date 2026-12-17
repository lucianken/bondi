# Spec: armado del paquete (F1.6) y paquete sin reentrenar (F1.8)

**Estado: aprobada (2026-11-27), con las recomendaciones de cada decisión, incluido el umbral de la "Decisión abierta" del ETA (D5 de `red-recorrido.md`).**

Parte: **red** (`red/paquete/`, más la definición del modelo en `red/python/red/modelo/`, ver D2). Depende de F1.1 (contrato del paquete), F1.5 (`red-reglas.md`). F1.7 (`red-recorrido.md`) comparte con esta tarea el paquete de pruebas y la medición del ETA. Lectura previa: `ROADMAP.md` (Contratos 1; "Decisión abierta: ETA en el teléfono o en el servidor"; F1.6, F1.8), `adr/0003-limites-y-paquete.md`, `porte.md` §2.1–2.2 y P1, P3, P5. Contratos que se citan por nombre (los escribe F1.1/F1.4, no esta tarea): `docs/contratos/paquete.md`, `lote.md`, `recorrido.md`, `modelo.md`.

## Objetivo

F1.6: del checkpoint al paquete publicado, en un solo comando y sin pasos a mano: export ONNX con verificación contra el modelo entrenado, archivos por línea con los recorridos de la fuente vigente, fixture de paridad para `packages/core`, validador y publicación inmutable. F1.8: cuando cambian los recorridos, el mismo flujo arma un paquete nuevo **con los mismos pesos**, sin torch ni checkpoint si no hacen falta, y lo deja propuesto.

### Criterio de terminado (verificable)

**F1.6**
1. `red-paquete armar` (nombre del comando a fijar en la implementación) toma un checkpoint, la carpeta de recorridos, el `LABEL_LINE_MAP.json` y la calidad por línea, y produce una carpeta de paquete que **pasa el validador**; con el checkpoint del export vigente (`path_v4_l1_s1_r20261126`) produce un paquete cuyo `path_eta.onnx` da los mismos ETA que el actual (la verificación del export, abajo).
2. El validador rechaza, con un mensaje que nombra línea y shape, los casos de la sección "Pruebas". En particular rechaza el caso de la 42: recorridos de dibujo distintos a los del modelo.
3. La CI de `bondi` genera el fixture de paridad con un paquete sintético, sin versionar ningún JSON grande, y lo deja como artefacto para el job de paridad de `packages/core` (F3.2).
4. `publicar` escribe la versión de forma atómica e inmutable (no pisa una versión existente).
5. Se midió y quedó registrado (en `docs/historial.md`): peso del paquete por parte, tiempo de armado y de validación; y se entregó a F1.7 el script de medición del ETA (ver "Mediciones").
6. En `prediccion colectivos` no quedan `export_path_onnx.py`, `gen_path_parity_fixture.py` ni la definición de `PathETAModel`: importa `red` (como F1.5).

**F1.8**
7. Con los mismos pesos y recorridos nuevos sale un paquete **válido y distinto** del anterior (sección "Pruebas"), con el mismo `path_eta.onnx` (mismo sha256), por un comando local y por un disparo de CI.

## Prerrequisitos

- F1.5 cerrada (el export importa `red.geo_assign`, `red.stops`, `red.geometria`, `red.path_reference`).
- Las rutas fijas a `proyectoconsola/data/line_shapes` ya son argumento (F1.5, prerrequisito 4). El comando exige `--recorridos`; no hay default.
- La ventana de mudanza de F1.5 sigue abierta para `export_path_onnx.py`, `gen_path_parity_fixture.py` y `path_onnx.py`: esta tarea los mueve dentro de ella, no después.
- Hasta el corte (F1.2, F1.3) la fuente de recorridos, `LABEL_LINE_MAP.json` y calidad es `proyectoconsola` (solo lectura); después, `red/datos/`. El comando recibe las rutas por argumento y **registra en el manifest el commit y si el árbol de origen estaba sucio** (hoy `_git_head(shapes_dir.parents[1])` asume la estructura de `proyectoconsola`; se generaliza a "el repo que contiene la carpeta").
- Python 3.13; en CI, torch CPU solo en el job `red-modelo` (ver D3).

## Qué se mueve, función por función

Destino de lo importable (lo necesita también el entrenamiento): `red/python/red/modelo/`. Destino de los comandos: `red/paquete/`.

| Origen en `prediccion colectivos` | Destino | Qué pasa |
|---|---|---|
| `prediccion/models/path_eta.py`, definición (hasta ~la línea 360): `SEG_BASE_M`, `MAX_SEG`, `N_STATE`, `build_path_segments`, `shape_cell_midpoints`, `build_shape_table`, `load_shape_points`, `STOP_KEY_SPAN`, `build_stop_key`, `stop_features`, `stop_input`, `IndexMaps`, `PathETAModel` (`checkpoint_dict`, `from_checkpoint`) | `red.modelo` (D2) | **Parte.** Se mueve la definición. Se quedan (entrenamiento): `PATH_COLS`, `STOPPED_MPS` y siguientes, `read_cols`, `state_features`, `table_to_batch`, `run_model`, `PathETADataset`, `BAND_*`, `band_calibration`, `band_quantile`, `pinball`, `predict_path`, `path_traffic_coverage`; importan la definición de `red`. `load_shape_points(lines, shapes_dir)` exige `shapes_dir`. `STOPPED_MPS` (0,5) lo usa el export: se mueve o se lee de `manifest` (a verificar al partir el archivo). |
| `prediccion/models/a3_eta.py`: `TimeEncoder`, `CityGridEncoder` | `red.modelo` | **Parte.** Son del grafo del modelo, no opcionales. `a3_eta.py` los importa de `red` (una sola definición); `TrajectoryEncoder`, `FleetEncoder`, `A3ETAModel` se quedan. |
| `prediccion/v2/traffic/feature.py`, `grid.py` | según D1 | Ver D1 (P5). |
| `prediccion/inference/path_onnx.py` (122 líneas): `INPUT_NAMES`, `STOP_INPUT_NAMES`, `OUTPUT_NAMES`, `input_names`, `PathETAOnnx`, `segment_inputs_from_rows`, `export_onnx`, `run_onnx` | `red.modelo` | Entero, tal cual. |
| `prediccion/scripts/export_path_onnx.py` (274 líneas): `reshape_checkpoint`, `export`, `_verify`, `_sha`, `_round_flat`, `main` | `red/paquete/` | Mover; cambios: `--shapes-dir` obligatorio; sin `DEFAULT_LINE_SHAPES_DIR`; `_git_head` generalizado y con marca de árbol sucio; `manifest.checkpoint.path` deja de guardar la ruta local absoluta y guarda nombre y sha256 del `.pt`; `CONTRACT_VERSION` (hoy `"2.3"`) viene de `docs/contratos/modelo.md`. `--reshape` pasa a ser la base de F1.8. `experiments/recorridos_nuevos_42/reexport.py` (importa el script) se repunta. |
| `prediccion/scripts/gen_path_parity_fixture.py` (414 líneas): `_scenarios`, `_assign_scenarios`, `_geo_sense_scenarios`, `_snap_cases`, `main` | `red/paquete/` | Mover y reescribir en lo que sigue. (a) `--out` obligatorio (hoy por defecto escribe en `../proyectoconsola/test/fixtures/path_parity.json`). (b) Se genera con un paquete sintético en CI y con el real al publicar; nunca se versiona. (c) Cubre además `snapshot_ts`, `ts_offset_s` (`CABA_TS_OFFSET_S` = 60) y feriado (`porte.md` R4: hoy el fixture no los cubre). (d) **Cambio de forma (R9):** cada caso parte del `recorrido` (candidatos con `shape_id`, `p`, `sentido`, `d_m`) y verifica ajuste al recorrido y ETA por candidato; esto depende de la separación de `predict_from_raw` de F1.7. Hasta que F1.7 la entregue, el generador sigue usando `predict_from_raw` como hoy; los casos "dado el recorrido" se agregan cuando exista `desde_recorrido` (secuencia en el reporte: F1.7 tiene que dejar esa función antes de que F3.2 consuma el fixture). (e) `tlb` y `lbf` (coche de adelante) entran como datos explícitos del caso, ver "Riesgos nuevos". |
| `scripts/instalar_modelo.js` de `proyectoconsola` (base del validador) | `red/paquete/` (validador) | No se mueve el JS: se reescribe el validador en Python (D4), con las reglas de `instalar_modelo.js` (manifest, versión de contrato, `model_version` = carpeta, tamaño y sha256 de cada archivo, cada línea del manifest con su `lines/<N>.json`, ONNX declarado) más las nuevas. |
| Tests: `test_stops_feature.py` (resto, con torch), `test_export_reshape.py` (3), `test_path_export.py` (21), `test_path_eta.py` (14, partido: modelo y tramos a `red`; `pinball` y `band_*` se quedan) | `red/paquete/tests/` y `red/python/tests/` | Se mueven los que prueban comportamiento; `test_path_export.py` se reescribe sobre un modelo sintético (hoy usa `data/ml/export/path_v2b_s0` y `data/ml/v2b/eval`, que `bondi` no tiene). |

### Qué se escribe nuevo

- **`armar`**: orquesta export → archivos por línea → manifest → validar. Entradas: checkpoint, `--recorridos`, `--label-map`, `--calidad` (P3, abajo), `--version`. Para lo que hoy genera Node (`public/data/paradas/{N}.json` con `build_paradas_compartidas.js`, `officialRef` con `build_official_ref.js`, catálogo con `build_line_shapes_index.js`) el armado **invoca esos scripts tal cual** (se mueven a `red/datos/` en F1.3) y copia su salida; la CI de `bondi` ya tiene Node. Qué archivos van y con qué nombres lo fija `docs/contratos/paquete.md` (a verificar contra F1.1).
- **`validar`**: ver abajo.
- **`publicar`**: escribe la carpeta de la versión en un directorio temporal, la valida ahí, y la hace visible de forma atómica (renombre o `manifest.json` al final); si la versión existe, falla. Destino: almacenamiento de objetos (ADR 0002), con una interfaz de dos destinos: carpeta local y S3-compatible (D5). Las credenciales del objeto viven solo en el job de publicación de la CI, sin vencimiento (regla del repo: nada que renovar a mano).
- **Generador del paquete sintético** (`red/paquete/tests/sintetico.py`): checkpoint de juguete (como el de `test_export_reshape.py`: `hidden=16`, un recorrido de ~220 puntos, 2 líneas) y su paquete. Lo usan los tests de F1.5/F1.6/F1.7, el fixture de CI y la prueba de F1.8.
- **Script de medición del ETA** (`red/paquete/medir_eta.py`): ver "Mediciones".

### Validador (reglas)

Falla con un mensaje por regla violada, que nombra línea y shape cuando corresponde:

1. `manifest.json` presente y legible; sha256 y tamaño de cada archivo coinciden; ningún archivo sin declarar ni declarado sin existir.
2. Versión de cada contrato (paquete, modelo, y los que `paquete.md` liste) conocida: N o N−1; N+1 se rechaza. `model_version` = nombre de la carpeta, como hoy.
3. `manifest.assignment` == `red.geo_assign.manifest_params()` de la versión de `red` con que se valida (hoy lo exige `load_bundle`); y la versión de `red` del manifest es una versión instalable (a definir en `paquete.md`).
4. Cada línea habilitada (config de calidad) está en `manifest.lines` y tiene su archivo; `stops_m` presente en todos los shapes si `stops_feature`.
5. Solo líneas 1–199; colores `#rrggbb`.
6. `LABEL_LINE_MAP`: esquema v3, 1:1 sufijo → línea por vigencia, **sin solapamientos de vigencia** (`identificacion.md`).
7. Calidad: toda línea con calidad está habilitada (`nota` es opcional desde 2026-12-17, ver `paquete.md`).
8. **Recorridos de dibujo idénticos a los del modelo.** Para cada línea habilitada: los mismos `shapeId`; por shape, mismos `points` (a 6 decimales, como los escribe el export), mismo `length_m`; `stops_m` == `project_stops(points, paradas de dibujo)`; `cells` == `shape_cell_midpoints(points)` (tolerancia 1e-5 grados, la del export). Si `paquete.md` fija que dibujo y modelo son físicamente el mismo archivo, la regla pasa a: no existe una segunda copia de `points`, y `cells`/`stops_m` se derivan de ellos. (El caso que cierra: 2026-11-25/27, ADR 0003.)
9. Humo de la inferencia: el ONNX carga en `onnxruntime` y la referencia (`red.path_reference`) predice un ETA finito y ≥ 0 sobre una fila por línea (extensión propuesta; no está en la lista del roadmap).

## Verificación del export contra el modelo entrenado

Se conserva lo que hoy hace `export_path_onnx.py` y se agrega un chequeo:

- Por shape: las celdas del checkpoint coinciden con `ShapeGeo(points)` (`1e-5`) y las paradas del checkpoint con `project_stops(points, paradas)`; si no, **aborta** (con `--reshape` se reconstruyen: F1.8). Es la salvaguarda contra desfase entre entrenamiento y recorridos.
- `_verify`: ONNX vs PyTorch sobre 400 filas sintéticas, error máximo ≤ 0,05 s.
- **Nuevo (pedido por el roadmap, "verificación de la referencia contra el modelo entrenado"):** la referencia `red.path_reference` (numpy + onnxruntime, el mismo camino que seguirá el `core` en TS) contra PyTorch sobre filas sintéticas del paquete recién escrito: `build_segments` + `state_vector` + ONNX vs `segment_inputs_from_rows` + `PathETAModel.forward`, mismo umbral de 0,05 s (a verificar que la referencia lo cumple en el export vigente).

## Decisiones que necesitan al usuario

| # | Decisión | Recomendación |
|---|---|---|
| D1 (P5) | Dependencias de `PathETAModel` hacia el A3 (`TimeEncoder`, `CityGridEncoder`) y el tránsito (`TrafficTable`, `last_complete_window`, `N_NORM`, `N_POOLED`, `SPEED_NORM_MPS`, `TRAFFIC_DIM`, y `v2/traffic/grid.py`). El modelo en producción no usa tránsito. Los checkpoints son diccionarios de tensores, listas y `cfg` (`checkpoint_dict`), no objetos serializados con la clase, así que mover clases no rompe `torch.load`; lo que cambia la carga es qué hace `from_checkpoint` con `cfg["traffic_feature"]`. | **`TimeEncoder` y `CityGridEncoder` van tal cual a `red.modelo` (el grafo los necesita). El tránsito sale de la clase de `red` con un único punto de extensión (`extra_dim` y un gancho que devuelve características extra por tramo, 0 por defecto); la subclase del experimento vive en `prediccion colectivos` con `TrafficTable` y `grid.py`, sin copiar `forward`.** Cómo siguen cargando los checkpoints: (i) los de producción (v2c, v3, v4 y reexportados; `cfg` sin `traffic_feature`) cargan igual por construcción; (ii) los de tránsito cargan con la subclase de la investigación y con la clase de `red` dan un error que lo dice; (iii) prueba: cada checkpoint existente se carga con la clase vieja y con la de `red` y el `forward` da **idéntico** sobre filas fijas. Alternativa (a): llevar `feature.py` y `grid.py` (225 + 54 líneas de experimento, numpy) tal cual: cero riesgo de comportamiento, pero `red` queda con código que producción no usa. Elegir (a) si se piensa retomar tránsito en producción. A verificar antes: cuántos checkpoints con `traffic_feature` existen en `data/ml/` y si alguno hay que conservar. |
| D2 | ¿Dónde vive la definición del modelo? `porte.md` la manda a `red/paquete`; el roadmap no la nombra (solo asigna a `red/python/red/` "entradas del modelo, referencia de inferencia"). El entrenamiento tiene que importarla, y `red/paquete/` es una carpeta de comandos, no el paquete instalable. | **`red/python/red/modelo/`**, con torch como extra `modelo` (el servicio de identificación de recorrido no lo instala). `red/paquete/` queda con los comandos (armar, validar, publicar, fixture, medición), que importan `red[modelo]`. |
| D3 | CI: el export y sus tests necesitan torch (CPU) y onnx. | Dos jobs: `red-base` (numpy; asignación, referencia sin red, validador) y `red-modelo` (torch CPU + onnx + onnxruntime; export, verificación, fixture, F1.8). Torch CPU se cachea. El job de publicación corre `red-modelo` más el paquete real. |
| D4 | El validador: porte.md (corrección 8) dice que el del manifest va a `packages/contratos` y `red/paquete` lo usa; pero `red` no importa de `packages/` (límite de ADR 0003) y varias reglas cruzan archivos (dibujo = modelo, vigencias, `stops_m`). | **Validador autoritativo en Python en `red/paquete`** (corre antes de publicar, ve todos los archivos). `packages/contratos` valida en TS solo la forma (esquema del manifest y versiones) cuando el caché o la app cargan el paquete. Un esquema JSON compartido (en `docs/contratos/`, a coordinar con F1.1) y los mismos paquetes de prueba válidos e inválidos corridos por los dos validadores evitan que diverjan. |
| D5 | Destino de publicación durante la construcción: el almacenamiento de objetos todavía no existe (F2.2 no se contrata antes de hacer falta; el backend corre en VMagente). | `publicar` con dos destinos: carpeta (la que lee el caché en VMagente, hoy) y S3-compatible (R2 u otro, cuando exista). Se escribe contra la interfaz, no contra R2. Si se elige R2: claves de API sin vencimiento como secreto del job de publicación. |
| D6 (P3) | Fuente de `enabledLines` y calidad por línea (`quality`, `qualityNote`; hoy `public/config/prediccion.json`). `activeModel` desaparece. | `red/datos/calidad_por_linea.json` (fuente editable y versionada), que el armado copia al paquete; hasta el corte `armar` lee `proyectoconsola/public/config/prediccion.json` (ignora `activeModel`). Los datos de calidad (MAE, % fantasma y no anunciado) los produce la investigación; esta tarea solo los empaqueta. |
| D7 | Cómo se arma F1.8: desde el checkpoint (`--reshape`, requiere torch) o desde el paquete anterior. | **Desde el paquete anterior** como camino por defecto (ver F1.8: el ONNX no contiene geometría, así que no hace falta torch ni checkpoint) y `--reshape` desde el checkpoint como camino de contraste. |

## F1.8. Paquete nuevo sin reentrenar

**Qué hace.** `red-paquete rearmar --base <paquete anterior> --recorridos <carpeta> [--calidad ...] [--label-map ...]`:

1. Lee el paquete base (validado). Copia `path_eta.onnx` sin tocarlo: mismos pesos, mismo sha256. El grafo ONNX recibe los tramos ya armados y no tiene geometría (`PathETAOnnx.forward`); la geometría está en `lines/<N>.json` (`points`, `cells`, `stops_m`). El export vigente lo confirma: `path_v4_l1_s1`, `path_v4_l1_s1_shapes20261126` y `path_v4_l1_s1_r20261126` tienen el mismo `path_eta.onnx` byte a byte.
2. Regenera `lines/<N>.json` desde los recorridos nuevos (`points`, `cells` = `shape_cell_midpoints`, `stops_m` = `project_stops`, `length_m`), reutiliza `manifest.lines` (índice de línea del modelo) y reescribe `n_shapes`, `n_cells`, `files` y una marca de origen (`reshaped_from`, como hoy: paquete base, commit y estado de los recorridos, fecha, "sin reentrenar", líneas sin shapes).
3. Regenera lo derivado de recorridos (paradas compartidas, `officialRef`, catálogo, dibujo) y valida con el mismo validador de F1.6.
4. Publica como versión nueva y la **propone**; activarla es del servidor (F2.1), no de esta tarea.

**Casos de borde.** Una línea del modelo sin recorridos en la carpeta nueva se declara en `lines_without_shapes` y el validador exige que no esté habilitada (hoy `--reshape` solo avisa). Una línea con recorridos pero sin embedding en el modelo no puede entrar: queda "fuera del modelo" (sin ETA). Sin cambios en los recorridos (mismo contenido), `rearmar` no produce paquete ("nada que armar").

**Disparo.** Comando local en la PC hasta el corte (la fuente está en `proyectoconsola`, fuera del repo). Desde F1.3, un workflow de la CI que corre cuando cambia `red/datos/recorridos/**` (ruta a confirmar en F1.3), arma, valida, publica y propone. Nada a mano.

**Alcance de calidad.** `rearmar` no mide si el modelo sigue prediciendo bien sobre recorridos que no vio (el `CityGridEncoder` usa celdas de 500 m; un desvío por calles que el entrenamiento no cubrió puede predecir peor). Eso lo decide la investigación (ARQUITECTURA §11 ítem 0b; antecedente: `data/ml/replay/RECORRIDOS_NUEVOS_42.md`). El paquete nuevo lleva en el manifest la marca "sin reentrenar" para que el replay y la calidad por línea sepan qué tienen delante.

## Pruebas

Comportamiento observable. Sin change detectors: no se verifica qué función llama a cuál ni se compara contra una copia literal de la salida; se verifican propiedades de entradas y salidas.

**Export contra el checkpoint (job `red-modelo`, paquete sintético).**
- ONNX vs PyTorch ≤ 0,05 s sobre filas aleatorias; referencia numpy vs PyTorch ≤ 0,05 s (los dos del párrafo anterior).
- Sin `--reshape`, un recorrido cambiado respecto del checkpoint aborta; con `--reshape` se exporta, los pesos no cambian y el ONNX coincide con PyTorch sobre las tablas nuevas (los 3 tests de `test_export_reshape.py`).
- Los checkpoints existentes cargan igual con `red.modelo` (D1, iii): `forward` idéntico sobre filas fijas, en una corrida local en `prediccion colectivos` (no CI: los checkpoints pesan y no están en `bondi`).

**Validador.** Un paquete válido pasa. Cada uno de estos lo rompe y se rechaza nombrando la causa: un archivo con un byte cambiado; un archivo sin declarar; contrato N+1; `assignment` distinto; una línea habilitada que no está en el modelo; `stops_m` faltante con `stops_feature`; línea 200 o línea con letras; color no `#rrggbb`; `LABEL_LINE_MAP` con dos vigencias solapadas para un sufijo; `quality` baja sin `qualityNote`. **Recorridos de dibujo idénticos a los del modelo:** (a) un punto de un recorrido de dibujo movido 1 m; (b) un shape agregado en el dibujo; (c) una parada movida; (d) el caso de la 42 reproducido en sintético: dibujo con el recorrido nuevo, `cells` y `stops_m` del recorrido viejo. Los cuatro se rechazan; y el mismo paquete sin tocar pasa.

**Fixture de paridad en CI.** El job genera el fixture con el paquete sintético y verifica: (i) es determinista (misma `--seed`, mismos bytes); (ii) trae al menos un caso de cada categoría de la lista de `prediccion.md` ("Paridad") y de las tres nuevas (`snapshot_ts`, `ts_offset_s`, feriado); (iii) el ETA de cada caso coincide con `red.path_reference` evaluada de nuevo sobre la entrada del caso (la salida del fixture no es una copia sino una consecuencia de la entrada). Lo consume el job de paridad de `packages/core` (F3.2) como artefacto; en la publicación se corre además con el paquete real. Ningún JSON de fixture se versiona (hoy `proyectoconsola/test/fixtures/path_parity.json` pesa 35 MB).

**Publicación.** Publicar dos veces la misma versión falla la segunda sin modificar la primera; una publicación interrumpida a mitad no deja una versión visible; lo publicado, releído, pasa el validador y tiene los mismos hashes.

**F1.8.** Con un paquete sintético P1 (recorridos A) y recorridos B (un desvío: puntos cambiados en un ramal de una línea y una parada nueva), `rearmar` produce P2 tal que: (i) pasa el validador; (ii) `path_eta.onnx` tiene el sha256 de P1; (iii) `lines/<N>.json` difiere en la línea cambiada y es **idéntico byte a byte** en las demás; (iv) la versión y la marca de origen difieren y nombran a P1; (v) el ETA de la referencia sobre un coche situado en el tramo desviado difiere entre P1 y P2 y para una línea sin cambios es el mismo; (vi) el camino desde el paquete y el camino `--reshape` desde el checkpoint dan `lines/<N>.json` idénticos y ETA iguales; (vii) sin cambios en los recorridos no hay paquete nuevo; (viii) una línea del modelo sin recorridos en B que está habilitada hace fallar el validador.

## Mediciones que deja esta tarea

- Peso del paquete por parte. Hoy, medido sobre el manifest de `path_v4_l1_s1_r20261205` (2026-12-05): 129 líneas, 652 shapes, 87.904 celdas, **16.867.115 B** en total (con `path_v4_l1_s1_r20261126`: 646 shapes, 87.365 celdas, 16.751.511 B), de los cuales `path_eta.onnx` es 2.649.787 B y los 129 `lines/<N>.json` el resto (el mayor, `lines/57.json`, 851.433 B). Se reporta lo mismo para el paquete armado (incluye dibujo, paradas compartidas, catálogo, `LABEL_LINE_MAP`, calidad) y cuánto de eso baja la app por línea.
- Tiempo de armado, de validación y de publicación (CPU y reloj) en la PC y en el job de CI.
- **Medición del ETA en el servidor** (insumo de la "Decisión abierta" del ROADMAP y de F2.2): F1.6 entrega `red/paquete/medir_eta.py` y F1.7 la ejecuta con lotes reales; el protocolo completo (qué se calcula, sobre qué lotes, qué se reporta y cómo se decide) está en `red-recorrido.md`, "Mediciones". F1.6 aporta el paquete del export vigente validado y la referencia con `onnxruntime`.

## Fuera de alcance

- Entrenar, evaluar o decidir cuándo hace falta reentrenar (investigación); la calidad por línea como cálculo (la produce la investigación; acá solo se empaqueta).
- Mover `LABEL_LINE_MAP.json`, recorridos, `official_ref`, paradas compartidas y sus scripts de Node a `red/datos/` (F1.2, F1.3, en el corte); el armado solo los invoca.
- Activar o retirar versiones en el servidor, caché, servicio de identificación de recorrido (F2.1, F1.7).
- Portar el fixture al `core` en TS y el test de paridad (F3.2); el cliente de `packages/contratos`.
- Contratar el almacenamiento de objetos o el servidor (F2.2).
- Cualquier cambio del modelo, de sus entradas o de las reglas de asignación.

## Riesgos nuevos que encontré en el código

1. **El ETA del modelo sí depende del historial, de los otros coches.** `state_vector` recibe `tlb` (segundos desde que el coche anterior pasó por la parada) y `lbf`, que salen de `last_bus` con los pings de los otros coches de la línea (`predict_from_raw`: sin `others`, `tlb` = 3600 y `lbf` = falso). El ROADMAP dice que el ETA "no depende de la ventana de historial"; no es exacto (medido el 2026-11-23: `data/ml/replay/HISTORIAL_COCHE_ADELANTE.md`, 20 min de historial cambian el ETA anunciado en 0,7 % de las filas respecto de 15 min). Con el lote sin historial, el teléfono no puede calcular `tlb`/`lbf` para un punto cualquiera: o el lote trae un dato por candidato y parada, o el ETA se calcula en el servidor, o se cae al valor por defecto y cambia la predicción. Pesa en la decisión del ETA y en el contrato del lote (F1.4). El fixture de F1.6 toma `tlb` y `lbf` como entradas explícitas del caso.
2. **Tres implementaciones de la proyección sobre el recorrido** (`ShapeIndex`, `ShapeGeo`, `Shape.project`): D1 de `red-reglas.md` las consolida solo en parte; el test de coherencia entre `Shape.project` y `ShapeIndex.project` es la red de seguridad.
3. **El ONNX no contiene geometría**, así que "los recorridos del modelo" viven solo en `lines/<N>.json` (`cells`, `stops_m`) y en el checkpoint. El incidente de la 42 era posible porque nada comparaba las dos fuentes; la regla 8 del validador es el chequeo que faltaba, y por la misma razón F1.8 no necesita torch.
4. **`export_path_onnx.py` escribe `manifest.checkpoint.path` con la ruta local absoluta** y `reshaped_from.shapes_repo_commit` sin marca de árbol sucio: dos paquetes armados desde estados distintos podrían registrarse igual. Se corrige en esta tarea (arriba).
5. **El export vigente tiene dos variantes** (`path_v4_l1_s1_r20261126`, activa en `proyectoconsola`, y `path_v4_l1_s1_shapes20261126`, sin versionar, mismas 646 shapes y mismo tamaño): hay que fijar cuál es la fuente del paquete v0 antes de medir. (2026-12-05: el vigente pasa a ser `path_v4_l1_s1_r20261205`, commiteado en `prediccion colectivos`, 652 shapes; las dos variantes del 2026-11-26 quedan como anteriores.)
6. **Contradicción menor con `porte.md`:** manda el roadmap. `porte.md` manda `path_eta.py` a `red/paquete`; el roadmap no lo ubica y aquí se propone `red/python/red/modelo/` (D2).
