# Spec: servicio de identificación de recorrido v0 (F1.7)

**Estado: aprobada (2026-11-27), con las recomendaciones de cada decisión, incluido el umbral de la "Decisión abierta" del ETA (D5 de `red-recorrido.md`).**

Parte: **red / backend** (`red/recorrido/`, contenedor; la lógica importable en `red/python/red/`). Depende de F1.4 (contrato `docs/contratos/recorrido.md`: forma del campo, endpoint interno, tiempo máximo de respuesta, versión) y de F1.5 (`red-reglas.md`). Lo consume F2.1 (el caché). Comparte con F1.6 (`red-paquete.md`) el paquete sintético de pruebas y la medición del ETA. Lectura previa: `ROADMAP.md` (Contratos 3; "Decisión abierta: ETA en el teléfono o en el servidor"; F1.7), `adr/0006-identificacion-de-recorrido.md`, `specs/prediccion.md` ("Reglas que hoy aplica la app y pasan al servicio de identificación de recorrido"), `specs/avance-rumbo.md`. Contratos citados por nombre (los escribe otra tarea): `docs/contratos/recorrido.md`, `lote.md`, `paquete.md`.

## Objetivo

Un contenedor que, por cada lote, devuelve el `recorrido` de cada coche con **la asignación vigente tal cual** (`geo_assign.py` y `trailing_run`), de modo que el producto arranca con la calidad actual (sin el parche de CuandoSubo, ADR 0006). Las mejoras (prior de ramal, asignación probabilística) son versiones siguientes del mismo servicio. Además deja medido cuánto cuesta (CPU y memoria por lote) y cuánto costaría calcular también los ETA en el servidor: esa medición decide la "Decisión abierta" del roadmap y el tamaño del servidor (F2.2).

### Criterio de terminado (verificable)

1. La imagen del contenedor construye y arranca con un paquete; responde un lote con el `recorrido` de cada coche según `docs/contratos/recorrido.md`, y una consulta de salud.
2. **Equivalencia con la asignación actual:** sobre el día fijo de F1.5 (2026-09-15; líneas 26, 39, 42, 168), el replay con el servicio da **los mismos candidatos y los mismos grupos** que `predict_from_raw` de `red` (la lógica que hoy corre en la app), en todos los instantes del replay (sección "Pruebas").
3. Cada regla de `prediccion.md` (1 a 10) tiene al menos un test que la ejerce a través del servicio.
4. El tiempo de respuesta de un lote del tamaño de toda la flota cumple el máximo fijado en `recorrido.md` (a verificar el valor al cerrar F1.4), en la imagen corriendo con el límite de CPU que se mida (ver "Mediciones").
5. Las mediciones de la sección "Mediciones" están hechas, con la tabla de resultados en `docs/historial.md` y la decisión de la "Decisión abierta" del ETA propuesta al usuario con esos números.
6. `red/recorrido/` solo importa `red` y la biblioteca HTTP elegida (lo verifica `chequeo_imports`); el contenedor corre sin credenciales y sin salida a internet (prueba con la red desconectada).

## Prerrequisitos

- F1.5 cerrada (`red.geo_assign`, `red.path_reference`, `red.stops`, `red.geometria`, `red.label_map`) y `recorrido.md` aprobado (F1.4). Sin esa forma no se puede fijar el endpoint.
- Un paquete válido de F1.6 (el sintético para las pruebas, el del export vigente para medir). Sin F1.6 se puede desarrollar contra el paquete sintético.
- **La separación de `predict_from_raw` en dos mitades** (abajo) es lo primero de esta tarea: también la necesita F1.6 para que el fixture parta del `recorrido` y F3.2 para su paridad.
- Si algo corre en VMagente (la medición lo hace una vez, porque es donde correrá el backend mientras se construye): antes de tocarla, leer sus reglas con `ssh vmagente cat ~/CLAUDE.md` y anotar ahí los cambios (regla global del usuario). Cualquier contenedor o proceso que resuelva nombres usa solo el Pi-hole `192.168.0.18` y el router `192.168.0.1`, en ese orden; nunca DNS públicos, ni como respaldo.

## Qué se escribe nuevo

La asignación ya existe y se mueve en F1.5; lo nuevo es partir `predict_from_raw`, agregar los dos derivados y envolver todo en un servicio. Todos los nombres de funciones son propuestos (se fijan al implementar).

| Qué | Dónde | Detalle |
|---|---|---|
| **`recorrido_coche`**: la mitad de `predict_from_raw` que depende solo del coche | `red.path_reference` (o `red.recorrido`; a decidir al partir) | Entrada: línea, último ping, historial propio. Salida: shapes compatibles con su `d_m` (la proyección, hoy el tercer elemento de `G.compatible_shapes`), sentido por shape (conocido por historial o por geometría, o sin confirmar), shapes descartados con motivo (`coche_fuera_del_recorrido`, `sentido_incoherente`, `sin_sentido`). Es el bloque de `predict_from_raw` hasta el armado de `cands`/`compat`/`p_cands`/`p_compat` previo a mirar al usuario. |
| **`desde_recorrido`**: la mitad que depende del punto del usuario | `red.path_reference` | Entrada: ese resultado + usuario (punto o parada), `now_ts`, `snapshot_ts`, `ts_offset_s`, `tlb`/`lbf` del coche de adelante. Hace `user_shapes`, "ya pasó", "llegando", grupos `seguro`/`puede_venir`/`provisional`, ETA. `predict_from_raw` pasa a ser `desde_recorrido(recorrido_coche(...))`. Es la referencia que usa el fixture de F1.6 y la paridad de F3.2 ("dado el `recorrido`", `porte.md` R9). **Garantía:** la salida de `predict_from_raw` no cambia (prueba de equivalencia de F1.5 vuelta a correr sobre el mismo día). `memoized()` del replay sigue funcionando: `Shape.project`, `_sense`, `eta_on_shapes`, `last_bus` y `direction_from_geometry` se siguen llamando por atributo del módulo (`red-reglas.md`, riesgo 1). |
| **Candidatos del servicio** | nuevo, en `red` | Convierte el resultado de `recorrido_coche` en `recorrido.candidatos = [{shape_id, p, sentido, d_m}]`. `sentido`: hacia adelante (sentido conocido por historial o geometría) o sin confirmar (provisional). `p` = 1/n entre los de sentido conocido; para los sin confirmar, el reparto (1/n entre ellos) y su marca lo fija `recorrido.md`. Un coche sin ningún candidato no lleva `recorrido`. |
| **Rumbo del coche** | `red.rumbo` | Port a Python de `public/rumbo.js` (`bearingDeg`, `distM`, `MIN_MOVE_M` = 25, `MAX_SPEED_MS` = 25, ventana de 20 min) con los casos de `test/backend/rumbo.test.js`. Regla (`avance-rumbo.md`): rumbo de la última traslación ≥ 25 m entre dos posiciones del historial, ignorando saltos > 25 m/s; detenido, conserva el último de la ventana; sin traslación, no hay rumbo. Nombre y unidad del campo: `lote.md`/F1.4. |
| **Velocidad observada sobre el recorrido** | `red` | Entre los dos últimos pings proyectados al shape del candidato, con el ping de ≤ 3 min (`avance-rumbo.md`, "Largo"). Código nuevo (hoy no existe en Python). Si hace falta una por candidato, es parte de la definición del campo en `lote.md`/F1.4; por ahora una sola por coche, sobre el candidato de mayor `p`. |
| **Servicio HTTP** | `red/recorrido/` | Endpoints (nombres a fijar en `recorrido.md`): procesar lote; cargar paquete por versión; salud. Sin estado entre lotes: todo lo que necesita (historial de cada coche y de la flota) viene en el pedido (ADR 0006); un reinicio no pierde nada, salvo los paquetes cargados, que el caché vuelve a pedir. Biblioteca HTTP: la más chica que alcance (a elegir al implementar; no puede traer dependencias con `torch`). |
| **Carga de paquetes** | `red/recorrido/` | Mantiene en memoria la versión activa y la propuesta. Cargar una versión es leer su manifest y sus `lines/<N>.json`, verificar `manifest.assignment` == `red.geo_assign.manifest_params()` y los hashes, y no tocar la activa si algo falla. Cada pedido nombra el `paquete` con que calcular (`lote.md`); si no está cargado, responde un error distinguible y el caché publica el lote sin `recorrido`. **No carga el ONNX:** `load_bundle` solo abre `onnxruntime` al pedir `Bundle.session`, así que el servicio v0 corre con numpy y sin `onnxruntime` ni torch. |
| **Imagen** | `red/recorrido/Dockerfile` | Python 3.13, solo `red` sin extras. Usuario sin privilegios, sin puertos publicados al host (solo la red interna del Compose), sin credenciales en el entorno. Tamaño de la imagen y tiempo de arranque se registran. |

## Reglas que reproduce, una por una

Fuente: `prediccion.md` ("Reglas que hoy aplica la app y pasan al servicio de identificación de recorrido"). Cada una ya está implementada en `red` (F1.5); el servicio no las reescribe.

1. Shapes compatibles (`compatible_shapes`: perpendicular ≤ `tol_m` = 45 y ≤ mínima de la línea + `margin_m` = 20); ninguno → descartado `coche_fuera_del_recorrido`. → `recorrido_coche`.
2. Sentido por geometría (`direction_from_geometry`). 3. Sentido por historial (`direction_from_history`, `trailing_run`, ventana `history_window_s` = 900 s). 4. Resultado por shape. 5. Provisionales. → `recorrido_coche`.
6. Motivos de descarte que decide el servicio: `sin_sentido`, `sentido_incoherente`, `coche_fuera_del_recorrido`; los otros cuatro (`no_sirve_parada`, `paralela`, `usuario_fuera_del_recorrido`, `ya_paso`) son de `desde_recorrido`, en el teléfono.
7. Sin ramal por CuandoSubo: el servicio no recibe ni usa `csRamal`.
8. `d_m` = metros de la proyección del ping sobre el shape desde el inicio. 9. `p` = 1/n.
10. Sin `ts` o ping más viejo que `maxPingAgeS` (en el paquete; hoy 600 s en `public/config/prediccion.json`): sin `recorrido`. Edad respecto de la hora del lote (`snapshotTs`/`serverTime`; cuál, lo fija `recorrido.md`).

Además, una línea que no está en el modelo del paquete no lleva `recorrido` (sin predicción).

## Decisiones que necesitan al usuario

| # | Decisión | Recomendación |
|---|---|---|
| D1 | Dónde se parte `predict_from_raw`: en F1.5 (mover "tal cual" y partir después) o aquí. | **Aquí**, con la prueba de F1.5 vuelta a correr sobre el mismo día: F1.5 queda como una mudanza pura, verificable por `diff`. Consecuencia: F1.6 (fixture "dado el recorrido") y F3.2 esperan esa función; hasta entonces el fixture usa `predict_from_raw` como hoy (`red-paquete.md`). |
| D2 | Los dos derivados del lote (rumbo, velocidad observada) no figuran en el texto de F1.7 del roadmap, pero `lote.md` y las specs de `avance-rumbo.md` y `prediccion.md` los ponen en el servidor. | **Entran en esta tarea** (rumbo es un port con test existente; velocidad observada es código nuevo chico). Si se prefiere, el rumbo y la velocidad los calcula el caché (F2.1) con el mismo historial; en ese caso hay que decir dónde viven las reglas, porque "cada regla una sola vez, en `red/`". |
| D3 | Qué `p` llevan los candidatos de sentido sin confirmar. | 1/n entre ellos y marcados `sin_confirmar` (la app los muestra como "Sentido sin confirmar"); lo cierra `recorrido.md`. |
| D4 | `tlb`/`lbf` (coche de adelante) y el diseño del ETA. Ver riesgo 1 y la medición. | No decidir ahora; la medición de abajo lo informa. Mientras tanto, `recorrido.md` no agrega campos de coche de adelante (el roadmap: "campo a definir en F1.4 si no alcanza con el último ping y `d_m`"; no alcanza para el ETA en el teléfono). |
| D5 | Umbral de la "Decisión abierta" del ETA (cuánta CPU del servidor es aceptable). | **Fijarlo antes de medir** para no ajustarlo al resultado. **Aprobado por el usuario (2026-11-27), antes de medir:** que el ETA de todas las líneas por lote, en el p95 y en un solo núcleo, ocupe como máximo la mitad del tiempo entre lotes (30 s de CPU por cada lote de 60 s), dejando el resto para caché e identificación de recorrido. El número es una propuesta, no un dato medido. |

## Pruebas

Comportamiento observable; sin change detectors (no se verifica qué función llama a cuál ni se compara contra una copia del código o de la salida).

**Equivalencia con la asignación actual (replay de un día).**
- Insumo: el día fijo de F1.5 (2026-09-15; líneas 26, 39, 42 y 168; a verificar que está en la NUC), el export vigente, los recorridos de `proyectoconsola`, con `keep_awake.py` verificado y Python 3.13.
- Para cada instante del replay (`instants_for_day`, de 6 a 23 h cada 10 min) se arma el lote como lo armará el caché: último ping de cada coche e historial de 20 min de cada uno y de toda la flota de la línea. La referencia es `predict_from_raw` (de `red`, lo que hoy corre en la app) con el mismo historial; la ventana de los otros coches para el coche de adelante se fija en 20 min en las dos (el replay por defecto usa 15; `HISTORIAL_COCHE_ADELANTE.md` mide la diferencia en 0,7 % de las filas, así que si no se fija da falsos desacuerdos).
- **Nivel coche:** para cada coche y cada instante, los candidatos con sentido conocido del servicio son exactamente los shapes de `compatible` de la referencia (sin importar si sirven el punto), los sin confirmar son `provisional` cuando `compatible` está vacío, y `d_m` coincide con el `d_p` de la referencia en los candidatos que la referencia calculó. Los descartados con motivo coinciden en los tres motivos del servicio.
- **Nivel grupo:** `desde_recorrido` aplicado al `recorrido` que devolvió el servicio (por HTTP, con la ida y vuelta de JSON) da, para cada (parada, instante) del replay, el mismo `group`, `sense`, `compatible`, `depends_on` y shapes candidatos que la referencia, y el ETA dentro de 0,5 s (la tolerancia de la paridad con el JS; se reporta la diferencia máxima observada; si `recorrido.md` define un redondeo de `d_m`, esa diferencia sale de ahí).
- **Replay completo:** una corrida del replay (`--variants base`) con `recorrido` obtenido del servicio en vez de calculado en proceso, contra la corrida de referencia de F1.5: `inst.parquet` y `veh.parquet` idénticos si `d_m` viaja sin redondeo, o dentro de la tolerancia anterior. El adaptador vive en `prediccion colectivos/experiments/servicio_recorrido/` (no en `red`).

**Reglas por el servicio (tests de unidad sobre lotes armados a mano, paquete sintético).** Calle paralela a 100 m: sin candidato; ruido de GPS de 10 m: compatible; ida y vuelta por la misma calle: con historial, sentido por historial; sin historial o coche quieto: sin confirmar; coche que retrocede: `sentido_incoherente`, sin candidato; un solo shape compatible: `p` = 1; tres ramales compatibles sin sentido por geometría pero con historial: `p` = 1/3 cada uno; línea fuera del modelo, coche sin `ts`, ping más viejo que `maxPingAgeS`: sin `recorrido`; `trailing_run` con la racha de pings finales (los casos de `test_geo_assign.py` movidos). Rumbo: los casos de `rumbo.test.js` (traslación ≥ 25 m, salto > 25 m/s ignorado, detenido conserva el último, sin traslación no hay rumbo).

**Paquetes.** Con dos paquetes sintéticos A y B (un coche compatible con un shape que solo existe en A), un lote que nombra A da candidato y uno que nombra B no; cargar un paquete con `assignment` distinto o hash roto es rechazado sin tocar el activo; un lote que nombra un paquete no cargado da el error distinguible.

**Robustez y límites.** Reiniciar el servicio y repetir un lote da el mismo `recorrido` (sin estado interno). Sin salida a la red el servicio funciona. El contenedor no corre como root ni trae variables de credenciales. Un lote del tamaño de toda la flota responde dentro del máximo de `recorrido.md` (corre en el job de publicación, no en cada commit, para no volverlo intermitente por la velocidad del runner; falla mostrando el tiempo medido).

## Mediciones que deja esta tarea

Dos mediciones, con el mismo protocolo de insumos. Todo se reporta con el modelo de CPU, núcleos y memoria de la máquina, y se repite dentro del contenedor con 1 vCPU de límite (el servidor candidato de F2.2, Hostinger KVM 2, tiene una cantidad de vCPU y RAM **a verificar** antes de interpretar los números). Los resultados quedan en `docs/historial.md` con fecha, la versión de `red`, el paquete, y los días y ventanas usados.

### Insumo común: lotes reales

- Grabaciones de la NUC (formato en `.claude/skills/grabador_nuc.md`, a verificar) de dos días: un día hábil (2026-09-15) y uno de fin de semana (2026-09-19 o 2026-09-20, ambos en el replay).
- Lotes de 1 por minuto (cadencia del caché), reconstruidos con el mismo criterio de las pruebas: último ping de cada coche e historial. Ventanas: pico de la mañana (8–9 h), pico de la tarde (17:30–18:30) y valle (14–15 h); 60 lotes consecutivos por ventana, más 5 de calentamiento descartados.
- Dos tamaños de historial: 20 min (vigente) y 60 min (la ventana puede ampliarse para el ramal; ROADMAP, Contrato 2).
- **Alcance:** (i) **una línea grande**: la línea de 1–199 con el modelo que tenga más coches simultáneos en la ventana pico (se mide, no se supone cuál es); (ii) **todas las líneas** del export vigente (129 líneas, 646 shapes) en el mismo lote. Se reporta también la distribución por línea (mediana y p95 de coches y de costo) para extrapolar a "las líneas que alguien está mirando" (≤ ~130).
- Se registra, por lote, la cantidad de coches y los bytes de pedido y de respuesta.

### M1. Servicio de identificación de recorrido v0: CPU y memoria por lote

Qué se mide, en un proceso y un hilo, con el servicio ya cargado:
- **CPU por lote** (`time.process_time`, no reloj) y **tiempo de reloj por lote**, separando: parseo del pedido, cálculo del `recorrido` y rumbo/velocidad, serialización de la respuesta. Reportar mediana, p95 y máximo por ventana, y CPU-s por lote ÷ 60 s = fracción de un núcleo.
- **Memoria:** residente tras cargar el paquete, tras los 60 lotes y el pico (con `psutil`: `memory_info().peak_wset` en Windows, `ru_maxrss` en Linux), con el paquete del export vigente (16,75 MB, 129 líneas) y con el paquete sintético como base.
- Tamaño de la imagen y tiempo de arranque.
- Por pedido HTTP interno real (con `curl` o el cliente del caché de pruebas), el tiempo extremo a extremo, para comparar con el máximo de `recorrido.md`.

Qué se reporta: una tabla {alcance × ventana × historial} con CPU mediana/p95/máx por lote, reloj p95, memoria pico, y la cuenta resultante: núcleos necesarios para el lote de toda la flota a 60 s, con 2× de margen.

### M2. ETA de cada coche a cada parada que tiene adelante (horizonte ~40 min)

Alimenta la "Decisión abierta" del ROADMAP y el tamaño del servidor. Script `red/paquete/medir_eta.py` (entregado por F1.6, ejecutado acá con los lotes de arriba).

- **Qué se calcula, por lote:** para cada coche con `recorrido`, para cada candidato (shape) y para cada parada del shape con `stops_m` > `d_m` (en orden creciente), el ETA del modelo hasta esa parada con el export vigente, **hasta que el ETA supere 2.400 s** (40 min, el `HORIZON_S` del replay). Se evalúa en bloques de paradas por candidato y se corta al pasar el horizonte; se verifica en una muestra que el ETA crece con la distancia (si no, se evalúa un rango fijo de paradas y se reporta cuántas excedían el horizonte).
- **Cómo se evalúa (igual que hoy):** `build_segments` + `state_vector` + ONNX de `onnxruntime` con un hilo (`intra_op_num_threads = 1`), filas agrupadas por línea y por tamaño de bloque (probar B = 64, 256 y 1.024 y reportar el mejor y el que se use). ETA de las filas = el de `red.path_reference.eta_on_shapes`.
- **Dos variantes:** **V1** con el coche de adelante (`tlb`/`lbf` calculados por `last_bus` con el historial de los otros coches, como hoy y como entrenó el modelo) y **V2** sin él (`tlb` = 3.600, `lbf` = 0). Mismas filas; se reporta la diferencia mediana y p95 de ETA entre V1 y V2 solo como indicador de cuánto importa (no como decisión de calidad).
- **Qué se reporta**, para los dos alcances (línea grande y todas) y por ventana: filas por lote (coche × candidato × parada) y por coche; CPU-s por lote, separado en `last_bus`, armado de tramos y `state_vector`, y la corrida del ONNX; µs por fila; memoria extra de la sesión de `onnxruntime` y de los `lines/<N>.json` cargados; y CPU-s por lote ÷ 60 s.
- **Cómo decide:** con M1 y M2 se calcula, para todas las líneas, CPU por lote del recorrido + del ETA contra el umbral de D5. Si V1 cabe: el ETA en el servidor es viable sin perder el coche de adelante. Si solo V2 cabe: el ETA en el servidor cambia la predicción y hay que decirlo. Si ninguna cabe: queda el ETA en el teléfono, y entonces el lote (F1.4) tiene que traer el dato que reemplaza al coche de adelante, porque el teléfono no tiene historial (riesgo 1). El resultado se anota en el ROADMAP, en la "Decisión abierta", con fecha. F3.2 no empieza la parte de ONNX hasta entonces (regla ya vigente del roadmap).

## Fuera de alcance

- Mejoras de la identificación del ramal (prior de ramal, asignación probabilística, `p` distinto de 1/n): son versiones siguientes del servicio (ARQUITECTURA §11).
- El parche de ramal de CuandoSubo (decisión del usuario, ADR 0006), cualquier lectura de CuandoSubo o de la API CABA.
- El caché, el historial del servidor, la versión activa y la decisión de activar un paquete (F2.1); el servidor y su despliegue (F2.2); el monitoreo (F2.4).
- Calcular y enviar los ETA desde el servicio: solo se mide; construirlo, si la medición lo pide, es una tarea nueva con su spec.
- El panel de diagnóstico del laboratorio (F3.8) y los candidatos descartados del punto del usuario.
- Redondeo y formato exactos de campos del lote: los fija `lote.md`/`recorrido.md`.

## Riesgos nuevos que encontré en el código

1. **El ETA depende del historial de los otros coches** (`last_bus` → `tlb`, `lbf`), no solo del estado actual del coche, a diferencia de lo que dice la "Decisión abierta" del ROADMAP (detalle y medición de referencia en `red-paquete.md`, riesgo 1). Con el lote sin historial, el teléfono no puede reproducir el ETA que hoy calcula la app para un punto arbitrario. Esto inclina la decisión hacia el ETA en el servidor o obliga a un campo extra por candidato y parada en el lote; la medición V1/V2 de arriba lo cuantifica.
2. **`predict_from_raw` mezcla las dos mitades** (el coche y el usuario) en un solo bloque con varias salidas tempranas (`pasado`, `llegando`, `provisional`); partirla sin cambiar un resultado exige la prueba de F1.5 sobre el mismo día y cuidado con el orden de las ramas (el `provisional` solo se evalúa si no hay shape de sentido conocido).
3. **Los reemplazos de `memoized()` del replay** dependen de que las llamadas internas sigan siendo por atributo del módulo; una refactorización inocente (importar la función con `from ... import`) los vuelve inertes sin error y el replay se enlentece sin avisar. Se cubre con el tiempo de las corridas de equivalencia (`red-reglas.md`, mediciones).
4. **Diferencia de ventana entre replay y app** (15 min contra 20 min para los otros coches): la prueba de equivalencia tiene que fijarla en las dos puntas.
5. **El replay lee las grabaciones de `//192.168.0.18/buffer/grabaciones`** (por defecto en `replay/run.py`): las pruebas de equivalencia y las mediciones necesitan la NUC encendida y accesible; no corren en la CI de `bondi`. Las pruebas de la CI usan el paquete sintético.
