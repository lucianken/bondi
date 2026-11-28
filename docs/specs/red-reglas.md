# Spec: paquete Python `red` — reglas y referencia de inferencia (F1.5)

**Estado: aprobada (2026-11-27), con las recomendaciones de cada decisión, incluido el umbral de la "Decisión abierta" del ETA (D5 de `red-recorrido.md`).**

Parte: **red** (`red/python/`). Depende de F0.4 (`docs/porte.md`). Lo consumen F1.6 (armado del paquete), F1.7 (servicio de identificación de recorrido), F3.2 (paridad del `core`) y `prediccion colectivos` (por versión). Lectura previa: `ROADMAP.md` ("Relación con `prediccion colectivos`", "Transición", F1.5), `adr/0003-limites-y-paquete.md`, `porte.md` §2.1–2.2 y P1, P5, P6, P9. Contratos que se citan por nombre (los escribe F1.1/F1.4): `docs/contratos/paquete.md`, `lote.md`, `recorrido.md`, `modelo.md` (la inferencia del modelo, hoy `prediccion/INFERENCIA_PATH.md`).

## Objetivo

Que cada regla de producción (asignación de ping a recorrido, sentido, carga de recorridos y del `LABEL_LINE_MAP`, paradas por tramo, entradas del modelo, referencia numpy de la inferencia) exista **una sola vez**, en `red/python/red/`, y que `prediccion colectivos` la use importándola, sin copia. Es mover código que ya funciona; no se cambia ningún comportamiento.

### Criterio de terminado (verificable)

1. `pip install` de `red` desde un tag de `bondi` en el entorno Python 3.13 de `prediccion colectivos`, y todos los módulos movidos importan `red`; en `prediccion colectivos` no queda ningún `import prediccion.v2.geo_assign`, `prediccion.inference.path_reference`, `prediccion.models.stops`, `prediccion.models.geo`, `prediccion.pipeline.shapes_io` (parte del map), `prediccion.replay.pinned` ni la definición de `ShapeIndex` (`grep` sobre todo el árbol, `data/` y `experiments/` incluidos, da cero).
2. **Prueba de equivalencia** (sección "Pruebas", nivel 2) en verde: pipeline v2 y replay sobre un día fijo dan resultados idénticos con el código anterior y con `red` importado, **con el replay importando `red` y no `pinned/`**.
3. Tests de `red/python/tests` en verde en la CI de `bondi`: `ruff`, `vulture`, `tools/chequeo_imports.py` y `pytest`, sin depender de `data/ml/export/` ni de torch en el nivel base.
4. Los archivos movidos se borran de `prediccion colectivos` en un commit aparte, **después** de 1–3, y la ventana de mudanza se cierra (queda anotado en la tabla de estado del `ROADMAP.md` con fecha y commit, y se avisa en el `CLAUDE.md` de `prediccion colectivos`).
5. Cada dataset y cada corrida nuevos de `prediccion colectivos` registran la versión de `red` en su `meta` (ver "Versionado").

## Prerrequisitos de la ventana de mudanza

Antes de abrirla (ROADMAP, "Transición"; `porte.md` R8):

1. **El trabajo sin commitear de `prediccion colectivos` queda commiteado o descartado, por decisión del usuario.** Estado al 2026-11-27: modificados `ARQUITECTURA.md`, `CLAUDE.md`, `LABEL_LINE_MAP.json`, `experiments/prior_ramal_cabecera/INFORME.md`, `prediccion/replay/core.py`, `prediccion/replay/run.py`; sin versionar `prediccion/replay/prior_ramal.py`, `prediccion/tests/test_prior_ramal.py`, `data/ml/export/path_v4_l1_s1_shapes20261126/`, `data/ml/replay/prior/` y otras salidas de `data/ml/replay/` y `experiments/`. `replay/core.py` y `replay/run.py` son justamente los que se tocan en esta tarea (se repuntan de `pinned/` a `red`), así que no pueden quedar con cambios ajenos.
2. Un tag en `prediccion colectivos` (`pre-red`) sobre ese commit: es el "código anterior" contra el que se compara.
3. **El espejo de `LABEL_LINE_MAP.json` que lee el grabador de CuandoSubo de la NUC (`grabador_cuandosubo/config.py`) no se toca hasta el corte** (F1.2). Esta tarea no mueve ni borra `LABEL_LINE_MAP.json` ni `v2/shapes.py` (`DEFAULT_LABEL_MAP`); solo mueve las funciones que lo leen.
4. **Las rutas fijas a `proyectoconsola/data/line_shapes` pasan a argumento** en todo lo que se mueve (`load_shape_stops`, `load_shape_points`, `ShapeGeoStore`, `export_path_onnx.py`). En `red` ninguna función tiene un directorio de recorridos por defecto. En `prediccion colectivos` los llamadores siguen pasando la ruta actual (`v2/shapes.py: DEFAULT_LINE_SHAPES_DIR`, que no se mueve) hasta el corte, así que entrenamiento y export leen la misma fuente (el error de la 42 era leer fuentes distintas).
5. Los grabadores corriendo en la NUC no se tocan: no importan nada de lo que se mueve (a verificar con `grep` en `grabador/` y `grabador_cuandosubo/` antes de abrir; `grabador_cuandosubo/identity.py` es una copia aparte del loader del map y queda hasta F1.2).
6. Durante la ventana no se tocan, en `prediccion colectivos`, los archivos de la lista del ROADMAP (`geo_assign.py`, `path_reference.py`, `export_path_onnx.py`, `gen_path_parity_fixture.py`, `shapes_io.py`) más los que agrega `porte.md` (`models/stops.py`, `models/path_eta.py`, `models/geo.py`, `models/a3_eta.py`, `inference/path_onnx.py`, `pipeline/projector.py`, `v2/rows.py`, `replay/pinned/`). Se avisa en el `CLAUDE.md` de ese repo. Las corridas largas de la prueba usan `keep_awake.py` verificado y Python 3.13 con CUDA donde corresponda (memoria: corridas largas sin sleep).

## Qué se mueve, función por función

Todo se mueve **tal cual** (el `diff` entre el archivo viejo y el nuevo solo muestra imports, rutas y los extras indicados). Los nombres de módulo conservan el original para que esa verificación sea posible; ver Decisión D5.

Destino: `red/python/red/`.

| Origen en `prediccion colectivos` | Destino | Qué pasa |
|---|---|---|
| `prediccion/v2/geo_assign.py` (228 líneas, solo numpy) | `geo_assign.py` | Entero. Constantes (`TOL_M`, `MARGIN_M`, `HISTORY_WINDOW_S`, `MIN_NEAR_PINGS`, `MIN_FORWARD_FRAC`, `MIN_NET_FORWARD_M`, `STEP_MOVING_M`, `STEP_JUMP_M`, `HEADING_TOL_DEG`, `STOP_MAX_PERP_M`, `STOP_FALLBACK_PERP_M`, `MIN_COMPAT_FRAC`, `DIRECTION_RULE`, `REASON_NO_DIRECTION`, `REASON_INCOHERENT`, `M_PER_DEG_LAT`) y funciones (`manifest_params`, `compat_limit`, `compat_masks`, `project_all`, `compatible_shapes`, `angle_diff_deg`, `shape_heading`, `direction_from_geometry`, `forward_fraction`, `direction_from_history`). |
| `prediccion/inference/path_reference.py` (411 líneas) | `path_reference.py` | Entero: `Shape`, `Bundle`, `load_bundle`, `encode_time`, `state_vector`, `build_segments`, `run_network`, `eta_on_shape`, `eta_on_shapes`, `forward_fraction`, `_sense`, `user_shapes`, `snap_to_route`, `last_bus`, `predict_from_raw` y las constantes `STATE_FALLBACK_TLB_S`, `PROJECT_TIE_M`, `FALLBACK_M`. Cambios: (a) importa `red.geo_assign` y `red.stops`; (b) **adopta el superset de la copia fijada del replay** (`replay/pinned/path_reference.py`): parámetros `snapshot_ts` y `ts_offset_s` de `predict_from_raw` y la clave `eta0_s` del resultado, con defaults que dan salidas idénticas a la versión viva (`porte.md` R4); (c) el mensaje de `load_bundle` deja de nombrar `prediccion/v2/geo_assign.py`; (d) `onnxruntime` queda como import diferido dentro de `Bundle.session` (extra `referencia`, ver "Estructura"). Un `holiday` (feriado = domingo en el `dow`, como `encodeTime(ts, holidays)` de `core.js`) entra como parámetro opcional con default que no cambia nada; nombre y forma a fijar en F3.2 (a verificar contra `core.js`). |
| `prediccion/models/stops.py` (66 líneas) | `stops.py` | Entero: `STOP_DECIMALS`, `STOP_NEXT_CAP_M`, `project_stops`, `load_shape_stops`, `stop_features_np`. `load_shape_stops(lines, shapes_dir)` pasa a requerir `shapes_dir` (sin `DEFAULT_LINE_SHAPES_DIR`). `project_stops` usa `red.geometria.ShapeIndex` (D1). |
| `prediccion/pipeline/projector.py`: `ShapeIndex`, `haversine_m`, `polyline_length_m` | `geometria.py` | **Parte** (D1, P1). Se mueve la clase `ShapeIndex` completa, con su modo `fast` (KD-tree, `scipy` solo en `_build_tree`, import diferido; extra `proyeccion`), más `haversine_m` y `polyline_length_m`. Se queda en `projector.py`, que importa `ShapeIndex` de `red`: `project_to_shape`, `project_trip`, `best_shape_for_trip`, `MAX_PERP_ERROR_M`, `MIN_FORWARD_FRAC`, `_forward_fraction` (ya delega en `geo_assign.forward_fraction`). |
| `prediccion/models/geo.py`: `ShapeGeo` | `geometria.py` | **Parte** (D1). `ShapeGeo` pasa a `red` (lo necesitan `shape_cell_midpoints` y el export). `ShapeGeoStore` y `geo_coords` (A3, `eta_dataset.py`) se quedan; `ShapeGeoStore` sigue leyendo `DEFAULT_LINE_SHAPES_DIR` desde `prediccion`. |
| `prediccion/pipeline/shapes_io.py`: `load_label_line_data`, `resolve_label_line_index`, `resolve_label_line_map`, `load_label_line_map` | `label_map.py` | **Parte.** Solo las cuatro del map. Se quedan (A3, `data/line_shapes.json`): `load_shapes`, `get_shape_points`, `build_label_line_map`, `DEFAULT_SHAPES_PATH`. El nombre `label_map.py` es nuevo porque `shapes_io` deja de describir lo que queda (D5). |
| `prediccion/v2/rows.py`: `encode_time_np` (más `_BA_OFFSET_S`) | `tiempo.py` | **Parte.** Solo la función y su constante (la constante se usa también en `trip_rows`: queda importada de `red` o duplicada como literal 3 * 3600; a verificar). El resto de `rows.py` importa `pipeline/features.py` y `v2/pairs.py` y se queda. Test nuevo: `encode_time_np` y `path_reference.encode_time` dan lo mismo para el mismo `ts` (hoy son dos implementaciones). |

Se mueven con ellas sus tests de comportamiento (porte.md, sección 2): `test_geo_assign.py` (partido: los de primitivas de compatibilidad, sentido por historial y geometría y máscaras, más el rechazo de un export con otros parámetros de asignación; los de `geometry_for_trip` se quedan porque usan `v2/day.py`; `porte.md` cuenta 24 en total y 4 de `geometry_for_trip`, a verificar al partir el archivo), `test_shapes_io.py` (6, enteros) y la parte numpy de `test_stops_feature.py` (conteo por tramo, límite, tope, `project_stops`). Los que usan torch, el modelo o el export (resto de `test_stops_feature.py`, `test_path_export.py`, `test_path_eta.py`, `test_export_reshape.py`) son de F1.6.

**Fuera de esta tarea (F1.6):** `models/path_eta.py` (definición), `a3_eta.py` (`TimeEncoder`, `CityGridEncoder`), `v2/traffic/feature.py`, `inference/path_onnx.py`, `export_path_onnx.py`, `gen_path_parity_fixture.py`. Como `path_eta.py`, `path_onnx.py` y `export_path_onnx.py` importan `models.stops` y `models.geo`, en esta tarea esos tres archivos solo cambian sus imports a `red`.

## Qué queda en `prediccion colectivos` importando `red` (nunca copiado)

- `prediccion/v2/day.py`, `v2/build.py`, `scripts/run_v2c.py`, `pipeline/projector.py` importan `red.geo_assign` (`compat_masks`, `MIN_COMPAT_FRAC`, `TOL_M`, `manifest_params`, `forward_fraction`) y `red.label_map`.
- `models/path_eta.py`, `train_path.py`, `v2/stop_targets.py`, `scripts/run_stop_targets.py` importan `red.stops`; `path_eta.py` importa `red.geometria.ShapeGeo`.
- `v2/rows.py` importa `red.tiempo.encode_time_np`.
- **El replay** (`replay/core.py`, `run.py`, `app_servicio.py`, `consistencia.py`, `consistencia_verdad.py`, `cuandosubo_cmp.py`, `historial_ca.py` y `tests/test_replay.py`) importa `red.path_reference` y `red.geo_assign` en vez de `prediccion.replay.pinned`. Cuidado: `replay/core.py: memoized()` **reemplaza en tiempo de ejecución** `Shape.project`, `_sense`, `eta_on_shapes` y `last_bus` de `path_reference` y `direction_from_geometry` de `geo_assign` por versiones con caché. Esos cinco nombres (incluido el privado `_sense`) y la forma en que `path_reference` los llama (por atributo del módulo) son parte de lo que `red` tiene que preservar; si se renombran, `memoized()` falla con `AttributeError` al entrar (fallo ruidoso, no silencioso). Queda anotado en el docstring de `red.path_reference` y se verifica con la prueba de equivalencia.
- Tests de `prediccion colectivos` que importan lo movido (`test_path_export.py`, `test_stops_feature.py`, `test_replay.py`, `test_v2_pairs.py`) importan `red`.
- Scripts de análisis en `data/` y `experiments/` (unos 25 archivos importan `pipeline.shapes_io` y `pipeline.projector`; cifras al 2026-11-27 con `grep`): **reescritura mecánica de imports**, sin shims de reexportación (D7). Se verifica con `python -m compileall` y un `grep` de cero ocurrencias de los módulos viejos.

## Estructura de `red/python` y dependencias

- `pyproject.toml`: `dependencies = ["numpy"]` (versión mínima: la del entorno de `prediccion colectivos`; a verificar). Extras: `referencia` = `onnxruntime` (corre la red en `Bundle.session`; versión a verificar contra el export vigente y contra `onnxruntime-web` 1.24.3 de F4.3, solo para el ONNX, no para Python); `proyeccion` = `scipy` (modo `fast` de `ShapeIndex`); `modelo` = `torch`, `onnx` (F1.6). El servicio de identificación de recorrido (F1.7) instala `red` sin extras: solo numpy.
- `tools/chequeo_imports.py` hoy solo acepta las dependencias de `[project].dependencies`; con extras fallaría en cada `import onnxruntime` o `import scipy` diferido. **Cambio chico en esta tarea:** que acepte también `[project.optional-dependencies]` salvo `dev`, con test de la herramienta que cubra ese caso.
- `vulture` (`min_confidence = 60`, paths `red`, `tools`, `tests`) marcaría como muertas funciones públicas que solo usa la investigación (p. ej. `compat_masks`, `project_all`, `eta_on_shape`, el envoltorio `forward_fraction` de `path_reference`). La regla del repo es que lo que no se usa se borra, así que: cada función pública de `red` tiene un test de comportamiento que la ejerce (con eso `vulture` no la marca, porque `tests` está en sus paths); la que ni siquiera tiene qué probar se revisa si se mueve o se deja afuera (a verificar caso por caso con `grep` en `prediccion colectivos`: el envoltorio `path_reference.forward_fraction` es candidato a no moverse si nadie lo usa).
- `red` no importa de `prediccion colectivos` (ya lo verifica `chequeo_imports`).

## Versionado e instalación

- Versión de `red` = `version` de `pyproject.toml` (hoy `0.0.0`), subida a mano cuando una regla cambia (decisión de desarrollo, no renovación periódica; ADR 0003). Tag en `bondi`: `red-vX.Y.Z`. La CI verifica que el tag coincida con `pyproject.toml`. El primer tag es `red-v0.1.0`, el de la mudanza.
- `red/__init__.py` expone la versión instalada (a nombrar en la implementación). `prediccion colectivos` la escribe en el `meta` de cada dataset (`v2/day.py: update_manifest`, a verificar) y de cada corrida del replay (a verificar dónde se arma el `meta` y si el replay escribe alguno: sus salidas son parquets `veh`/`inst`; si no hay `meta`, se agrega un `meta.json` por corrida).
- Instalación (D6): sin tokens que venzan. Recomendado: `pip install "red @ git+ssh://git@github.com/lucianken/bondi.git@red-v0.1.0#subdirectory=red/python"` con la clave SSH de la PC (a verificar que exista y tenga acceso al repo privado); alternativa para iterar: `pip install -e` desde el clon local de `bondi` parado en el tag, con un chequeo que compare `git describe` con la versión registrada.

## Decisiones que necesitan al usuario

| # | Decisión | Recomendación |
|---|---|---|
| D1 (P1) | `ShapeIndex` (`pipeline/projector.py`) y `ShapeGeo` (`models/geo.py`): ¿viven en `red` y el entrenamiento los importa de ahí? Hoy el cálculo de distancias a lo largo del recorrido existe tres veces (`ShapeIndex`, `ShapeGeo`, `Shape.project` de `path_reference`) y el export proyecta las paradas con `ShapeIndex`. | **Sí, mover `ShapeIndex` (con `fast`), `haversine_m`, `polyline_length_m` y `ShapeGeo` a `red.geometria`; `projector.py` y `eta_dataset.py` los importan de `red`.** Costo: el entrenamiento depende de `red` para proyectar; es el mismo costo que ya aceptamos para asignar. `Shape` de `path_reference` no se toca; se agrega un test de que `Shape.project` y `ShapeIndex.project` dan los mismos metros sobre recorridos sintéticos (hoy lo garantiza solo el comentario "misma fórmula"). |
| D2 (P9) | `prediccion/replay/pinned/` (copias fijadas de `geo_assign.py` y `path_reference.py`; la de `path_reference` ya difiere de la viva) y los cambios sin commitear de `replay/core.py` / `replay/run.py`. | **El replay importa `red@tag` y `pinned/` se borra después de la prueba de equivalencia.** El "pin" pasa a ser el tag de `red` registrado en el `meta` de cada corrida; la vara de producto sigue siendo comparable entre corridas porque cada una dice con qué versión corrió. Antes: commitear (o descartar, a decisión del usuario) el trabajo del replay (prerrequisito 1). |
| D3 (P6) | `prediccion/label_map/` (`scan_suffix_changes.py` lee `Z:\grabaciones`; `apply_scan_results.py` escribe en `../proyectoconsola` y lee `ROUTE_AGENCY_MAP` de CuandoSubo). | **No se tocan en F1.5.** Se resuelven en F1.2 (corte): se quedan en `prediccion colectivos` leyendo del grabador, con la ruta de salida por parámetro apuntando a `red/datos/`, y sin CuandoSubo. Mudarlos ahora no ayuda a ninguna regla y rompería el espejo antes del corte. |
| D4 (P5) | Dependencias de `path_eta.py` hacia el A3 y el tránsito. Es de F1.6; se decide acá porque `red.stops` y `red.geometria` ya no pueden volver a `prediccion`. | Ver `red-paquete.md`, D1. |
| D5 | Nombres de módulos en `red`. | **Conservar `geo_assign.py`, `path_reference.py`, `stops.py`** (el diff de "mover tal cual" queda verificable) y nombres nuevos solo para lo que se parte (`label_map.py`, `tiempo.py`, `geometria.py`). |
| D6 | Cómo instala `prediccion colectivos` el tag de un repo privado sin tokens que venzan. | `git+ssh` con la clave SSH de la PC; sin `GITHUB_TOKEN` guardado. Si no hay clave, instalación editable desde el clon local. |
| D7 | Qué hacer con los ~25 scripts de `data/` y `experiments/` que importan módulos movidos. | **Reescribir imports mecánicamente**, sin módulos de compatibilidad (un shim es una copia disfrazada y es justo la deuda que ADR 0003 evita). Los que ya no corren no se arreglan a mano: si `compileall` los pasa, alcanza. |
| D8 | Dependencias de `red`: numpy base y el resto como extras. | Como arriba. Así el contenedor del servicio de identificación de recorrido no instala torch ni onnxruntime. |

## Pruebas

Comportamiento observable; sin tests que verifiquen qué método llama a cuál ni comparen contra una copia literal del código.

**Nivel 1 — CI de `bondi` (`red/python/tests`, sin datos ni torch).**
- Los tests movidos (arriba), que ya prueban comportamiento: compatibilidad (calle paralela a 100 m no es compatible; margen; ruido de GPS de 10 m), sentido por historial (`trailing_run`: ida y vuelta por la misma calle, coche que retrocede es incoherente, un solo ping no alcanza, historial viejo no cuenta, pings como dict o tupla), sentido por geometría (calle de un solo sentido, tronco compartido, recorridos cruzados), máscaras vectorizadas iguales a la versión por ping, vigencias del map (v2 union, `on_date`, sufijo reasignado, v1 rechazado), paradas por tramo.
- Referencia de inferencia sin depender de `data/ml/export/`: un `Bundle` sintético chico (recorrido de 2–3 ramales, 2 líneas) armado en el test, con un ONNX diminuto. Dos caminos, a decidir en la implementación según el costo de CI: (a) un `.onnx` de pocos KB versionado, generado por un script de F1.6 y verificado en el job con torch contra su generador; (b) correr los tests de la referencia solo en el job con torch, donde el bundle se genera en una fixture de sesión. Recomendado (b) y que lo que no necesita la red (`user_shapes`, `snap_to_route`, `last_bus`, `build_segments`, `state_vector`, `encode_time`) corra en el job base. Los casos de la `predict_from_raw` que hoy cubren `test_path_export.py` y `gen_path_parity_fixture.py` (azar, historial, llegando, pasado, cabecera, fuera de recorrido, línea fuera del modelo, sin historial, provisionales) se reescriben sobre ese bundle sintético en F1.6.
- `encode_time` vs `encode_time_np`; `Shape.project` vs `ShapeIndex.project` (D1); superset del replay: con `snapshot_ts=None` y `ts_offset_s=0` la salida es la de siempre, y con valores, `eta_s` descuenta `ts_offset_s` y `eta0_s` no.
- `chequeo_imports` con extras (herramienta).

**Nivel 2 — equivalencia de la mudanza (local, una vez, antes de borrar; no es CI porque necesita las grabaciones de la NUC).** Script en `prediccion colectivos/experiments/mudanza_red/` (no en `red`, que no importa de ahí), con `keep_awake.py` verificado.
- **Día fijo:** 2026-09-15 (está en `DEFAULT_DAYS` del replay; a verificar que el `.ndjson.gz` existe en `//192.168.0.18/buffer/grabaciones/`), líneas 26, 39, 42 y 168 (de `DEFAULT_LINES`; la 42 por ser la de los recorridos del Trambus). Modelo: el export vigente (`path_v4_l1_s1_r20261126`; a verificar que es el mismo en `proyectoconsola/public/models/` y en `data/ml/export/`), recorridos de `proyectoconsola/data/line_shapes`.
- **Antes** (tag `pre-red`) y **después** (con `red` importado y `pinned/` ya no usado por el replay), mismas corridas:
  1. **Pipeline v2** con `python -m prediccion.v2.build --days 2026-09-15 --lines 26,39,42,168 --segmentation geo2 --assign geo3 ...` (geo3 es el que ejerce `compat_masks`), y también `--assign legacy`. Los parquets de salida y `assign_params` del manifest son idénticos (`assert_frame_equal(check_exact=True)`).
  2. **Replay** con `python -m prediccion.replay.run --model <export vigente> --days 2026-09-15 --lines 26,39,42,168 --variants base,sentido,ramal` (más una variante `prior_*` si `prior_ramal.py` quedó commiteado), un `--out` por lado. `*.veh.parquet` y `*.inst.parquet` idénticos, sin tolerancia (mismo onnxruntime, misma máquina, mismos hilos). Si algo difiere en el último decimal se investiga la causa, no se relaja la tolerancia.
  3. **Fixture de paridad:** `gen_path_parity_fixture.py` (viejo) y el de F1.6 (nuevo) con la misma `--seed` y el mismo export dan el mismo JSON en todos los casos que existían; los casos que agrega el superset (R4) se cuentan aparte.
  4. **Suite de tests de `prediccion colectivos`:** mismos tests en verde que antes, salvo los movidos; ningún test nuevo salteado por falta de `red`.
- El resultado (conteos, hashes de los parquets) queda en el informe de cierre de la tarea y en `docs/historial.md`.

## Mediciones que deja esta tarea

- Cantidad de módulos y de importadores repuntados (los ~25 de `data/` y `experiments/` y los de `prediccion/`), y de funciones públicas de `red` sin test (debe ser cero).
- Tiempo de las corridas del nivel 2 antes y después (el replay con `memoized()` debe seguir igual de rápido: es la señal de que los reemplazos en tiempo de ejecución siguen funcionando, no una prueba de comportamiento).

## Fuera de alcance

- `path_eta.py`, `a3_eta.py`, tránsito, `path_onnx.py`, export y fixture (F1.6); `recorrido_coche` y la separación de `predict_from_raw` (F1.7); cualquier cambio de regla, de umbral o de calidad.
- Mover `LABEL_LINE_MAP.json`, `pending_label_work.json` o los recorridos a `red/datos/` (F1.2, F1.3, en el corte); borrar el espejo; `grabador_cuandosubo/`.
- `prediccion/label_map/` (D3), `v2/shapes.py`, `replay/` más allá de repuntar imports, entrenamiento, evaluación.
- `docs/contratos/modelo.md` (la inferencia del modelo, desde `INFERENCIA_PATH.md`): lo escribe F1.1/F1.4; esta tarea solo cita sus parámetros (`manifest.assignment`).

## Riesgos nuevos que encontré en el código

1. **Reemplazos en tiempo de ejecución del replay** (`memoized()`): atan al replay a nombres internos de `red` (`_sense`, `Shape.project`, `eta_on_shapes`, `last_bus`, `direction_from_geometry`). Se cubren con la prueba de equivalencia; F1.7 tiene que preservar cómo se llaman al partir `predict_from_raw`.
2. **Ni el replay ni el pipeline registran hoy con qué versión de la regla corrieron** (a verificar; el manifest del pipeline sí guarda `assign_params`, los parámetros pero no la versión del código). El registro de la versión de `red` en cada `meta` es parte de esta tarea porque sin él no hay forma de saber qué regla produjo una corrida vieja.
3. **El export vigente no está commiteado** (`data/ml/export/path_v4_l1_s1_shapes20261126/` sin versionar) y `path_v4_l1_s1_r20261126` es el que activa `proyectoconsola`: la prueba necesita saber cuál es el que se usa. A verificar al abrir la ventana.
