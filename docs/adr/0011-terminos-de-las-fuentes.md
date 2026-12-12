# 0011. Términos de uso de las fuentes

**Estado: propuesta (2026-11-30), pendiente de aprobación del usuario**

Cierra la verificación que dejaron abierta la ADR 0002 (API Transporte CABA) y la ADR 0005 (mapa base), tarea F2.7. No reemplaza a ninguna: si se aprueba, la 0005 queda cumplida y se le anota la fecha; la parte del mapa que cambia (pasar a teselas propias) ya estaba prevista ahí.

## Contexto

El producto sale con datos de cuatro fuentes externas y planea publicidad a partir de 3.000 usuarios activos por mes (F9) y publicación en Play Store. Es uso comercial. Hasta hoy ninguna fuente se había leído en sus términos. Esta ADR lee las fuentes primarias (términos, licencias y fichas oficiales) consultadas el **2026-11-30**; lo que no se pudo leer o no está publicado se marca **[a confirmar]**.

Qué usa el proyecto, según `docs/`:

- **Posiciones de colectivos:** protobuf `vehiclePositions` de `apitransporte.buenosaires.gob.ar`, con `client_id` y `client_secret`. Un solo consumidor, el caché (ADR 0002), un pedido por lote de 60 s; lo que ven los usuarios son lotes procesados servidos desde nuestro caché.
- **Mapa base:** teselas raster «World Light Gray Base» de Esri (`services.arcgisonline.com`), sin key (`docs/specs/mapa.md`).
- **Recorridos y paradas del paquete:** no salen del GTFS estático de BA Data. Salen de OpenStreetMap: `shapeId` es el id de una relación OSM y `stops[].id` el id de un nodo OSM (`docs/specs/recorridos-paradas.md`, `docs/contratos/paquete.md`). **Esto no figuraba en el roadmap como fuente a verificar y la ODbL de OSM se aplica al paquete** (ver abajo).
- **Feriados:** ArgentinaDatos más la Ley 27.399 (F2.5).
- **GTFS estático de BA Data:** el proyecto no lo consume. `BabusNova/amba-gtfs` (repo de terceros, no revisado) aparece solo como origen de una regla de líneas 1–199 (`docs/historial.md`). Se revisó igual la licencia del dataset oficial por si se lo sumara más adelante (F10).

## Qué permite y qué no cada fuente

Veredicto para el uso comercial (app con avisos): **sí**, **no** o **condicionado**.

| Fuente | Licencia / términos (cita corta) | Uso comercial | Atribución | Límites | Redistribuir lo derivado | Veredicto |
|---|---|---|---|---|---|---|
| **API Transporte CABA** (`apitransporte`) | La ficha en BA Data (`data.buenosaires.gob.ar/dataset/api-transporte-publico`) declara **CC-BY-2.5-AR**. La CC BY 2.5 AR permite copiar, redistribuir y adaptar «para cualquier propósito, incluso comercialmente». Los términos de buenosaires.gob.ar solo repiten que los contenidos van bajo esa licencia; no hablan de la API, de tokens ni de límites. | Permitido por la licencia CC BY. Los términos de las credenciales **no están publicados** en lo que pude leer. **[a confirmar]** | Dar crédito, enlazar la licencia, indicar que se hicieron cambios (nuestros lotes son una adaptación) y no sugerir aval del Gobierno. | **No hay límites publicados.** La portada de la API pide registrarse para obtener tokens y no dice más. **[a confirmar]** | Permitido por CC BY (adaptaciones y redistribución, sin restricciones adicionales). | **Condicionado** (ver riesgos: estado suspendido, API 2.0, tokens) |
| **Esri World Light Gray Base** (teselas raster sin key) | Ficha del servicio: «licensed under the Esri Master License Agreement». Los términos web de Esri: Esri puede «change, alter, or discontinue» los servicios gratuitos en cualquier momento; el uso «noncommercial» es el que no genera ingresos, y el comercial requiere licencia y pago. Nada de lo que leí autoriza explícitamente el acceso sin cuenta ni key para una app pública. | **No** para una app con avisos sin un plan pago o un acuerdo con Esri. Para la app gratis sin avisos, no hay concesión escrita. | «Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS user community» (según la ficha). Esri exige atribución «in all applications that use Esri technology». | No publicados para el acceso sin key. Cobertura hasta el nivel 16 en Sudamérica. | No aplica (es un servicio de teselas, no se redistribuye). | **No** para monetizar. **No recomendado** ni siquiera para el lanzamiento. |
| **tile.openstreetmap.org** | Política de teselas de la OSMF: los servidores «are funded by donations and sponsorship, and capacity is limited»; sin SLA; el acceso puede bloquearse sin aviso; «commercial services … access may be withdrawn at any point»; pide usar «an alternative OSM-derived service, or run your own». | Tolerado con condiciones, sin garantía; la propia política desaconseja depender de él en un servicio comercial. | OSM visible en el mapa. | Sin cifras; User-Agent propio por app; no precargar ni uso sin conexión; no saltear cachés. | n/d | **No** (por política y por falta de garantía; **no es una prohibición absoluta para apps**: ver corrección más abajo) |
| **OpenStreetMap (datos)** | ODbL 1.0. «You are free to copy, distribute, transmit and adapt our data, as long as you credit OpenStreetMap and its contributors.» | Sí | «© OpenStreetMap contributors» con enlace a `openstreetmap.org/copyright` (que deja claro que es ODbL). | Ninguno sobre los datos. | **Share-alike:** si se usa públicamente una versión modificada de la base, hay que ofrecerla bajo ODbL. Una obra producida (un mapa renderizado) solo exige atribución. | **Sí**, con atribución y con el paquete de recorridos y paradas declarado ODbL |
| **Protomaps (teselas OSM en PMTiles)** | Las compilaciones diarias (`maps.protomaps.com/builds`) se distribuyen como «ODbL Produced Work, OpenStreetMap attribution required». Código BSD/ODbL. `LICENSE_DATA.md` lista las demás fuentes: OSM, osmdata.openstreetmap.de (ODbL), Natural Earth (dominio público), y, solo si se muestran, ESA WorldCover (CC BY 4.0) e íconos Mapzen (MIT). | Sí | «© OpenStreetMap» (Protomaps pide, pero no exige, citar el proyecto). Si no se muestra landcover, no hace falta citar ESA. | Ninguno: es un archivo propio. | Sí, servido por nosotros. | **Sí** |
| **Cloudflare R2** (donde se serviría el PMTiles) | Capa gratis mensual: 10 GB de almacenamiento, 1 millón de operaciones clase A, 10 millones clase B; egreso gratis. Pago: USD 0,015/GB-mes y USD 0,36 por millón de clase B. La restricción de la CDN sobre «video or a disproportionate percentage of pictures, audio files, or other large files» manda a servir archivos grandes por la plataforma de desarrolladores (R2/Workers). | Sí | n/d | Los de la capa gratis; ver costo abajo. | n/d | **Sí** (la cláusula de R2 en sí **[a confirmar]**, ver abajo) |
| **OpenFreeMap** | Sitio oficial: uso comercial «Yes», sin registro ni key, «no limits». Condiciones: «I don't offer SLA guarantees»; los términos dicen que puede discontinuarse «at any time without notice»; se sostiene con donaciones. | Sí, sin garantía | OpenFreeMap, OpenMapTiles y OSM. | Sin tope declarado. | n/d | **Descartada como dependencia** (un solo mantenedor, sin SLA; sirve de parche, no de base) |
| **CARTO Basemaps** | Sitio oficial: key pedida por email, gratis hasta 1 millón de pedidos por mes en uso comercial; USD 500/mes hasta 10 millones. | Sí, con key y tope | «© OpenStreetMap contributors, © CARTO» | 1 M/mes gratis comercial | n/d | **Descartada**: key y tope que crece con los usuarios |
| **ArgentinaDatos** (feriados) | Código bajo MIT, que «cubre el programa» y no los datos. «Uso de los datos»: sin tope numérico de consultas, se recomienda una copia local y no repetir consultas en bucle; **«una publicación que use estos datos tiene que citar el servicio»**. Aviso legal: no garantiza precisión ni vigencia, el servicio puede interrumpirse sin aviso. | No dice nada sobre uso comercial **[a confirmar, riesgo bajo]** | Citar «ArgentinaDatos, argentinadatos.com». | Sin tope. Una consulta por día desde el caché (F2.5) está muy por debajo de lo que piden. | n/d | **Sí, condicionado a citar** |
| **GTFS estático de BA Data (colectivos)** | Dataset `colectivos-gtfs`: licencia **CC-BY-2.5-AR**, la misma de arriba. Aviso en la ficha: «todos los datasets con Formato API y GTFS, están suspendidos. Se encuentran en revisión y corrección». | Permitido por CC BY | Igual que la API. | n/d | Permitido por CC BY | **No se usa hoy.** Si se usa (F10), condicionado igual que la API |

Fuentes consultadas (todas el 2026-11-30):

- API Transporte, portada: https://api-transporte.buenosaires.gob.ar/ y página oficial https://buenosaires.gob.ar/infraestructura/movilidad/api-transporte
- Ficha del dataset de la API: https://data.buenosaires.gob.ar/dataset/api-transporte-publico
- Ficha del GTFS de colectivos: https://data.buenosaires.gob.ar/dataset/colectivos-gtfs
- Términos y condiciones de buenosaires.gob.ar: https://buenosaires.gob.ar/terminos-y-condiciones
- Licencia CC BY 2.5 AR: https://creativecommons.org/licenses/by/2.5/ar/
- Esri, ficha de «World Light Gray Base» (licencia, mature support, retiro): https://www.arcgis.com/home/item.html?id=ed712cb1db3e4bae9e85329040fb9a49 (datos leídos de `https://www.arcgis.com/sharing/rest/content/items/ed712cb1db3e4bae9e85329040fb9a49`, modificada por última vez el 2026-02-17) y descripción del servicio en `https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer`
- Términos web de Esri: https://www.esri.com/en-us/legal/terms/web-site-service
- Atribución en Esri: https://developers.arcgis.com/esri-leaflet/terms-of-use/
- Política de teselas de OSM: https://operations.osmfoundation.org/policies/tiles/
- Derechos de autor de OSM y ODbL: https://www.openstreetmap.org/copyright y https://opendatacommons.org/licenses/odbl/summary/
- Guía de la comunidad de la licencia OSMF: https://osmfoundation.org/wiki/Licence/Community_Guidelines
- Protomaps, descargas: https://docs.protomaps.com/basemaps/downloads; hosting en Cloudflare: https://docs.protomaps.com/deploy/cloudflare; licencias de datos: https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md
- Cloudflare R2, precios: https://developers.cloudflare.com/r2/pricing/; términos de servicios de aplicación: https://www.cloudflare.com/service-specific-terms-application-services/
- OpenFreeMap: https://openfreemap.org/ y https://openfreemap.org/tos/
- CARTO: https://carto.com/basemaps
- ArgentinaDatos: https://argentinadatos.com/docs/uso, https://argentinadatos.com/docs/legal

Sin poder leer: la nota de Esri «Sunsetting Legacy Basemaps» (403 al bot) y la página de precios de ArcGIS (vacía para el lector). No se evaluaron Mapbox, MapTiler ni Stadia: todos piden cuenta y key, y quedan fuera por la misma razón que CARTO.

## Riesgos

1. **API Transporte, estado «suspendido».** Las fichas de BA Data de la API y del GTFS dicen, al 2026-11-30: «todos los datasets con Formato API y GTFS, están suspendidos. Se encuentran en revisión y corrección. Una vez reanudado el servicio se informará a la comunidad». La API respondió en las mediciones del proyecto (2026-11-27, `docs/historial.md`), así que el aviso y la realidad no coinciden. La página oficial de la API agrega que hay una **versión nueva en desarrollo** y que la actual «puede estar desactualizada o contener imprecisiones». Puede cambiar el formato, el host o las credenciales sin aviso. La API ya cayó del 2026-10-15 al 2026-11-10 (ADR 0002). Mitigación: el caché es el único consumidor (ADR 0002) y todo el parseo está en `services/cache`, así que un cambio de formato toca un solo lugar.
2. **API Transporte, términos de las credenciales sin publicar.** La licencia CC BY alcanza los datos publicados como «dataset»; no encontré texto de condiciones del `client_id`/`client_secret`: si se pueden revocar, si hay tope, si un uso comercial las invalida. No se puede resolver leyendo. Tampoco sé si los tokens vencen: si hubiera que renovarlos a mano cada tanto, sería un **motivo de descarte** para esta fuente, según la regla del proyecto (nada que renovar a mano). La existencia de la página «recupera tu token» sugiere que no vencen; sin confirmar.
3. **Volumen hacia CABA.** Un pedido por minuto desde un solo servidor (≈ 1.440 por día) no crece con los usuarios, así que cualquier tope razonable alcanza. Es la mejor defensa de esta fuente y ya está decidida (ADR 0002).
4. **Esri.** Es un servicio «in mature support; no longer updated» desde julio de 2021 que «will retire in December 2029» según su ficha; Esri lo reemplaza por un servicio vectorial que pide cuenta de desarrollador y key. Es decir: aunque los términos sirvieran, habría que migrar antes de fines de 2029, y no hay promesa de que el acceso sin key dure hasta entonces. Aparte, el acceso sin key no figura en ninguna concesión que pude leer, y para una app con avisos Esri se reserva decidir si el uso es comercial. El tope de uso sin key no está publicado.
5. **OSM en el paquete (ODbL).** Recorridos y paradas son datos derivados de OSM. Se publican a todos (el paquete es estático y descargable), así que la atribución y la oferta bajo ODbL de la base derivada **se aplican desde el primer usuario**, no solo al monetizar. Es barato de cumplir: separar los archivos de recorridos y paradas dentro del paquete, declararlos ODbL y enlazarlos desde la pantalla de fuentes. Los modelos, el ETA y el estado de coches no son una base derivada de OSM (son bases independientes: «collective database» en la guía de la OSMF); eso conviene que lo confirme alguien con criterio legal **[a confirmar]**.
6. **Origen de otros datos del paquete.** `color` de las líneas, `shortName` y las agencias vienen de archivos de `proyectoconsola` y de `LABEL_LINE_MAP.json`, cuyo origen original no está documentado en lo que leí. La spec de recorridos dice que no se vuelve a consultar «OSM ni CuandoSubo», lo que sugiere que parte de los datos originales vino de CuandoSubo (un tercero, con key). **[a confirmar]** que ningún dato del paquete publicado viene de una fuente con términos propios; si el `color` viene de CuandoSubo, hay que regenerarlo desde OSM (`colour` del tag) o de otra fuente abierta antes de lanzar.
7. **ArgentinaDatos.** Riesgo bajo: sin garantía, puede interrumpirse sin aviso; el roadmap ya tiene respaldo local (F2.5) y la Ley 27.399. Obliga a citar el servicio.
8. **El PMTiles envejece frente a OSM** (ADR 0005, contra explícita). No rompe nada si se queda viejo: las calles cambian despacio y la app dibuja encima. Ver la decisión abajo.

## Decisión propuesta

### Antes del primer usuario externo (F2.2 / F3.1 / F5)

1. **Mapa base propio: pasar de Esri a teselas vectoriales del AMBA en un archivo PMTiles**, servido desde Cloudflare R2 (con el dominio propio delante, para que sea cacheable; el almacenamiento y los pedidos caben en la capa gratis, a medir). Es lo que ya prevé la ADR 0005 si Esri no sirve, y Esri no sirve para monetizar. Se hace antes del lanzamiento y no después, por tres razones: es una migración que de todos modos hay que hacer antes de fines de 2029; Esri no ofrece una concesión escrita ni siquiera para el uso gratuito; y migrar con usuarios y avisos ya funcionando cuesta más.
   - Origen del archivo: extracto del AMBA (rectángulo que cubra el AMBA) de las compilaciones diarias de Protomaps con `pmtiles extract`, y no teselas de `tile.openstreetmap.org` (descartada por su política) ni dependencias en línea de terceros (OpenFreeMap, CARTO: descartadas arriba). El nivel máximo y el tamaño **se miden en F3.1**; cada nivel de zoom duplica el tamaño aproximadamente (según la doc de Protomaps).
   - Hay que servir también los **glifos (fuentes) y el sprite** del estilo desde el mismo R2; sin eso el mapa vectorial no dibuja rótulos. Se ve en F3.1.
   - Si Leaflet no maneja bien las teselas vectoriales, se reabre MapLibre (ADR 0001, ya previsto en la 0005; F3.1 lo decide con una prueba).
   - **Regeneración sin trabajo manual:** una CI programada (trimestral, por ejemplo) rehace el extracto y lo sube a R2 con un nombre versionado; si falla, el archivo viejo sigue sirviéndose y un chequeo de salud (F2.4) avisa por email. Si la CI no llega a ser confiable (la doc de Protomaps avisa que las URL de las compilaciones «may change»), la salida es **dejar el archivo congelado**: un mapa de calles de hace un año sirve igual. Ninguna de las dos variantes exige apretar un botón; la segunda no exige nada.
2. **Consulta escrita al Gobierno de la Ciudad por la API Transporte** (ver preguntas abajo). Se manda antes de lanzar; no se espera la respuesta para lanzar la versión gratis y sin avisos, porque la licencia publicada (CC BY) ya lo permite, pero queda registrada la fecha y la respuesta.
3. **Pantalla «Fuentes y licencias»**, accesible desde ajustes y desde el pie del mapa, con el texto de abajo. Se enlaza desde la política de privacidad (F5.5) y desde la ficha de Play Store.
4. **Atribución sobre el mapa**, siempre visible y sin ocultarse tras un botón: «© OpenStreetMap contributors» enlazado a `https://www.openstreetmap.org/copyright`, en la esquina inferior derecha del mapa, como hoy (`mapa.md`), más «Protomaps» con enlace (no es obligatorio; se pone porque lo pide el proyecto). La pantalla de fuentes lleva el texto completo.
5. **Paquete: recorridos y paradas declarados ODbL**, en archivos separados dentro del paquete, con un campo en `fuentes` del manifest que lo diga (esto es un cambio al contrato `paquete.md`, lo hace F1.x, no esta ADR). Confirmar el origen de `color`, `shortName` y agencias (riesgo 6).
6. **Texto de «no oficial»:** la app no es del Gobierno de la Ciudad ni de la Secretaría de Transporte y no tiene su aval (la CC BY lo exige: «no sugerir aval»).
7. **Citar ArgentinaDatos** en la pantalla de fuentes.

Texto propuesto para la pantalla «Fuentes y licencias» (es-AR, a ajustar en F3.3):

> **Posiciones de colectivos:** Gobierno de la Ciudad de Buenos Aires, API Transporte, licencia Creative Commons Reconocimiento 2.5 Argentina. Los datos se procesan en nuestro servidor para calcular llegadas; no es una aplicación oficial ni cuenta con el aval del Gobierno de la Ciudad.
> **Recorridos y paradas:** © colaboradores de OpenStreetMap, licencia ODbL (`openstreetmap.org/copyright`). Los recorridos y paradas de esta app se pueden descargar en `<enlace a los archivos del paquete>` bajo la misma licencia.
> **Mapa:** Protomaps, © colaboradores de OpenStreetMap.
> **Feriados:** ArgentinaDatos (`argentinadatos.com`) y Ley 27.399.

### Antes de monetizar (F9, a partir de 3.000 usuarios activos por mes)

1. **Respuesta del Gobierno de la Ciudad sobre uso comercial de la API Transporte, o la decisión del usuario sin respuesta.** Si la respuesta limita el uso comercial, F9 queda bloqueada hasta resolver. Si no responden en un plazo razonable, la licencia CC BY publicada es la base y el usuario decide si monetiza con ese respaldo.
2. **Releer el estado de la API** (suspensión, versión 2.0, ficha de BA Data) y los términos de las credenciales. Reabre esta ADR si cambiaron.
3. **Esri ya no está en el producto** (punto 1 de arriba). Sin plan que renovar.
4. **Verificar que los avisos no tapan atribuciones** y que la pantalla de fuentes sigue siendo accesible (F3.3 define dónde no puede haber avisos: sobre el mapa).
5. **Política de privacidad (F5.5)** y la de la red de avisos (F9), fuera del alcance de esta ADR.

### Preguntas para la consulta al Gobierno de la Ciudad

Para el Ministerio de Infraestructura, Secretaría de Transporte, Dirección General Transporte Colectivo de Pasajeros (publicador de la API en BA Data), por el canal de contacto de BA Data o el de la API **[a confirmar cuál es el canal vigente; no encontré un correo específico en la página oficial, que solo da el 147 como contacto general]**:

1. ¿Las posiciones de la API Transporte se pueden usar en una aplicación comercial (con publicidad) y redistribuirse procesadas (ETA calculado, posiciones desde un caché propio) a muchos usuarios, con la atribución de la CC BY 2.5 AR?
2. ¿Hay un tope de pedidos por minuto o por día por `client_id`? Nuestro uso es un pedido por minuto desde un único servidor.
3. ¿Las credenciales vencen o hay que renovarlas? ¿Qué las revoca?
4. ¿La API actual va a ser reemplazada por la versión 2.0, con qué fecha y con qué aviso a quienes la consumen? ¿Por qué las fichas de BA Data dicen «suspendidos»?

## Alternativas descartadas

- **Seguir con Esri sin key:** sin concesión escrita ni siquiera gratis; el uso comercial requiere licencia paga; el servicio está en retiro hasta fines de 2029. Descartada por riesgo legal y por obligar a migrar de todos modos.
- **Pasar a la key de Esri (ArcGIS Location Platform):** pide cuenta y key de desarrollador, y la capa gratis y su cláusula comercial no se pudieron leer (la página de precios no cargó). Si la key o la cuenta exigieran renovarse, sería motivo de descarte. **[a confirmar]** solo si el usuario quisiera reabrirla.
- **`tile.openstreetmap.org`:** capacidad limitada, sin SLA, acceso retirable sin aviso, sin garantía para servicios comerciales (política de la OSMF). Corrección a la ADR 0005 y a `docs/specs/mapa.md`: dicen que la política «las prohíbe para apps». La política vigente **no prohíbe las apps** (pide un User-Agent propio por app y no usar precarga ni offline), pero desaconseja depender de ese servidor para un servicio comercial y avisa que puede bloquear. La conclusión no cambia; conviene corregir la frase al aprobar esta ADR.
- **OpenFreeMap:** gratis, sin key y con uso comercial permitido, pero sin SLA, sostenido por donaciones y con permiso para cerrar sin aviso. Sirve de parche momentáneo, no de base.
- **CARTO Basemaps:** pide key (por email) y tiene un tope de 1 millón de pedidos por mes en uso comercial, que crece con los usuarios.
- **Servir las teselas desde el servidor del Compose en vez de R2:** el servidor es chico y el archivo se lee por rangos; R2 con Cloudflare delante lo saca del servidor. Si R2 se descartara, el PMTiles se sirve igual desde el servidor detrás de Cloudflare.

## Consecuencias

- Gana: el mapa deja de depender de un tercero que puede retirarlo; no hay key, cuenta ni cuota; la atribución de OSM y ODbL queda resuelta de una vez; el producto sale con las fuentes en regla y con la consulta hecha.
- Cuesta: trabajo de F3.1 (extracto, estilo, glifos, sprite, posible MapLibre); hosting en R2 (capa gratis; fuera de ella, centavos: USD 0,015 por GB-mes y USD 0,36 por millón de lecturas no cacheadas); una pantalla de fuentes.
- Costo estimado en R2: **[a medir en F3.1]**. Una vista de mapa hace varios pedidos de rango (directorio más teselas); a la capa gratis de 10 millones de lecturas por mes se llega recién con muchos miles de usuarios si Cloudflare cachea delante.
- Riesgo: la API Transporte sigue siendo una dependencia sin garantía escrita, hoy anunciada como «suspendida» y con versión nueva en camino. Es el riesgo principal y no tiene alternativa: no hay otra fuente de posiciones. Mitigación: único consumidor, parseo aislado, consulta escrita, fecha registrada.
- Mantenimiento manual: **ninguno**. El PMTiles puede quedar congelado; la regeneración, si se hace, es CI programada con aviso. Las credenciales de CABA pueden requerir renovación: **[a confirmar]**; si la exigieran, se escala como contra explícita y se vuelve a esta ADR.

## Tareas que dependen de ella

F2.7 (se cierra al aprobarla), F3.1 (mapa), F3.3 (lugar de la pantalla de fuentes y de la atribución), F5.5 (política de privacidad enlaza las fuentes), F9 (avisos: requiere el punto «Antes de monetizar»), F10 (si se usa GTFS estático o el subte). Al aprobarla se actualiza la ADR 0005 («Resultado de la verificación»), `docs/specs/mapa.md` (teselas y atribución) y la fila F2.7 del roadmap.

## Checkpoint

Hecho el 2026-11-30:

- Leídas en fuente primaria: ficha y licencia de la API y del GTFS en BA Data, términos de buenosaires.gob.ar, CC BY 2.5 AR, ficha y términos de Esri, política de teselas de OSM, ODbL, Protomaps, R2, OpenFreeMap, CARTO, ArgentinaDatos.
- Hallazgos que cambian supuestos del roadmap: (1) las fichas de BA Data dicen que la API y el GTFS están «suspendidos»; (2) Esri retira el servicio en 2029 y no da concesión sin key; (3) la política de OSM no prohíbe las apps, desaconseja el servicio; (4) recorridos y paradas son datos de OSM, con ODbL desde el primer usuario; (5) ArgentinaDatos obliga a citar.

Falta:

- **Aprobación del usuario** de esta ADR.
- **[a confirmar]** Términos de las credenciales de la API Transporte (uso comercial, tope, vencimiento, revocación) y canal de contacto vigente: preguntar a la Secretaría de Transporte / BA Data (preguntas arriba). No se registró ni se pidió nada a ningún servicio.
- **[a confirmar]** Estado real de la API frente a la nota de «suspendida» y fecha de la versión 2.0: misma consulta.
- **[a confirmar]** Origen de `color`, `shortName` y agencias del paquete (posible CuandoSubo): revisión interna en F1.x antes de publicar el paquete.
- **[a confirmar]** Que los modelos y la identificación de recorrido no son una base derivada de OSM (criterio legal): consultar a quien corresponda si se quiere certeza; la guía de la OSMF apunta a «base colectiva».
- **[a confirmar]** Cláusula de R2 para servir teselas públicas: leer los términos de la plataforma de desarrolladores de Cloudflare antes de contratar (la página consultada no trae términos de R2).
- **[a confirmar]** Uso comercial de ArgentinaDatos: no se menciona; riesgo bajo; se puede preguntar a los mantenedores por el repositorio del proyecto.
- **[a medir en F3.1]** Tamaño del PMTiles del AMBA y costo de R2.
- No pude leer la nota «Sunsetting Legacy Basemaps» de Esri (403) ni la página de precios de ArcGIS; la fecha de retiro (diciembre de 2029) sale de la ficha del servicio.
- Cambios de otros documentos al aprobar: ADR 0005, `docs/specs/mapa.md`, `docs/contratos/paquete.md` (campo de licencia en `fuentes`) y la fila F2.7 del roadmap.
