# Roadmap del producto (desde 2026-11-30)

**Documento rector del producto.** Si una tarea no figura acá, no se hace sin pasar primero por este archivo. Repo: **`lucianken/bondi`** (privado), copia local en `Dondeestaelbondi/bondi/`. Este archivo es `docs/ROADMAP.md` de ese repo. La investigación de ML tiene su propio documento rector (`prediccion colectivos/ARQUITECTURA.md`); este roadmap define qué toma de ella el producto y no repite su plan.

## Objetivo

1. **PWA instalable en iOS** con dominio propio.
2. **App Android** en Play Store con el mismo código (TWA).
3. Nada que dependa de equipos de la casa (VMagente, NUC, PC) para que la app funcione.
4. Escala a miles de usuarios sin costo proporcional: el ETA corre en el teléfono y el backend es uno solo, cacheado por Cloudflare.
5. Feedback, reportes y bugs de los usuarios entran solos y quedan ordenados.
6. Cambiar el modelo, los recorridos, la identificación de líneas o la asignación no rompe la app: sale un paquete nuevo, versionado, con vuelta atrás.
7. Publicidad **solo a partir de 3.000 usuarios activos por mes**. Hasta entonces, el lugar de los avisos queda reservado en el diseño (F3.3).
8. **Todo lo de producción en una sola base, `bondi`**: la app (producto y laboratorio), su backend y la "red" (datos fuente, reglas, servicio de identificación de recorrido, armado del paquete). `proyectoconsola` se porta y se archiva (F11). `prediccion colectivos` queda como laboratorio de investigación: no corre nada de producción.

Plazo estimado: 2 meses (≈ 2026-11-30 → 2027-01-29). Entran las fases 0–6, el MVP de "mejor bondi a destino" (F7) y el archivo de `proyectoconsola` (F11), si el frontend (F3) no se rediseña en el medio. Los transbordos (F8), los avisos (F9) y el subte y tren (F10) van después.

No hay dependencias con la versión actual: Vercel, `consola-transporte.vercel.app` y sus usuarios no condicionan el diseño. `proyectoconsola` sigue funcionando tal cual hasta F11 como referencia del comportamiento.

## Qué vive dónde

| Lugar | Rol | Contiene |
|---|---|---|
| **`bondi` / `apps/web`, `packages/`** | la app (consume) | producto y laboratorio, `core` (ETA en el teléfono, punto del usuario, agrupado, motor de destino) |
| **`bondi` / `services/`** | backend | caché de flota (único consumidor de la API CABA), API del laboratorio |
| **`bondi` / `red/`** | la red (produce) | datos fuente (`LABEL_LINE_MAP` y pendientes, recorridos y paradas), paquete Python compartido (asignación, sentido, carga de recorridos y del map, entradas del modelo, referencia de inferencia), servicio de identificación de recorrido, export ONNX, armado, validación y publicación del paquete |
| **`prediccion colectivos`** | investigación | grabadores, datasets, entrenamiento, evaluación, replay, experimentos; importa el paquete `red` por versión; su salida es un checkpoint |
| **Fuera de los dos** | — | CuandoSubo, `route-map-watcher` |

**Regla: la app consume, la red produce.** Todo lo que calcula, decide una regla o es una verdad de datos (sufijo → línea, recorridos, asignación, ramal, modelo) lo define `red/` y llega publicado en el paquete o en el recorrido del coche. La app no tiene reglas propias, no importa nada de `red/` (lo verifica la CI) y solo lee el paquete publicado y el lote del caché. Cada regla existe una sola vez, en `red/`: el entrenamiento y el servicio de identificación de recorrido importan el mismo código, así que no hay diferencias entre entrenar y servir.

**El servidor da posiciones, recorridos y lo necesario para predecir; si se cae, está caído todo** (decisión del usuario, 2026-11-27). Sin servidor la app muestra solo lo que tiene en el teléfono (inicio, favoritas, recorridos del último paquete).

**El producto nunca llama a la API CABA ni a CuandoSubo**, ni desde el teléfono ni desde una función propia. El único consumidor de la API CABA es el caché; la vuelta directa a la API CABA existe solo en el laboratorio. Las credenciales de CABA viven solo en el caché y en la API del laboratorio. CuandoSubo no es entrada de nada de producción: el parche de ramal de CuandoSubo y `csDestino` quedan afuera.

### Relación con `prediccion colectivos`

- Importa el paquete Python `red` de `bondi` por versión (tag de git) y registra esa versión en el `meta` de cada dataset y de cada corrida.
- Un cambio de regla (asignación, sentido, compatibilidad) se hace en `red/`, con test; después la investigación sube la versión que importa. No hay copia de esas reglas en `prediccion colectivos`.
- Su salida es un checkpoint entrenado. `red/` lo convierte en paquete (export ONNX, verificación contra el checkpoint, fixture de paridad, validación, publicación).
- Las grabaciones de la NUC siguen siendo su insumo; no son parte de producción.
- Su desorden (`legacy/`, `docs_old/`, código del A3, `data/ml` versionado) no se limpia: deja de importar porque nada de producción depende de él.

### Transición: mientras se porta (desde 2026-11-27 hasta F11)

Durante el porte el usuario no se queda sin consola ni sin producto. Los tres proyectos conviven así:

| Proyecto | Estado | Qué se hace | Qué no se hace |
|---|---|---|---|
| `proyectoconsola` | **producción hasta el corte; congelado** | operación: recorridos, `LABEL_LINE_MAP`, reexportar el modelo cuando cambian los recorridos, arreglos | features nuevas para usuarios: van a `bondi` |
| `prediccion colectivos` | **investigación, sigue normal** | diagnósticos, líneas débiles, prior de ramal, entrenamiento | publicar cambios de reglas a producción antes de que `bondi` esté en uso (se miden en el replay y se publican desde `red/`); tocar los archivos que se mudan durante la ventana de F1.5 |
| `bondi` | **se construye en paralelo**, en su propio dominio | todo este roadmap | reemplazar a `proyectoconsola` antes de cubrir lo que hace |

- **Fuentes de datos:** mientras `proyectoconsola` esté en producción, su `data/line_shapes/` y su `LABEL_LINE_MAP.json` siguen siendo la fuente; el armado del paquete de `bondi` lee de ahí. Se mudan a `red/datos/` en el corte (F1.2, F1.3), nunca antes: dos fuentes vivas a la vez es el error de la 42.
- **Ventana de mudanza de reglas (F1.5):** mientras dura, en `prediccion colectivos` no se tocan `prediccion/v2/geo_assign.py`, `prediccion/inference/path_reference.py`, `prediccion/scripts/export_path_onnx.py`, `gen_path_parity_fixture.py` ni `prediccion/pipeline/shapes_io.py`. Termina cuando el pipeline y el replay dan lo mismo importando `red`; desde ahí esas reglas se cambian solo en `bondi/red/`.
- **Corte:** cuando el producto y el laboratorio cubren lo que hace `proyectoconsola` (F3.8): se mudan los datos fuente (F1.2, F1.3), el usuario exporta sus "Pasó", pasa a usar `bondi` y recién después se archiva `proyectoconsola` (F11). `proyectoconsola` es lo último que se apaga.
- **Carpetas y ramas:** cada repo en su carpeta (`Dondeestaelbondi/bondi/`, `Dondeestaelbondi/proyectoconsola/`, `Dondeestaelbondi/prediccion colectivos/`). Una sesión nunca cambia de rama en una carpeta que puede estar usando otra sesión: para trabajo aislado, un worktree aparte. (Motivo, 2026-11-27: una sesión dejó `proyectoconsola` en una rama `fase-0` y otra sesión commiteó ahí el modelo de producción sin notarlo.)

### Contratos

Se definen y versionan en `bondi/docs/contratos/`. Cada contrato tiene número de versión; la app acepta la versión actual y la anterior (N y N−1) y rechaza N+1 sin romperse (sigue con lo que tenía).

1. **Paquete de datos** (F1.1). Carpeta inmutable por versión, con un `manifest.json` (versión, fecha, sha256 y tamaño de cada archivo, versión de cada contrato, versión de `red` con que se armó). Todo lo que describe la red viaja **en un solo corte**:
   - `LABEL_LINE_MAP` vigente;
   - recorridos y paradas, índice de paradas compartidas, catálogo de líneas (colores, agencias, `officialRef`);
   - modelo ONNX y sus archivos por línea (recorridos, celdas, `stops_m`), con la versión de las entradas del modelo;
   - parámetros que el teléfono necesita para ubicar el punto del usuario (tolerancias de ajuste al recorrido y de parada);
   - calidad por línea como dato (bondi fantasma y bondi no anunciado de la capa 1, ADR 0009; aviso `quality`/`qualityNote`, provisorio hasta medir con la capa 1).

   Los recorridos que dibuja la app, los que usa el servicio de identificación de recorrido para asignar y los del modelo son **los mismos archivos del mismo paquete**. No existen "los recorridos de la app" y "los del modelo" por separado. (Motivo, 2026-11-25/27: con los desvíos del Trambus, los recorridos de dibujo de la 42 se rehicieron y los del modelo de v4 siguieron siendo los viejos; la app dibujaba el recorrido correcto y decía que no venía ningún coche, porque los coches quedaban fuera del recorrido del modelo. Se arregló reexportando el modelo a mano.)

   **El servidor es el dueño de la versión activa.** `red/` publica el paquete en el almacenamiento de objetos y lo propone; el servidor lo activa recién cuando el caché y el servicio de identificación de recorrido lo cargaron y validaron, y desde ese lote cada respuesta dice con qué paquete se calculó. Volver atrás es activar la versión anterior. La app no elige versión: sigue la del lote.

2. **Lote del caché** (F2.1). Lo que el caché entrega a la app por línea y para toda la flota: `paquete` (versión con la que se identificó y se calculó el recorrido), `lote`, `proximoLote`, `serverTime`, `snapshotTs` y, por coche, solo lo que la app usa: el último ping (`id`, `interno`, `plate`, `lat`, `lon`, `ts`, `speedKmh`, `agency`), el `recorrido`, y lo que hoy la app deriva del historial ya calculado en el servidor (rumbo del coche para la flechita, velocidad observada sobre el recorrido para la banda de avance). **El historial no viaja a la app** (decisión del usuario, 2026-11-27): es procesamiento del servidor, con una ventana de al menos 20 min que se amplía si el servicio de identificación de recorrido lo necesita (p. ej. 60 min o más para el ramal; todavía no se sabe). Con una sola descarga la app tiene todo para predecir. La lista de campos se versiona con el contrato: se agregan cuando una función los necesita, no "por las dudas". Tipos y validadores en `packages/contratos`, usados por el caché y por la app.

   Si el lote trae un `paquete` distinto del que tiene el teléfono, la app baja ese paquete entero antes de volver a predecir (mientras tanto muestra posiciones sin ETA) y nunca mezcla archivos de dos versiones.

3. **Recorrido del coche** (F1.4, ADR 0006). Asignación y ramal juntos, por coche:
   ```
   recorrido: { candidatos: [{ shape_id, p, sentido, d_m }], version }
   ```
   `candidatos` son los recorridos del paquete activo que el coche puede estar haciendo, con probabilidad `p`, sentido (hacia adelante, sin confirmar) y posición `d_m` (metros desde el inicio del recorrido). Lo calcula el **servicio de identificación de recorrido** (`red/`), que corre junto al caché, lee cada lote (con el historial de cada coche que guarda el servidor y el resto de la flota) y devuelve el recorrido de cada coche. Por dentro puede ser el juego de reglas de hoy, un prior de ramal o un modelo: la app no lo sabe. Es el lugar de la asignación probabilística unificada (ARQUITECTURA §11, ítem 3). Un coche sin `recorrido` se dibuja en el mapa pero no se predice.

**Qué queda en el teléfono.** Lo que depende del punto del usuario, que cambia con cada toque:
- ubicar el punto sobre los recorridos (`snap_to_route`) y decidir qué recorridos lo sirven (parada: los que la tienen en su lista; punto: los compatibles), con los parámetros del paquete;
- el ETA: el modelo ONNX con las entradas armadas para cada candidato del `recorrido` hasta el punto del usuario;
- agrupar y presentar ("Viene", "Puede venir", "Sentido sin confirmar") según `p` y `sentido`.

Esa parte está en TypeScript y tiene su referencia en Python en `red/`; un test de paridad verifica que den lo mismo, dentro del mismo repo.

**Decidido (2026-11-28): el ETA corre en el teléfono.** Por la regla aprobada antes de medir (ETA de las 129 líneas ≤ 30 s de CPU por lote de 60 s, p95, un núcleo): en el pico hábil cuesta 37,9 s sin coche de adelante y 82,3 s con él, en una PC más rápida que un VPS (estimado en VPS: ~76 y ~165 s). Con ≤ 100 usuarios (~10 líneas mirando a la vez) cabría en el servidor, pero con 3.000 (~80–110 líneas) no. Detalle: `docs/historial.md`, «Mediciones de CPU, identificación de recorrido y ETA». Pendiente que deja: la entrada «coche de adelante» (`tlb`, `lbf`) sale del historial de los otros coches, que la app no tiene; la diferencia de ETA con y sin ella es de 2–3 s en la mediana y 8–16 s en el p95. Hay que decidir si el lote trae ese dato por parada o se fija en «sin dato».

**Nota del usuario (2026-11-28): la predicción es local; queda a definir cuántos y qué datos se envían, y el CPU barato alcanza.**

Texto de la decisión tal como estaba abierta (2026-11-27): el ONNX corre en el teléfono. Alternativa: el servidor calcula, en cada lote, el ETA de cada coche a cada parada que tiene adelante (horizonte ~40 min), solo para las líneas que alguien está mirando, y lo manda en el lote; la app interpola entre paradas para un punto cualquiera. A favor: la app no baja ~5 MB de runtime y modelo, no hay que portar nada cuando el modelo pide entradas nuevas, y las notificaciones (F12) y el destino (F7) usan los mismos ETA. En contra: CPU del servidor, que crece con las líneas mirando (≤ ~130), no con los usuarios. El modelo de ETA no usa el historial del coche, pero sí el de los demás: dos entradas (`tlb`, tiempo desde que pasó el último coche por el punto objetivo, y `lbf`, si se encontró) salen de los pings de los otros coches de los últimos ~20 min (corrección del 2026-11-27; antes este párrafo decía que no usaba historial). Con el lote sin historial, el teléfono no puede calcularlas: o se fijan en "sin dato" (`tlb` = 3600, `lbf` = 0; costo medido en v2b ≈ +0,35 s de MAE, a repetir con v4), o el lote trae ese dato por parada, o el ETA va al servidor, donde el historial está disponible. Esto pesa a favor del servidor y entra en la misma medición. No bloquea la Fase 1: las dos variantes consumen el mismo `recorrido`. **Se decide con una medición**: CPU por lote de calcular esos ETA con el export vigente, hecha al armar F1.6/F1.7. Hasta entonces, F3.2 no empieza la parte de ONNX.

**Cuándo un cambio toca la app:**

| Cambio | ¿Toca la app? |
|---|---|
| Lógica o parámetros de asignación, sentido o ramal; pasar de reglas a modelo | no: cambia el servicio de identificación de recorrido |
| Recorridos, paradas, `LABEL_LINE_MAP`, calidad por línea | no: paquete nuevo |
| Modelo nuevo con las mismas entradas | no: paquete nuevo |
| Modelo nuevo con entradas nuevas (como las paradas por tramo del contrato 2.2) | sí: se porta cómo se arman esas entradas, con paridad. Es el único caso |
| Cambio de la forma del `recorrido` o del lote | sí: versión nueva del contrato, con N−1 aceptada mientras dure el cambio |

## Producto y laboratorio (ADR 0008)

La app da dos builds. El **laboratorio** es el producto más funciones de diagnóstico y a prueba; el **producto** nunca tiene código ni pantallas del laboratorio.

**Estructura de `bondi`:**
```
packages/core           ETA (ONNX), punto del usuario, agrupado, motor de destino, pasos, rumbo, avance (TS, sin DOM ni red)
packages/identificacion aplica LABEL_LINE_MAP a cada coche (lo usan el caché y la API del laboratorio)
packages/contratos      tipos y validadores de los contratos (paquete, lote, recorrido del coche)
apps/web                una app, dos builds: producto (sin lab/) y laboratorio (con lab/)
apps/web/lab/           consola, "Pasó" completo, panel de diagnóstico, experimentos
services/cache          flota-historial: único consumidor de la API CABA, guarda el historial (no lo manda a la app), adjunta el recorrido, dueño de la versión activa
services/notificaciones suscripciones y envío de notificaciones push (Fase 12)
services/lab-api        vuelta directa a la API CABA, solo para el laboratorio
red/datos/              LABEL_LINE_MAP, pendientes, recorridos, paradas, volcados de OSM, changelog de recorridos, y sus scripts
red/python/red/         paquete Python compartido: asignación, sentido, carga de recorridos y del map, entradas del modelo, referencia de inferencia
red/recorrido/             servicio de identificación de recorrido (contenedor)
red/paquete/            export ONNX, fixture de paridad, armado, validación y publicación del paquete
docs/                   ROADMAP, ADR, contratos, specs
```

**Builds.** El mismo commit genera `producto` (sin `lab/`; el build falla si el producto importa algo de `lab/`) y `laboratorio`. Un solo dominio: el producto en `<dominio>` y el laboratorio en un subdominio del mismo (`lab.<dominio>`), cada uno con su PWA instalable y su `localStorage`. El laboratorio se protege con Cloudflare Access (login por email), no con un nombre difícil: los subdominios con certificado quedan publicados en los registros de transparencia de certificados.

**Puntos de extensión.** Una función de laboratorio solo puede engancharse acá: acciones extra en cada fila de la lista de predicción; capas extra del mapa; un panel de diagnóstico en la hoja de la línea (recorrido del coche, candidatos, descartados con motivo); rutas propias (`/consola`, `/lab/...`); lectura de los resultados de predicción y del lote crudo. No puede cambiar la predicción ni lo que ve el usuario del producto. Si un experimento necesita cambiar el `core`, va detrás de un interruptor del `core` apagado y fijo en el producto, con un test de que apagado el resultado es idéntico.

**Qué va a cada lado:**

| Función | Producto | Laboratorio |
|---|---|---|
| Línea, mapa, lista de predicción, parada | sí | sí |
| Modo consola (tabla de flota, filtros, descarga JSON, panel de predicción) | no | sí |
| "Pasó" completo (botón en cada fila, exportar JSON, todos los campos) | no | sí |
| "Pasó" / "No pasó" simple dentro de "Reportar" | sí | sí |
| Panel de diagnóstico (recorrido, candidatos, descartados) | no | sí |
| Interruptores de experimentos | no | sí |
| Dato en vivo desde el caché | sí, única fuente | sí, primera fuente |
| Vuelta directa a la API CABA si el caché falla, tarda o está viejo | no | sí |

**Graduación del laboratorio al producto.** Una función nueva arranca en `lab/`. Pasa al producto cuando: (1) tiene spec de producto aprobada por el usuario; (2) usa el sistema de diseño y los textos es-AR y pasa axe; (3) hay un dato medido de que mejora algo, o el usuario decide graduarla; (4) tiene E2E del producto. Al graduarse se mueve de `lab/` a la app y se borra su versión de laboratorio. Paso intermedio opcional: en el producto, apagada por defecto, con "Probar novedades" en ajustes.

**Tests.** `core`, contratos, `red/` y producto en verde para publicar cualquier build o paquete. Los tests de `lab/` bloquean solo el build del laboratorio.

## Cómo trabaja un agente y cómo no se junta deuda

- **Orden de lectura:** `CLAUDE.md` (índice y reglas) → este archivo → la spec de la tarea (`docs/specs/`) → las ADR y contratos que cite. No hace falta leer el chat ni el historial.
- **Una tarea = un ID de este archivo** (p. ej. `F3.4`), una rama, una spec aprobada por el usuario antes del código. Toda spec dice a qué parte pertenece la tarea (`core`, producto, laboratorio, backend, red); si no lo dice, es de laboratorio.
- **Las ADR y los contratos no se cambian sin el usuario.** Si una tarea choca con una, se para y se propone una ADR o versión de contrato nueva.
- **Terminado** = CI en verde, spec actualizada al estado real, fila marcada en la tabla de estado con fecha y commit.
- Reparto: la sesión principal junta contexto y revisa; el código lo escriben subagentes (Sonnet para tareas acotadas).
- Las specs describen el estado vigente sin depender del chat; los errores se anotan como hecho fechado con lo que afectaron.

**La CI frena la deuda que hoy nadie arregla:**
- Código muerto: `knip` en TypeScript y un detector equivalente en Python (p. ej. `vulture`) fallan con archivos, exports o dependencias sin uso.
- Límites entre partes (`dependency-cruiser` y un chequeo de imports en Python): el producto no importa `lab/`; `apps/` y `packages/` no importan `red/`; `core` no importa interfaz ni red de datos; el caché habla con el servicio de identificación de recorrido solo por HTTP interno; nada fuera de `services/` usa credenciales.
- `CLAUDE.md` con tope de 8 KB, verificado en CI. Las cronologías van al historial de git y a `docs/historial.md`, nunca al `CLAUDE.md` (el de `proyectoconsola` llegó a 75 KB por eso).
- Cada función de `lab/` declara fecha de creación y estado (`en prueba` / `graduar` / `borrar`); un reporte de CI lista las de más de 6 semanas sin decisión. No bloquea: pone la decisión delante del usuario.
- Sin carpetas `legacy/` ni scripts de una sola vez: lo viejo se borra (queda en git) y los análisis van a `prediccion colectivos/experiments/`.

## Tabla de estado

| ID | Tarea | Depende de | Estado |
|---|---|---|---|
| F0.1 | Repo `bondi` con la estructura, CI y las reglas anti-deuda | — | hecho 2026-11-27 (chequeos locales en verde; CI de GitHub sin correr todavía) |
| F0.2 | ADR 0001–0008 escritas y aprobadas | — | hecho 2026-11-27 (0006 con un cambio; 0007 como dirección) |
| F0.3 | Specs de comportamiento extraídas del `CLAUDE.md` de `proyectoconsola` | — | hecho 2026-11-27; 6 decisiones abiertas en `docs/specs/prediccion.md` y `no-portado.md` |
| F0.4 | Inventario de porte de `proyectoconsola` y de lo de producción de `prediccion colectivos` | F0.3 | hecho 2026-11-27; las 11 preguntas de `docs/porte.md` §4 contestadas por el usuario el 2026-12-12 |
| F1.1 | Contrato del paquete de datos y paquete v0 | F0.2 | hecho 2026-12-17 (rama `f1.1-paquete-v0`, PR): contrato aprobado 2026-12-12 (`nota` de calidad opcional desde 2026-12-17, decisión del usuario); `red.paquete.validar` (R1–R11, sin la paridad ONNX de F1.6) y `armar` (`red/python/red/paquete/`), CLI `python -m red.paquete armar|validar`; fuente de calidad `red/datos/calidad_por_linea.json` (P3; 129 habilitadas, 25 con aviso, igual a producción). Paquete real `20261217-02` con el modelo `path_v4_l1_s1_r20261215d`: 129 líneas, 674 recorridos, 22,8 MB, valida; modelo = dibujo verificado en los 674. Sin publicar (F1.6/F2.1). Detalle: `red/paquete/README.md` |
| F1.2 | `LABEL_LINE_MAP`, pendientes y su ciclo de resolución a `red/datos/` (en el corte) | F3.8 | sin empezar |
| F1.3 | Recorridos, paradas y sus scripts a `red/datos/` (en el corte) | F3.8 | sin empezar |
| F1.4 | Contrato de recorrido del coche | F0.2 | hecho 2026-12-12: `docs/contratos/recorrido.md` aprobado por el usuario con las propuestas como estaban; pendiente medir el tamaño del pedido y de `diag` con la flota real |
| F1.5 | Paquete Python `red` (asignación, sentido, carga, entradas del modelo, referencia de inferencia) e import desde `prediccion colectivos` | F0.4 | hecho 2026-11-28: paquete `red` (tag `red-v0.1.0`, PR #1) y `prediccion colectivos` importándolo, copias borradas; equivalencia de nivel 2 idéntica (17 parquets byte a byte, 19.945 casos del fixture). Detalle: `prediccion colectivos/experiments/mudanza_red/INFORME.md`. Pendiente menor: sacar las excepciones de ruff de los módulos movidos |
| F1.6 | Export ONNX, fixture de paridad, validador y publicación del paquete en `red/paquete/` | F1.1, F1.5 (el fixture "dado el recorrido", F1.7) | en curso: validador hecho en F1.1; `publicar` a carpeta local, atómica e inmutable, hecho 2026-12-17 (`red.paquete.publicar`, CLI `publicar --destino`; el destino S3 usa la misma interfaz y se agrega cuando exista el almacenamiento). Falta: export ONNX y verificación contra el checkpoint (mover `export_path_onnx.py` y `PathETAModel` a `red`), fixture de paridad, regla 10 del validador (paridad ONNX), destino S3 |
| F1.7 | Servicio de identificación de recorrido v0: la asignación vigente en un contenedor | F1.4, F1.5 | hecho 2026-11-30 (rama `f1.7-estado`, último commit `627ac89`, tag `red-v0.2.0`): `procesar_lote` incremental y vectorizado, `ProcesadorLotes` con timeout y `ErrorProcesador` (un cuelgue con 2 procesos en la medición no se pudo reproducir; el código viejo no tenía timeout), enchufe de modelos de ramal (`red.ramal`), `python -m red.grabacion`, servicio HTTP e imagen probada en VMagente (265 MB, `--network none`, 81 MiB en reposo). Equivalencia 6 de 6 idéntica. Toda la flota, esta PC: 1 proceso p50 5,0 s / p95 5,3 s (≈ 10 s en un vCPU de VPS, justo en el tope); 2 procesos p50 2,8 s / p95 3,1 s (entra con margen con 2 vCPU); primer lote en frío 20–30 s. Detalle: `docs/historial.md` y `docs/specs/red-recorrido.md`. Pendiente: aprobar el campo `ultimosPasos` de `lote.md` ([propuesta]) y medir dentro del contenedor con límite de CPU (F2.2) |
| F1.8 | Paquete nuevo sin reentrenar cuando cambian los recorridos | F1.6 | en curso: `rearmar` desde el paquete anterior hecho 2026-12-17 (`red.paquete.rearmar`, CLI `rearmar`): mismo `path_eta.onnx`, recorridos regenerados desde el dibujo, `reshaped_from` que nombra el paquete base, «nada que armar» sin cambios. Verificado con datos reales: desde el paquete `20261217-02` y los mismos `line_shapes` da «nada que armar» (regenera los 674 recorridos byte a byte igual que el export). Falta: el camino `--reshape` desde el checkpoint (con F1.6) y el disparo por CI cuando cambian los recorridos (desde F1.3) |
| F1.9 | Fraccionados y recorridos propios de todas las líneas (capa propia, ADR 0010) | ADR 0010 | en curso: ADR 0010 aceptada 2026-12-07; 34A en producción desde 2026-12-07 (`proyectoconsola` 271866e recorridos, 28b051d modelo `path_v4_l1_s1_r20261207`), rige para todas las fechas; 39D, 39E y 39F (fraccionados a Plaza Constitución de los ramales A, B y C de la 39) en producción desde 2026-12-11 (`proyectoconsola` 632dee3 recorridos, 0f98d83 modelo `path_v4_l1_s1_r20261211`, 660 shapes), rigen para todas las fechas; 177A (corrección de la 177-1) y 177B (faltante) con geometría y paradas de CuandoSubo, 132C (Plaza Miserere – Retiro) y 12B (Plaza Constitución – Palermo) en producción desde 2026-12-15 (`proyectoconsola` f6deea7 recorridos, d6124e7 modelo `path_v4_l1_s1_r20261215`, 666 shapes), rigen para todas las fechas; 151C (fraccionado de OSM, tramos de 4020850 y 19481774) en producción desde 2026-12-15 (modelo `path_v4_l1_s1_r20261215b`, 668 shapes; commit en `proyectoconsola`, ver su CHANGELOG), rige para todas las fechas; árbol de justificación de la capa propia en ADR 0010 (2026-12-15); la capa vive en `proyectoconsola/data/recorridos_propios/` hasta F1.3; base OSM refrescada en las 129 líneas 2026-12-15 (`proyectoconsola` 270e80a recorridos, 860b784 modelo `path_v4_l1_s1_r20261215c`, 674 shapes; sale el 68B anulado y la 88 por Rivadavia, entran 29C, 57OCC, 136MPP/LHP y 176CB/PI; las rutas propias se mantienen); líneas resueltas en `prediccion colectivos/experiments/fraccionados/RUTAS_RESUELTAS.xlsx` (38 líneas, una fila por ruta); el relevamiento abierto de 2026-12-11/14 está MUERTO desde 2026-12-15 (decisión del usuario: candidatos falsos por vueltas a garaje, desvíos y huecos de reporte); siguiente: lista cerrada de ramales legalmente existentes sin recorrido y prueba de «¿se hace?» por giros calibrada en la 39 (`prediccion colectivos/experiments/fraccionados/oficiales/`), y vista local de evaluación por línea (rama `rutas-propias` de `proyectoconsola`) |
| F2.1 | Caché portado a `services/cache`: identificación de línea, recorrido, versión activa | F1.1, F1.7 | en curso: piezas de base hechas 2026-12-17 (PR #5): `@bondi/contratos` (tipos y validadores de forma de paquete, recorrido y lote, sin `ultimosPasos`; compatibilidad N/N−1) y `@bondi/identificacion` (porte de `labelLineMapUtil`: sufijo → línea por vigencia, agencias por línea, fecha BA, validación de posición). Falta: el servicio `services/cache` (spec por escribir y aprobar), la propuesta y activación de paquetes, `flota.json` |
| F2.2 | Servidor pago, Cloudflare delante, despliegue automático | F2.1, ADR 0002 | sin empezar |
| F2.3 | `services/lab-api` (vuelta directa a CABA) | F2.1 | sin empezar |
| F2.4 | Monitoreo y alertas | F2.2 | sin empezar |
| F2.5 | Feriados como archivo diario publicado por el caché | F2.1 | sin empezar |
| F2.6 | Métricas de uso anónimas | F2.2 | sin empezar |
| F2.7 | Términos de uso de las fuentes (API CABA, mapa base) | — | ADR 0009 escrita 2026-11-30 como **propuesta**, en la rama `f2.7-terminos` (subida, `b2b63b1`): `docs/adr/0009-terminos-de-las-fuentes.md`. Falta que el usuario la apruebe y mandar la consulta escrita al GCBA (4 preguntas en la ADR). Propone pasar el mapa de Esri a un PMTiles propio del AMBA en R2 antes del primer usuario externo; contradice en parte la ADR 0005 |
| F2.8 | Nombre, dominio e ícono definitivos | usuario | sin empezar |
| F3.1 | Base de `apps/web`: Vite + TS + React + Tailwind + shadcn/ui, dos builds | F0.1, ADR 0001 | hecho 2026-12-17 (PR #3, merge `0d6d3d6`; CI en verde): Vite + TS + React 19 + Tailwind 4 + shadcn/ui, builds `producto` y `laboratorio` por modo de Vite + alias, mapa Leaflet, ícono provisorio (P4). Decisiones tomadas sin ADR (sin ESLint, insignia de prueba en `lab/`, lockfile generado con npm 10 en Linux): `apps/web/CHECKPOINT.md` |
| F3.2 | `packages/core` en TS con paridad contra `red/` | F1.5, F1.6, F1.7 | sin empezar |
| F3.3 | Sistema de diseño: tokens, modo oscuro, textos es-AR, lugar de avisos | F3.1 | sin empezar |
| F3.4 | Pantalla de inicio | F3.3 | sin empezar |
| F3.5 | Pantalla de línea: mapa + hoja inferior | F3.3 | sin empezar |
| F3.6 | Lista de predicción y parada | F3.2, F3.5, F2.1 | sin empezar |
| F3.7 | Config remota única con interruptores | F1.1 | sin empezar |
| F3.8 | Laboratorio: puntos de extensión, consola, "Pasó" completo, panel de diagnóstico | F3.6, F2.3 | sin empezar |
| F4.1 | Service worker, offline y cambio de paquete por versión | F3.6 | sin empezar |
| F4.2 | Detalles de iOS | F3.6 | sin empezar |
| F4.3 | onnxruntime-web servido desde el dominio propio | F2.8 | sin empezar |
| F5.1 | "Reportar" con contexto automático | F2.2, F3.6 | sin empezar |
| F5.2 | Errores de la app al mismo backend | F5.1 | sin empezar |
| F5.3 | Clasificación diaria → GitHub Issues | F5.1 | sin empezar |
| F5.4 | Subida de "Pasó" y reportes como verdad de campo | F5.1 | sin empezar |
| F5.5 | Política de privacidad | F2.8 | sin empezar |
| F6.1 | App Android (TWA) en Play Store | F4.1, F5.5 | sin empezar |
| F6.2 | Build y publicación automáticos de la TWA | F6.1 | sin empezar |
| F7.1 | Buscador de destino (geocodificador) | ADR 0007 | sin empezar |
| F7.2 | Spec y vara del "mejor bondi a destino" | — | sin empezar |
| F7.3 | Motor "mejor bondi a destino" (sin transbordo) | F7.2, F3.2 | sin empezar |
| F7.4 | Pantalla de destino con recálculo en vivo | F7.1, F7.3 | sin empezar |
| F8 | Planificador con transbordos | F7 | después del plazo |
| F9 | Avisos publicitarios | ≥ 3.000 usuarios activos/mes | bloqueada |
| F10 | Subte y tren | F8 | después del plazo |
| F11 | Archivar `proyectoconsola` | F3.8, F1.2, F1.3 | sin empezar |
| F12 | Notificaciones ("Salí ahora", "Está por venir") | F2.2, F4.1, F5.5 | después del plazo |

## Calendario estimado

| Semana | Desde | Tareas |
|---|---|---|
| 1 | 2026-11-30 | F0 completa, F1.1 (paquete v0), F1.4, F2.7, F2.8 (decisión del usuario) |
| 2 | 2026-12-07 | F1.5, F1.6, F1.7, F2.1, F3.1 |
| 3 | 2026-12-14 | F1.8, F2.2, F2.3, F3.2, F3.3, F3.7 |
| 4–5 | 2026-12-21 | F2.4–F2.6, F3.4–F3.6, F3.8 (fiestas: semanas cortas) |
| 6 | 2027-01-04 | F4 |
| 7 | 2027-01-11 | F5, F7.1, F7.2 |
| 8 | 2027-01-18 | F6, F7.3 |
| 9 | 2027-01-25 | F7.4, corte (F1.2, F1.3), F11, colchón |

Camino crítico: F0.1 → F1.5 → F1.6/F1.7 → F2.1 → F3.6 → F4 → F6. Sin servicio de identificación de recorrido (F1.7) y sin caché (F2.1) la app no predice. Respecto del plan anterior, la red (F1.2–F1.8) pasa a ser trabajo de este roadmap y no de otro proyecto: es en su mayoría mover código que ya existe y funciona (`geo_assign.py`, `path_reference.py`, `export_path_onnx.py`, `gen_path_parity_fixture.py`, scripts de recorridos y del map), con sus tests.

---

## Fase 0 — Repo e inventario

**F0.1 Repo `bondi`.** Estructura de "Producto y laboratorio", CI en GitHub Actions desde el primer commit: tests de TS y de Python, detectores de código muerto, límites entre partes, tope del `CLAUDE.md`, Playwright con Chromium y WebKit en perfil iPhone para los tests de layout y dispositivo. `CLAUDE.md` ≤ 8 KB con: qué es el producto, reglas que no se negocian (línea solo por sufijo; la app consume y la red produce; cada regla existe una sola vez, en `red/`; el producto solo habla con el caché; tests de comportamiento observable sin change detectors; DNS de la casa en todo lo que corra en la red de la casa), índice de specs y contratos, cómo correr los tests, puntero a este roadmap y a su sección "Transición".

**F0.2 ADR.** Las de la sección "Decisiones", con contexto, decisión, alternativas descartadas y consecuencias. El usuario las aprueba una por una; las tareas que dependen de una ADR no empiezan antes.

**F0.3 Specs de comportamiento.** El `CLAUDE.md` de `proyectoconsola` (75 KB) es la definición más completa de cómo se comporta la app: sin parpadeo, zoom, transición entre líneas, encabezado de parada, lista de predicción, chip, destino, textos, avance, rumbo, servicio de historial, pasos, consola. Se extrae a `docs/specs/` de `bondi`, una spec por módulo, en presente y sin cronología. Se quita lo que queda afuera por decisión: parche de ramal y `csDestino` de CuandoSubo, `/api/*` de Vercel, gate viejo de arribos, asignación en el cliente. Verificación: cada identificador entre comillas invertidas del `CLAUDE.md` viejo aparece en alguna spec o en la lista de lo que no se porta, con motivo.

**F0.4 Inventario de porte.** `docs/porte.md`, una fila por archivo con su destino. Lo que no entra en ninguna categoría se decide con el usuario, no se porta por las dudas.
- De `proyectoconsola`:
  - **a `packages/` y `apps/web`**: de `public/prediccion/core.js`, la parte del punto del usuario (ajuste al recorrido, recorridos que sirven el punto, entradas del ONNX, ETA, agrupado, textos, fila, chip, destino), `prediccion.js`, `servicio.js`, `pasos.js`, `avance.js`, `rumbo.js`; tests de backend y E2E (como contrato del comportamiento); se reescriben `app.js`, `index.html`, `styles.css`, `consola.js`;
  - **a `services/`**: normalización de `lib/vehicles.js` y `lib/protobuf.js`, `js/labelLineMapUtil.js` (a `packages/identificacion`), `lib/feriados.js`, API CABA falsa y harness de tests;
  - **a `red/datos/`**: `LABEL_LINE_MAP.json`, `pending_label_work.json`, `PENDING_LABEL_WORK.md`, `scripts/resolve_pending.js`, `promote_pending.js`, `data/line_shapes/`, `data/osm/`, `data/CHANGELOG_RECORRIDOS.md`, `scripts/build_line_shapes_index.js`, `build_paradas_compartidas.js` (y `lib/paradas_compartidas.js`), `build_official_ref.js` (scripts de Node que se mueven tal cual);
  - **a `red/paquete/`**: `scripts/instalar_modelo.js` (base del validador);
  - **no portar**: asignación del cliente de `core.js`, lo de CuandoSubo (`ROUTE_AGENCY_MAP*.json`, `build_route_map.js`, `build_ramal_cuandosubo.js`, `public/config/ramal_cuandosubo.json`), `api/` y `vercel.json`, `lib/eta_predict.js`, `models/eta_a3_final.onnx`, modelos de `public/models/`, scripts de análisis y benchmarks, docs de investigación, `ejemplos/`.
- De `prediccion colectivos` (solo lo de producción; el resto se queda):
  - **a `red/python/red/`**: `prediccion/v2/geo_assign.py`, la carga de recorridos y del map (`prediccion/pipeline/shapes_io.py` y lo que use de `prediccion/v2/shapes.py`), el armado de entradas del modelo (`stop_features_np`, `encode_time_np` y lo que use `path_reference.py`), `prediccion/inference/path_reference.py`, y el contrato `prediccion/INFERENCIA_PATH.md` (a `docs/contratos/`);
  - **a `red/paquete/`**: `prediccion/scripts/export_path_onnx.py`, `gen_path_parity_fixture.py`, la definición del modelo que necesita el export (`prediccion/models/path_eta.py`);
  - **a `red/datos/`**: el espejo de `LABEL_LINE_MAP.json` se borra (la fuente pasa a ser `red/datos/`); `prediccion/label_map/` (herramientas para cuando cambia la flota).

  Lo que se mueve deja en `prediccion colectivos` un import del paquete `red`, no una copia.

## Fase 1 — La red

**F1.1 Paquete de datos.** Contrato en `docs/contratos/paquete.md` (ver "Contratos"). **Paquete v0**: armado con lo que existe hoy (export vigente de `prediccion colectivos/data/ml/export/`, recorridos y paradas de `proyectoconsola`, `LABEL_LINE_MAP.json`, calidad de `public/config/prediccion.json`), verificando que los recorridos del modelo y los de dibujo sean los mismos. Desde F1.6 los paquetes salen de `red/paquete/`.

**F1.2 `LABEL_LINE_MAP` en `red/datos/`.** Se hace en el corte (ver "Transición"); hasta entonces la fuente sigue en `proyectoconsola`. Fuente única de sufijo → línea, igual para entrenar y para servir, con `pending_label_work.json` y el ciclo `resolve_pending` / `promote_pending`. Se termina el espejo entre proyectos: `prediccion colectivos` lo lee de `bondi` por versión. Llega a la app y al caché solo dentro del paquete.

**F1.3 Recorridos y paradas en `red/datos/`.** Se hace en el corte, igual que F1.2. `line_shapes`, volcados de OSM, `official_ref`, paradas compartidas y su changelog. Fuente única para el modelo, el servicio de identificación de recorrido y la app. Incluye la capa propia de recorridos (ADR 0010): `recorridos_propios/` y su armado (base OSM + propios, con vigencias por fecha y chequeos de compatibilización) se mudan de `proyectoconsola` a `red/datos/` y `red/`, y la base OSM pasa a guardarse como volcados fechados; con eso, las mediciones y reentrenos de días pasados usan los recorridos vigentes en cada fecha. Un propio entra al paquete solo junto con el reexport del modelo (F1.8).

**F1.4 Contrato de recorrido del coche.** `docs/contratos/recorrido.md` (ver "Contratos", punto 3): forma del campo, cómo el servicio recibe el lote (red interna del Compose, nunca expuesto), tiempo máximo de respuesta por lote, versión. El parche de ramal de CuandoSubo no entra: efecto medido de no tenerlo, MAE del próximo coche en la banda 3–7 min 107 s contra 94 s, en las 12 líneas que cubría (6 días; ARQUITECTURA §5). El usuario aceptó lanzar sin el parche.

**F1.5 Paquete Python `red`.** Las reglas y la referencia de inferencia, movidas desde `prediccion colectivos` con sus tests (ver F0.4). `prediccion colectivos` pasa a importarlo por versión (`pip install` desde el tag de `bondi`) y registra la versión en datasets y corridas. Prueba de que no cambió nada: el pipeline y el replay de `prediccion colectivos` dan los mismos resultados con el paquete importado que con su código anterior, sobre un día fijo. El replay tiene que importar `red` en vez de sus copias fijadas en `prediccion/replay/pinned/` (la copia de `path_reference` ya difiere de la viva), si no la prueba no ejercita lo que se muda. Antes de abrir la ventana, el trabajo sin commitear de `prediccion colectivos` (replay, `prior_ramal`) tiene que estar commiteado. Riesgos y dependencias exactas (export que arrastra código del A3 y del tránsito, `ShapeIndex`/`ShapeGeo`, rutas fijas a `proyectoconsola`, espejo de `LABEL_LINE_MAP` que lee el grabador de CuandoSubo): `docs/porte.md` §2.1–2.2.

**F1.6 Armado del paquete en `red/paquete/`.** Del checkpoint al paquete publicado: export ONNX (con la verificación de la referencia contra el modelo entrenado, como hoy), archivos por línea con los recorridos de la fuente vigente (`proyectoconsola` hasta el corte, `red/datos/` después), fixture de paridad para el `core` (generado en CI, sin archivos grandes en `.gitignore`), validador (hashes, versiones de contrato, cada línea habilitada presente en el modelo, `stops_m` si el modelo los pide, colores, solo líneas 1–199, `LABEL_LINE_MAP` sin solapamientos de vigencia, **recorridos de dibujo idénticos a los del modelo**) y publicación en el almacenamiento de objetos. Base: `export_path_onnx.py`, `gen_path_parity_fixture.py`, `instalar_modelo.js`.

**F1.7 Servicio de identificación de recorrido v0** (`red/recorrido/`). Contenedor que importa el paquete `red` y aplica la asignación vigente tal cual (`geo_assign.py` y la regla de sentido `trailing_run` de `path_reference.py`): para cada coche, sus candidatos con `p` = 1/n entre los compatibles con sentido conocido, `sentido` y `d_m`. Es la misma lógica que hoy corre en la app, así que el producto arranca con la calidad actual (sin el parche de CuandoSubo). Las mejoras (prior de ramal, asignación probabilística) son versiones siguientes del mismo servicio. Prueba: replay de un día con el servicio contra la app actual, mismos grupos y candidatos. **Requisito de tiempo** (medido 2026-11-28: el código actual tarda 11,6 s por lote de toda la flota en la PC, ~23 s estimados en un vCPU de VPS, contra un tope de 10 s): proyectar solo el ping nuevo de cada coche y reusar las proyecciones de los pings ya vistos en lotes anteriores, vectorizar por línea en vez de recorrer coche por coche, y repartir las líneas entre los vCPU. Mismos resultados que la versión directa (test de equivalencia).

**F1.8 Paquete nuevo sin reentrenar.** Cuando cambian los recorridos (desvío, Trambus, corrección de OSM), un solo comando o un disparo de CI arma un paquete nuevo con los mismos pesos y los recorridos nuevos (export, verificación, validador, publicación), y el servidor lo activa. Lo que el 2026-11-27 se hizo a mano para la 42 pasa a ser este paso. Cuándo además hace falta reentrenar lo decide la investigación (ARQUITECTURA §11, ítem 0b).

## Fase 2 — Backend

**F2.1 Caché (`services/cache`).** `flota-historial` portado: una consulta a la API CABA por lote (60 s, protobuf global), historial por coche guardado en el servidor (**4 h**, decisión del usuario, 2026-12-08: el filtro de ramal usa la memoria del viaje anterior, 61 % de su ganancia con 2 h y 72 % con 4 h; antes «al menos 20 min»), publicado por línea y para toda la flota según el contrato del lote (último ping, recorrido y derivados; sin historial). Identifica con `packages/identificacion` y el `LABEL_LINE_MAP` del paquete activo. En cada lote pasa los coches al servicio de identificación de recorrido y adjunta `recorrido` antes de publicar; si el servicio no responde a tiempo, publica el lote sin `recorrido` (coches en el mapa, sin predicción) y alerta. **Dueño de la versión activa**: carga un paquete propuesto, espera a que el servicio de identificación de recorrido lo cargue, valida, y recién entonces cambia; cada lote dice su `paquete`. Sin CuandoSubo. Disponibilidad:
- reinicio automático y estado en disco (como hoy `estado.json.gz`);
- Cloudflare sirve el último documento bueno si el origen falla (`stale-if-error`);
- en el producto, con el caché caído o con datos de más de 3 min, la app muestra el último dato atenuado con su antigüedad, deja de anunciar ETA pasados `maxPingAgeS` y reintenta con espera creciente; nunca llama a otra fuente.

**F2.2 Servidor pago.** **No se contrata antes de hacer falta** (decisión del usuario, 2026-11-27: gastar lo mínimo). Durante la construcción el backend corre en VMagente, donde ya corre `flota-historial` con su túnel de Cloudflare; el objetivo 3 ("nada en la casa") vale para el producto con usuarios externos. Se contrata antes del primer usuario externo, del tamaño que den las mediciones de CPU y memoria de F1.6/F1.7 (y de la decisión abierta del ETA), eligiendo el plan anual más barato que alcance. Medido el 2026-11-28 (`docs/historial.md`): con el ETA en el teléfono, el servicio de identificación de recorrido de toda la flota usa ~0,4 vCPU de VPS y 160–300 MB, así que **alcanza un plan de 2 vCPU / 2,5 GB** para ≤ 100 usuarios; la CPU de la identificación de recorrido no crece con los usuarios (falta medir servir los archivos con 3.000). Candidato: RackNerd 2,5 GB KVM en el este de EE. UU. (USD 27,98/año, renueva igual; sin MCP, se opera por SSH), o el de 4 GB (USD 47,98/año) para tener margen. La distancia a Buenos Aires no importa (comparación en el doc «Servidor para bondi: opciones baratas con pago anual»). Cloudflare para estático, R2 y Access, posiblemente en plan gratis (a verificar). Un servidor chico con Docker Compose (caché, servicio de identificación de recorrido, API del laboratorio), Cloudflare delante, ningún puerto abierto más que el del proxy o túnel. Despliegue automático desde la CI al publicar una versión; nada que haya que hacer a mano. El producto web es estático (ADR 0002): sin funciones propias.

**F2.3 API del laboratorio (`services/lab-api`).** La vuelta directa a la API CABA (por agencia y global, como hoy `/api/vehicles` y `/api/fleet`), con la misma identificación y pidiendo el `recorrido` al mismo servicio de identificación de recorrido. Solo la usa el build del laboratorio, con acceso restringido (Cloudflare Access o una clave), para que nadie más consuma la cuota de CABA.

**F2.4 Monitoreo.** Chequeo de salud y ping diario (healthchecks), alerta con lote de más de 3 min, alerta con lotes sin `recorrido`, alerta si la API del laboratorio se usa mucho. **Coches sin línea en CABA** (pedido del usuario, 2026-11-27): el caché cuenta en cada lote los coches dentro del bbox de CABA cuyo sufijo no resuelve a una línea (pendiente o desconocido); si son más de 15 de forma sostenida (umbral de lotes seguidos a definir en la spec, para no alertar por un lote suelto), manda un email con los sufijos y la cantidad de coches de cada uno, una vez por día por conjunto de sufijos. Resolverlos sigue siendo el ciclo de `LABEL_LINE_MAP` (`proyectoconsola` hasta el corte, `red/datos/` después). Avisos por email; nada que renovar a mano.

**F2.5 Feriados.** El caché publica una vez por día el archivo de feriados (hoy `/api/feriados`, con ArgentinaDatos y la Ley 27.399); la app mantiene su respaldo en `localStorage`.

**F2.6 Métricas anónimas.** Para saber cuándo se llega a 3.000 usuarios activos por mes (condición de F9) y qué líneas se usan. Sin cookies ni datos personales: id aleatorio por instalación rotado cada mes y contador por día y línea en el caché, o la analítica sin cookies del CDN. Nada de ubicaciones crudas.

**F2.7 Términos de uso.** Anotar en una ADR, antes de monetizar: API Transporte CABA (uso comercial, límites de pedidos) y mapa base (hoy gris claro de ArcGIS sin key; alternativa sin dependencia: teselas vectoriales propias del AMBA en un archivo PMTiles, ADR 0005). ArgentinaDatos tiene respaldo local; sin riesgo.

**F2.8 Nombre, dominio e ícono.** Decisión del usuario, antes del primer usuario externo: las PWA instaladas, `localStorage`, permisos de ubicación y la verificación de Android quedan atados al dominio.

## Fase 3 — Frontend

**F3.1 Base (ADR 0001).** Vite + TypeScript + React + Tailwind + shadcn/ui en `apps/web`, con los dos builds. shadcn para la interfaz (hoja inferior con Drawer, diálogos, botones, chips, toasts, formularios). Mapa en Leaflet detrás de un componente imperativo (sin `react-leaflet`): las reglas de "sin parpadeo" (actualizar en el lugar, diff por clave, `setLatLng`) se conservan y React no redibuja marcadores.

**F3.2 `packages/core`.** La parte del punto del usuario de `core.js` (ajuste al recorrido, recorridos que sirven el punto, armado de entradas del ONNX, ETA, agrupado, textos, fila, chip, destino), `prediccion.js` (sin DOM), `servicio.js`, `pasos.js`, `avance.js` y `rumbo.js`, portados a TypeScript sin cambiar comportamiento. Los candidatos y el sentido de cada coche salen del `recorrido`. Paridad contra la referencia de `red/` (ajuste al recorrido y ETA de cada candidato, dado el `recorrido`), con el fixture que genera F1.6. Se quita lo de CuandoSubo (`ramalCsShapes`, `csDestinoTexto`). La vuelta a la API del laboratorio de `servicio.js` queda detrás de una opción que solo activa el laboratorio.

**F3.3 Sistema de diseño.** Tokens, modo claro y oscuro, áreas táctiles de 44 px, `prefers-reduced-motion`, axe sin violaciones, guía de textos es-AR (los vigentes: "Viene", "Puede venir", "ahora", "en cabecera"…). Define dónde puede ir un aviso (p. ej. pie del inicio) y dónde nunca (sobre el mapa, en la lista de predicción, en la hoja de una parada).

**F3.4–F3.6 Pantallas,** una por tarea: inicio; línea (mapa + hoja); predicción y parada. Cada una implementa su spec de F0.3. Los E2E portados son el contrato: se adaptan al arranque nuevo (servidor de prueba y caché falso), no a la implementación; los `data-testid` vigentes se mantienen. Un test que haya que cambiar de fondo se discute en la tarea.

**F3.7 Config remota única.** `config/app.json` con los interruptores (avance, reportes, destino, avisos, interruptores del laboratorio). Cada interruptor apagado deja la app exactamente como sin la función.

**F3.8 Laboratorio.** Puntos de extensión, consola (como ruta `/consola`, contra el caché y la API del laboratorio), "Pasó" completo con exportar, panel de diagnóstico por coche.

Fuera de esta fase: cambiar Leaflet por MapLibre. Solo si F2.7 lleva a teselas vectoriales propias y Leaflet no las maneja bien.

## Fase 4 — PWA (iOS primero)

**F4.1 Service worker** (`vite-plugin-pwa`): la app abre sin red (inicio, favoritas, último paquete); el paquete se guarda por versión y se cambia entero cuando el lote anuncia otro, nunca mezclando archivos de dos versiones; las posiciones nunca se cachean. Con versión nueva de la app, aviso y recarga al volver a abrir, nunca en medio de una predicción.

**F4.2 iOS.** Íconos PNG y `apple-touch-icon`, pantalla de arranque, `safe-area-inset` con la hoja inferior, pantalla "Instalar en tu iPhone", permiso de ubicación en modo instalado, `navigator.storage.persist()`. Probar en un iPhone real antes de cerrar la fase.

**F4.3 onnxruntime-web** desde el dominio propio, misma versión fija (1.24.3), guardado en el service worker.

Después (no en el plazo): notificaciones push ("avisame cuando falte 5 min"); en iOS solo con la PWA instalada.

## Fase 5 — Feedback, reportes y errores

**F5.1 "Reportar"** en la hoja de la línea y en cada fila: "este no pasó" (bondi fantasma), "pasó uno que no estaba" (bondi no anunciado), recorrido mal, parada mal o faltante, error de la app, sugerencia. Se adjunta el contexto que ya guarda "Pasó" (línea, punto, coche, lo mostrado, versión de app y de paquete) y un texto opcional. Va al backend con límite de pedidos y anti-spam del CDN. Sin cuenta de usuario.

**F5.2 Errores de la app** (`window.onerror`, promesas, fallas de ONNX) al mismo endpoint, agrupados por mensaje y versión.

**F5.3 Clasificación diaria:** agrupa reportes y errores (tipo, línea, parada, versión) y crea o actualiza GitHub Issues con conteos y ejemplos. Credencial de GitHub sin vencimiento manual.

**F5.4 Verdad de campo.** "Pasó" / "No pasó" del producto y el "Pasó" completo del laboratorio se suben al mismo backend (opción del usuario de la app). Se exportan en el formato que lee el replay de `prediccion colectivos` (vara de producto, ARQUITECTURA §5; corrección de hora, §11 ítem 6).

**F5.5 Política de privacidad:** qué se guarda, qué no (ubicación cruda, identidad), cuánto tiempo. La piden Play Store y los avisos.

## Fase 6 — Android

**F6.1 TWA** de la misma PWA (Bubblewrap/PWABuilder), `assetlinks.json` en el dominio, cuenta de Play Console (pago único), formulario de seguridad de datos con la política de F5.5.

**F6.2 Build automático.** Play exige subir el nivel de API objetivo cada año. Para que no sea manual: workflow que arma la TWA y la sube con la API de publicación de Play (cuenta de servicio sin vencimiento). Si no se puede automatizar del todo, se dice en la ADR 0004 como contra.

iOS App Store queda fuera: la PWA cubre iOS.

## Fase 7 — "Mejor bondi a destino" (sin transbordo)

Caso: el usuario está a ≤ 100 m de paradas de varias líneas que lo llevan a su destino X (fixture: Corrientes, líneas 124, 26, 24, 168, 71, 127 y 19, que van derecho pero algunos ramales doblan). La app recalcula todo el tiempo y le dice cuál tomar para llegar antes. Es el MVP del planificador de F8, con el mismo motor.

**F7.1 Buscador de destino.** Geocodificador de direcciones de CABA (ADR 0007), destino por toque en el mapa y por parada.

**F7.2 Spec y vara**, antes del código:
- **Área:** CABA. Líneas 1–199 que la recorren; la 148 no tiene recorrido y queda afuera.
- **Candidatos:** (línea, recorrido, parada de subida *b* a ≤ 100 m del usuario, parada de bajada *a* del mismo recorrido después de *b*, con caminata a X ≤ radio de llegada; a definir, 400 m de partida).
- **Costo por coche *v*:** `caminata(U→b) + espera + viaje(b→a) + caminata(a→X)`, caminata a 1,3 m/s (≈ 4,7 km/h, configurable), espera = `ETA_v(b) − caminata(U→b)`, viaje = `ETA_v(a) − ETA_v(b)` del mismo modelo. Si `ETA_v(b) − caminata(U→b)` < 60 s el coche es inalcanzable: perderlo es el error grave (llega antes de lo anunciado), no se recomienda correr. Coches fuera del horizonte útil: espera por frecuencia histórica de línea × hora × día, marcada como estimación.
- **Ramal:** un coche "te lleva" si todos sus candidatos del `recorrido` pasan por *a* (mismo criterio que "Viene"); si solo algunos, el costo es esperado según las `p` de sus candidatos. Las líneas que "a veces doblan" quedan con su riesgo explícito.
- **Criterios elegibles:** menos tiempo total (por defecto), menos caminata, menos combinaciones (en F7 siempre 0; existe para F8).
- **Recálculo:** en cada lote (≈ 60 s) y cuando el usuario se mueve > 20 m. Histéresis: la recomendación cambia solo si la nueva ahorra > 60 s (el error del modelo es ≈ 55 s).
- **Líneas:** todas las del modelo entran en la red (si falta una, el motor recomienda caminar o esperar cuando había un bondi mejor). La confianza sale de la calidad por línea del paquete; las líneas sin predicción usable usan frecuencia histórica marcada como estimación. La habilitación de la lista "Viene" sigue con su criterio aparte.
- **Vara:** replay sobre las grabaciones en el corredor fixture. En cada instante t, coche recomendado contra el oráculo (el alcanzable que llegó primero a X según los pings reales). Métricas: tiempo perdido contra el oráculo (mediana y P90), % de acierto, % de recomendaciones que no llegaron a X, cambios de recomendación por viaje. La corre `prediccion colectivos` en su replay, con la lógica del motor fijada como en la vara de producto.

**F7.3 Motor** en `packages/core`, puro, en el teléfono: pocas líneas por consulta, sin carga al servidor. Tests de comportamiento con escenarios del corredor fixture.

**F7.4 Pantalla de destino:** "¿A dónde vas?" desde el inicio y la línea; lista corta por el criterio elegido ("tomá el 24 en Corrientes y Callao, llegás 14:32") y el porqué cuando la recomendación cambia.

## Fase 8 — Transbordos (después del plazo)

Motor de rondas tipo RAPTOR sobre la red de paradas del paquete (el índice de paradas compartidas da los nodos de transbordo), con varios criterios a la vez (tiempo, caminata, combinaciones). Primer tramo con predicción en vivo; los siguientes con viaje del modelo y espera por frecuencia histórica. Se decide en su spec si corre en el teléfono o en el servidor.

## Fase 9 — Avisos (bloqueada hasta 3.000 usuarios activos por mes)

Condición medida con F2.6. Solo en los lugares de F3.3, detrás del interruptor de F3.7. Avisos web en la PWA y la TWA; revisar entonces la política de avisos web dentro de una TWA. Requiere F2.7 y F5.5.

## Fase 10 — Subte y tren (después)

El motor de F7/F8 se diseña con "modo de transporte" (parada, recorrido, fuente de ETA): sumar subte o tren es otra fuente en el paquete. Fuente probable: GTFS y pronósticos del subte de la API de Transporte de CABA.

## Fase 11 — Archivar `proyectoconsola`

Cuando el producto y el laboratorio cubren lo que hacía (F3.8) y sus datos ya viven en `red/datos/` (F1.2, F1.3): repo en solo lectura en GitHub, README con qué se portó, a dónde y qué se descartó (como `bondiradar`). Antes, el usuario exporta los "Pasó" guardados en su teléfono (el origen cambia). Los consumidores que todavía apunten a `proyectoconsola` (`prediccion colectivos`, `flota-historial` en VMagente, `route-map-watcher`) se repuntan a `bondi` o se apagan antes de archivar. `prediccion colectivos` no se archiva: sigue como investigación.

## Fase 12 — Notificaciones (después del plazo, salvo que el usuario la adelante)

Pedido del usuario (2026-11-27). Dos tipos, sobre una parada y una o varias líneas elegidas por el usuario:
- **"Salí ahora":** avisa cuando conviene salir para llegar a la parada antes que el coche: ETA del coche a la parada − tiempo de caminata ≤ margen. La caminata sale de la distancia entre la ubicación del usuario al suscribirse y la parada a 1,3 m/s, o de un tiempo que el usuario fija ("tardo 5 min"): con la app cerrada no hay ubicación en segundo plano (iOS no la da a una PWA). Anticipación mínima de 5–7 min para que el aviso sea útil y el error razonable; el valor exacto y el margen se fijan en la spec y se miden con el replay, sabiendo que el error grave es que el coche llegue antes de lo anunciado.
- **"Está por venir":** avisa cuando un coche que "Viene" queda a X min de la parada.

Dónde vive: en el servidor, porque con la app cerrada el teléfono no calcula nada. `services/notificaciones` guarda las suscripciones (parada, líneas, tipo, caminata, endpoint push; sin ubicación), evalúa cada lote solo para las paradas suscriptas con el mismo `packages/core` que usa la app (ETA con ONNX en Node; agrupa por parada y línea para no repetir cálculos) y manda Web Push con claves VAPID (no vencen). El costo crece con las suscripciones, no con los usuarios que miran la app. En iOS funciona solo con la PWA instalada; en Android, con la TWA. Depende de F2.2, F4.1 y F5.5 (las suscripciones entran en la política de privacidad). Vara: replay con suscripciones simuladas, % de avisos con los que el usuario habría llegado tarde y espera media en la parada.

---

## Decisiones (F0.2)

Estado (2026-11-27): aprobadas por el usuario 0001–0005 y 0008; 0006 aprobada con un cambio (el lote no lleva historial); 0007 aprobada como dirección, el detalle se decide en F7. Texto completo en `docs/adr/`.

| ADR | Decisión | Recomendación | Alternativa descartada y por qué |
|---|---|---|---|
| 0001 | Frontend | Vite + TS + React + Tailwind + shadcn/ui; Leaflet imperativo; `core` portado sin cambios de comportamiento | JS sin build: no permite shadcn ni las reglas de CI por partes |
| 0002 | Servidor | Un servidor pago con Docker Compose (caché, servicio de identificación de recorrido, API del laboratorio), Cloudflare delante; producto 100 % estático en un hosting que permita uso comercial | Workers + Durable Objects: hay que reescribir el escritor y el servicio de identificación de recorrido es Python; Vercel: el plan gratis no permite uso comercial y no resuelve el estado |
| 0003 | Límites y paquete | Todo lo de producción en `bondi`; la app consume y `red/` produce; cada regla una sola vez, en `red/`, importada por el servicio de identificación de recorrido y por la investigación; paquete inmutable por versión, con el servidor dueño de la versión activa | Producción en `prediccion colectivos`: hereda 1,9 GB de investigación, `legacy/` y código del A3, sin CI posible; repo productor aparte: la cadena paquete → recorrido → app no se prueba entera en una CI y los contratos se publican entre repos |
| 0004 | Android | TWA del mismo código | Capacitor o nativo: dos bases y releases por tienda |
| 0005 | Mapa base | Revisar términos de ArcGIS; si no sirve, teselas vectoriales propias del AMBA (PMTiles) | Teselas de OpenStreetMap: su política lo prohíbe para apps |
| 0006 | Identificación de recorrido (asignación y ramal) | Servicio de identificación de recorrido en `red/recorrido/` junto al caché: lee cada lote y devuelve `recorrido` por coche; reglas o modelo por dentro, sin que la app lo sepa; en el teléfono queda solo lo que depende del punto del usuario | Asignación portada al JS con paridad (lo de hoy): cada cambio de lógica obliga a portar código a la app (pasó con el contrato 2.3) |
| 0007 | Geocodificador | Normalizador de direcciones de la Ciudad (cubre CABA) | Nominatim público: su política no permite uso intensivo desde apps |
| 0008 | Producto y laboratorio | Una app, dos builds en dominios separados, puntos de extensión fijos, graduación con criterios | Dos bases: nadie sigue la diferencia y la deuda vieja queda; una sola app con "modo laboratorio" oculto: el código de prueba llega a todos los usuarios |

## Riesgos

- **Porte con rediseño en el medio.** Mitigación: ADR 0001 aprobada antes de F3, specs de F0.3 y E2E portados como contrato, `core` portado sin cambios, una pantalla por tarea.
- **El servidor es punto único de falla del producto** (decisión del usuario: si se cae, está caído todo). Mitigación: F2.1, F2.4. Si las caídas medidas lo piden, un segundo servidor completo, no una vuelta desde el producto.
- **Mover las reglas rompe la investigación.** Mitigación: F1.5 exige que el pipeline y el replay den los mismos resultados con el paquete `red` importado que con el código anterior, sobre un día fijo, antes de borrar la copia.
- **Más trabajo dentro del plazo.** La red (F1.2–F1.8) pasa a este roadmap. Es en su mayoría mover código que ya funciona; si el plazo aprieta, F1.2 y F1.3 pueden esperar (el paquete v0 sale de los archivos actuales), F1.5–F1.7 no.
- **Lanzar sin parche de ramal.** +13 s de MAE del próximo coche en las 12 líneas que cubría el de CuandoSubo, hasta que una versión del servicio de identificación de recorrido mejore la identificación de ramal. Aceptado por el usuario.
- **Caída o límites de la API CABA.** Ya pasó (2026-10-15 → 2026-11-10). Con el caché como único consumidor el volumen hacia CABA no crece con los usuarios. Plan de respaldo: README de `bondiradar`.
- **Calidad desigual entre líneas.** 22 líneas con aviso de calidad baja; es la prioridad máxima de la investigación (ARQUITECTURA §11, ítem 0). La app las muestra con aviso y el motor de F7 las pondera.
- **Sufijos sin resolver.** Coches de líneas AMBA con sufijo pendiente no aparecen en ninguna línea. Medir antes del lanzamiento cuántos de 1–199 se pierden por día; si es significativo, resolverlos antes de F6.
- **Mantenimiento manual escondido.** Toda tarea que deje algo para renovar a mano (token, certificado, build de tienda) lo dice en su spec como contra y propone cómo automatizarlo.
