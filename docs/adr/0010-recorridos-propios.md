# 0010. Recorridos: base OSM más una capa propia, con vigencias por fecha

**Estado: aceptada (2026-12-07, usuario).** La dirección (OSM como fuente primaria con una capa propia encima) es decisión del usuario del 2026-12-07; el primer caso, el 34A, se activó el 2026-12-07 por decisión del usuario, con este diseño: recorridos en `proyectoconsola` 271866e y modelo `path_v4_l1_s1_r20261207` activo en 28b051d, en producción desde el 2026-12-07. El 34A rige para todas las fechas (`vigente_desde` 0001-01-01, decisión del usuario 2026-12-07).

## Contexto

- Los recorridos del modelo, del servicio de identificación y de la app salen de relaciones de OpenStreetMap (`proyectoconsola/data/line_shapes/`, `shapeId` = id de la relación). Un recorrido que OSM no tiene no existe para la identificación, para el modelo ni para la verdad ex post.
- Línea 34. GCBA publica tres recorridos: A Palermo – Estación Liniers, B Ciudad Universitaria – Liniers y C Aeroparque – Liniers (Juan B. Justo S.A.T.C.I.): página de la línea, PDF «Cuadro tarifario noviembre 2026 Línea 34 Recorrido A» y el GeoJSON del mapa oficial (`epok`, features `034AIDA` / `034AVUELTA`, 13 km), en `arreglar OSM/fuentes_oficiales/34/` (`fuentes.txt`, `ramales.json`); el A figura en `arreglar OSM/ramales_oficiales_sin_osm.csv`. OSM solo tiene 34B (3877980 / 3877981) y 34C Trambus (16774104 / 16774109).
- En la calle (`prediccion colectivos`, `prediccion.replay.run.load_day` con las grabaciones completas, recorridos G1, 25 días con datos entre 2026-09-15 y 2026-10-14): de 9 751 salidas desde Liniers hacia el norte, 55 % gira en Palermo (Recorrido A), 22 % sigue por B, 18 % por C y 4 % se pierde antes del km 12 (B y C se separan en el km 13,8). El A va de 49 % a 78 % según el día. El fin del trazado oficial del A queda a 14 m del punto de giro observado (Bullrich y Libertador). Sin el 34A, la verdad ex post etiqueta el corto como 34B, los coches del corto suman el 73 % del bondi fantasma de la línea (`prediccion colectivos/experiments/caballitos/34/INFORME.md`) y el filtro de ramal pierde en las paradas después de Palermo (`experiments/ramal_bayes/v2/`).
- OSM Argentina no carga los fraccionados (servicios parciales de un ramal); esa discusión no se va a resolver. Hay además recorridos que faltan en OSM y recorridos que hay que corregir.
- OSM cambia (nodos, paradas, relaciones). Los recorridos ya cambiaron sin fecha: G1 hasta 2026-11-24, CABA rehecha desde OSM el 2026-11-26, recorridos que salieron y volvieron el 2026-12-05 (ARQUITECTURA §3, «Recorridos por fecha»). Un reentreno o una medición de días pasados necesita los recorridos vigentes en cada fecha (ROADMAP F1.3; ARQUITECTURA §3 y §11, ítem 0b).
- Precedente: `prediccion colectivos/osm_lines/add_fraccionados_39.py` derivó 39D/E/F (`shapeId` `frac_<relación>`) en el `line_shapes.json` legacy de 7 líneas; nunca llegó a `proyectoconsola/data/line_shapes/` y no tenía vigencia, evidencia ni chequeos contra OSM.

## Decisión

**Tres capas.**

1. **Base OSM:** volcado fechado de las relaciones `route=bus` (lo que hoy produce `line_shapes`: `points` por `stitch_ways`, `stops` por `build_stops`, `officialRef` del tag `official_ref`). Hasta el corte la base es `proyectoconsola/data/line_shapes/` sin los ramales `propio_*`; su historial de fechas está en `data/CHANGELOG_RECORRIDOS.md`. En `bondi/red/datos/` (F1.3) cada volcado se guarda con su fecha.
2. **Capa propia:** archivos fuente versionados en git, uno por recorrido: `recorridos_propios/<línea>/<id>.json`. Campos:
   - `id` estable propio con prefijo `propio_` (`propio_34A_ida`); nunca un id de relación OSM.
   - `linea`, `shortName`, `officialRef` (designación oficial, para el chip), `nombre`, `sentido`.
   - `tipo`: `fraccionado` (tramo de una relación OSM), `faltante` (no hay relación) o `correccion` (reemplaza a una relación OSM).
   - `estado`: `activo`, `retirado` o `en_osm` (OSM ya lo tiene). Un estado distinto de `activo` cierra la vigencia de la última versión.
   - `relacion_osm_madre` (obligatoria en `fraccionado` y `correccion`).
   - `evidencia`: `oficial` (documentos con ruta y URL) y `medicion` (fuente y cifras).
   - `versiones[]`, cada una con `vigente_desde` / `vigente_hasta` (inclusive; `null` = vigente), `geometria` (`origen`, documento, `puntos` `[lat, lon]`) y `paradas` (`relacion`, `ids` en orden, `corte` con el porqué, `propias`). Un cambio de trazado o de paradas es una versión nueva con el mismo `id`; las versiones no se superponen.
   - `historial[]`: fecha, cambio y motivo de cada cambio del archivo.
3. **Armado:** `line_shapes` = base + propios con una versión vigente en la fecha pedida, mismo esquema que `line_shapes/{N}.json` (`{name, shortName, officialRef?, shapeId = id, points, stops}`). Un `fraccionado` o `faltante` se agrega a los ramales de su línea; una `correccion` reemplaza a su relación base. Deja una huella (`armado.json`): fecha, hash de la base, hash y último commit de la capa propia, hash de la salida y el reporte de compatibilización. El manifest del modelo ya anota el commit de los recorridos con que se exportó (`reshaped_from.shapes_repo_commit`). El armado valida antes de escribir: esquema, `shapeId` únicos, paradas de los propios en orden y a ≤ 30 m de su geometría; con errores no escribe.

**Paradas de un propio:** tramo ordenado y contiguo (prefijo, sufijo o tramo) de la relación madre, guardado por id de nodo; el armado copia nombre y posición de la base vigente. Nunca se asocian paradas por cercanía geométrica. Una parada que no existe en OSM se declara en `paradas.propias` con su posición, nombre, fuente y la parada después de la cual va.

**Compatibilización** (cada vez que se arma, sin pasos periódicos: el armado corre cuando se baja OSM de nuevo, y un test de `proyectoconsola` falla si `line_shapes` no es el armado de su base con la capa propia):
- Conflicto, bloquea el armado: la relación madre ya no tiene el tramo de paradas guardado (falta una, otro orden o una intercalada); la geometría de la madre en el tramo usado se aleja más de 30 m del propio; la madre desapareció; una `correccion` cuya relación base ya no está.
- Aviso, no bloquea: un recorrido de la base de la misma línea a ≤ 30 m del propio en todo el trazado, en las dos direcciones de la comparación → candidato a `en_osm`. La decisión (cerrar la vigencia del propio y pasar a `en_osm`) la toma una persona con el reporte; el armado no la toma solo.
- Se informa en la salida del armado y en `armado.json` (`candidatos_en_osm`, `conflictos`).

**Vigencias por fecha:** el armado recibe la fecha. Las mediciones de días pasados usan la versión vigente en esa fecha de cada propio (y, desde F1.3, el volcado OSM vigente en esa fecha). Hasta F1.3 la base de días pasados sigue la tabla manual de ARQUITECTURA §3.

**Dónde vive:** antes del corte, `proyectoconsola/data/recorridos_propios/` con `lib/recorridos_propios.js` y `scripts/armar_recorridos.js` (fuente viva única; `bondi` no tiene una segunda copia). En el corte (F1.3) se muda a `bondi/red/datos/` con todo lo demás y el armado pasa a `red/`.

**Entrada a producción:** un propio entra a `line_shapes` y al paquete solo junto con el reexport del modelo (procedimiento actual de `proyectoconsola`; F1.8 en `bondi`), nunca solo: el 2026-11-25/27 la app dibujó el recorrido nuevo de la 42 que el modelo no tenía.

**Identificación y medición:** los propios son candidatos como cualquier recorrido: `geo_assign`, el servicio de identificación, el modelo (`export_path_onnx --reshape` los agrega a la tabla de shapes; el modelo no tiene parámetros por shape) y la verdad ex post los usan. Los ids no numéricos funcionan en todo el camino: `shape_id` es string en `red`, en el pipeline v2 (`prediccion/v2/shapes.py`), en el export y en `core.js`; `red.recorrido` ordena los numéricos primero y después los no numéricos en orden lexicográfico. Verificado el 2026-12-07 con el 34A: export, fixture de paridad (703 casos con `propio_34A_*`), `npm test` y E2E de `proyectoconsola`, `compatible_shapes` y `load_shape_stops` de `red`.

## Alternativas descartadas

- **Cargar los fraccionados en OSM:** OSM Argentina no los acepta; la discusión no se va a resolver.
- **Editar `line_shapes/{N}.json` a mano:** se pierde en el próximo refresco desde OSM, sin evidencia, vigencia ni aviso cuando OSM cambia.
- **Derivar como `add_fraccionados_39.py` (`frac_<relación>`):** el id depende de la relación OSM (cambia si OSM rehace la relación), no tiene vigencia ni evidencia, y asocia el corte de la geometría por el punto más cercano a una parada.
- **Paradas del propio por cercanía a su geometría:** contra la regla del proyecto (la pertenencia de una parada es la de la relación OSM).
- **Pasar a `en_osm` automáticamente:** un trazado parecido no prueba que sea el mismo servicio; el chequeo marca, una persona decide.

## Consecuencias

- Gana: recorridos que la calle hace y OSM no tiene entran con evidencia y fecha; la base OSM se puede refrescar sin perderlos; los conflictos con OSM aparecen solos al armar; las mediciones de días pasados pueden usar la versión de cada fecha.
- Cuesta: cada propio lleva evidencia y su corte explicado; cada conflicto se resuelve a mano cuando OSM cambia (es un cambio de datos, no un mantenimiento periódico); el contrato `recorrido.md` dice «`shape_id` ascendente (comparación numérica)» y hay que precisarlo para ids no numéricos (como ya ordena `red.recorrido`); `paquete.md` describe `official_ref` como tag de OSM y para un propio sale de la capa propia. Los dos cambios de contrato quedan para el usuario.
- Riesgo: la geometría oficial puede no coincidir con la calle (en el 34A: mediana 2,8–2,9 m y p95 7,7 m contra el tramo común de 34B; máximo 51,5 m solo en el punto de inicio en Liniers, que la relación OSM no recorre); una parada de la madre que el propio sí hace y el documento oficial no muestra queda afuera (en el 34A, «Hipódromo» de la vuelta, a verificar con verdad de campo).
- Mantenimiento manual: ninguno periódico. Revisar el reporte cuando el armado da conflicto o candidato a `en_osm`, que pasa solo cuando cambia OSM.

## Árbol de justificación (decisión del usuario, 2026-12-15)

Reemplaza, para los propios nuevos, lo dicho arriba sobre la geometría oficial (el 34A, con geometría epok, es anterior). Lo que importa es mapear los recorridos que se hacen en la calle: los epok pueden estar viejos y los recorridos oficiales incompletos. Cada archivo propio recorre estos puntos, en orden, en `evidencia` y en `historial`:

1. **El ramal existe oficialmente** (página GCBA, CNRT, epok, cuadro tarifario). Que un ramal oficial no tenga recorrido no alcanza para cargarlo.
2. **Se hace en la calle** (lo más importante): trazas GPS de los viajes que lo recorren, repetidas en días y coches distintos, y con volumen (porcentaje de los viajes de la línea). Si los coches que CuandoSubo etiqueta con ese ramal no hacen ese trazado, no se carga.
3. **Si es fraccionado:** geometría y paradas = tramo de la relación OSM madre (`relacion_osm_madre`), como 39D/E/F, 132C y 12B.
4. **Si no es fraccionado** (faltante, o `correccion` de una relación OSM que no calza con la calle): geometría de CuandoSubo (`stops-for-route`), si existe y coincide con las trazas; el epok, solo como última opción. Un reemplazo se justifica por la coincidencia con la calle, no por la fuente.
5. **Si no es fraccionado y CuandoSubo tiene paradas:** todas las paradas de CuandoSubo, en `paradas.propias` con id de parada y ruta de CuandoSubo como fuente.

Nombre: código oficial número+letra (`officialRef`); si no hay, el de OSM.

Evidencia extra que se anota cuando existe: coherencia etiqueta–traza (viajes que CuandoSubo marca con el ramal y quedan más cerca de otro trazado), paradas a ≤ 30 m de la geometría y en orden, fecha desde la que aparece en los datos (`vigente_desde`), y como pista no concluyente el cambio de estructura de CuandoSubo de julio 2026 en líneas nacionales. Expresos y semirrápidos con el mismo trazado que otro ramal quedan afuera.

Primeros casos: 177A (`correccion` de 19567968/19785776) y 177B (`faltante`), geometría y paradas de CuandoSubo 727_520–523: los viajes 177B calzan 95,4 % de sus pings con CuandoSubo contra 79,7 % con OSM (97,7 / 43,5 % en el tramo donde A y B difieren; `prediccion colectivos/experiments/ramales_cs_traza/177/`). Una `correccion` guarda la relación reemplazada en `data/recorridos_propios/base_reemplazada.json`, que el armado vuelve a sumar a la base para poder rearmar sobre su propia salida (proyectoconsola f6deea7).

**La capa propia manda sobre la base** (decisión del usuario, 2026-12-15): un refresco de OSM no reemplaza una `correccion` ni ningún propio. Si OSM trae de nuevo o cambia la relación corregida, el armado sigue usando el propio y lo informa como aviso para revisión; pasar a la versión de OSM (cerrar la vigencia del propio, `estado: en_osm`) solo se hace con justificación de que OSM corrigió el trazado (coincidencia con la calle), y la decide una persona. Si no se justifica, se rechaza el cambio de OSM.

## Tareas que dependen de ella

F1.3 (la capa propia y el armado se mudan a `red/datos/` y `red/`; base OSM como volcados fechados), F1.6 / F1.8 (el paquete se arma con `line_shapes` armado y nunca sin reexport del modelo), fila «Fraccionados y recorridos propios de todas las líneas». En `prediccion colectivos`: ARQUITECTURA §3 («Recorridos por fecha») y §11 (ítems 0b y 15).
