# Spec: modo consola

Parte: **laboratorio** (ruta `/consola`, también `#/consola` en la app actual; el producto no la tiene). Vive en `apps/web/lab/`, contra el caché y la API del laboratorio (`services/lab-api`). La vuelta directa a la API CABA es **solo laboratorio**.

## Tabla de flota

- Tabla paginada de a 200, pedida **por agencia**.
- Selector de empresa: ninguna por defecto ("Elegí una empresa o una línea"), o "Todas".
  - "Todas" pide UNA descarga global (equivalente a `/api/fleet?all=1`, protobuf del lado del servidor) y muestra "Flota completa (1 descarga)". Con el caché, baja `flota.json` (columnar), se reutiliza el del arranque si tiene menos de 30 s y "Actualizar" lo vuelve a pedir.
  - Si falla (502, timeout de 30 s, red) avisa "Descarga global no disponible, cargando por empresa." y recorre las agencias con concurrencia 3, agrega filas a medida que llegan y muestra "N/M empresas"; si una falla lista un aviso y sigue.
  - Elegir una línea pide solo sus agencias.
  - Si el caché falla, tarda o está viejo, sigue con la API del laboratorio y de ahí por agencia.
- Filtros por línea, por campo y avanzados; filtros de ubicación; "Solo sin línea"; "Ver en mapa"; descarga JSON.
- Formato columnar de filas (`cols`): `id`, `interno`, `label`, `suffix`, `line`, `st`, `cand`, `agency` (índice, −1 = ninguna), `lat`, `lon`, `speedKmh`, `ts`, `plate`. `st`: `r` resuelto por sufijo, `p` pendiente (`cand` = candidatas), `u` sufijo desconocido. Sin límite de líneas < 200 (diagnóstico). Sin route_id ni datos de trip.
- La tabla se rehace solo por acción del usuario (filtros, página, "Actualizar") o, con el mapa abierto en vivo, en su refresco periódico (conserva la página y lo anterior hasta que llega lo nuevo).
- Panel "Predicción de arribo" (ver abajo).

## Filtros de ubicación

- Checkboxes bajo los selectores: "Dentro del área del grabador" (bbox lat −35,1…−34,3, lon −59,1…−57,9; el del grabador de `prediccion colectivos`; coincide con el bbox AMBA que ya aplica la identificación, así que hoy no saca nada) y "Solo CABA" (polígono del límite de la Ciudad). Ambos **marcados por defecto**; "Limpiar filtros" los vuelve a marcar. "Solo CABA" manda sobre el del grabador (subconjunto). Con algún filtro de ubicación activo, los coches sin posición quedan afuera. Se aplican a tabla, contador, descarga JSON y mapa.
- Límite de CABA: `caba_limite.json` (Feature GeoJSON MultiPolygon, ~5 KB, 223 vértices, coords a 5 decimales): relación OSM 1224652 bajada de Nominatim `/lookup?osm_ids=R1224652&format=geojson&polygon_geojson=1&polygon_threshold=0.0003` (© OpenStreetMap, ODbL; ver historial: consola 2026-11-27). Punto en polígono: `ubicacion` (`window.Ubicacion`, módulo puro: `prepare`, `inPolygon`, `makeFilter`, `GRABADOR_BBOX`, `CABA_BBOX`). Si el estático no carga, "Solo CABA" usa `CABA_BBOX` (rectángulo) y avisa en `c-loc-warn`. Regenerar: repetir la consulta y redondear.
- "Solo sin línea" (`c-noline`): solo coches sin línea por sufijo (`st` `p` o `u`). Sin empresa elegida baja la flota completa (como "Todas"). Marcarlo limpia el selector de línea y elegir una línea lo desmarca.

## "Ver en mapa"

- `c-map-open`, panel `c-map-panel` entre los controles y la tabla. Dibuja **todas** las filas filtradas (no solo la página) como `L.circleMarker` en un único `L.canvas` (`preferCanvas`): ningún nodo DOM por coche; con la flota completa (13.707 coches) abre en ~0,2 s.
- Color por estado: azul con línea, naranja pendiente, rojo sufijo desconocido (leyenda abajo a la izquierda); atenuado con posición de más de 5 min.
- Popup perezoso: un solo handler en el `featureGroup` arma el contenido al tocar (línea o "Sin línea (…)", interno, label, empresa, km/h, antigüedad, patente, id, enlace a la línea si es < 200).
- Mismas teselas que la pantalla de línea (`mapa.md`).
- **En vivo / Fijar**: abre en vivo: se actualiza en cada `applyFilters` con diff por id (`setLatLng`/`setStyle`, agrega y quita) y, mientras está abierto en vivo con la pestaña visible y en la ruta de la consola, repite la carga del alcance cada 30 s (`MAP_REFRESH_MS`; override de test `window.__BONDI_CONSOLA_MAP_REFRESH_MS`). La recarga conserva lo anterior hasta que llega lo nuevo. Checkbox "Fijar" (`c-map-fix`): congela lo que se ve y corta el refresco; al desmarcarlo se actualiza a lo filtrado. Encuadre automático solo al abrir el mapa (o con el primer dato si abrió vacío); después se respeta el zoom y el encuadre del usuario. "Cerrar mapa" lo oculta y corta el refresco.

## Panel "Predicción de arribo" (panel de diagnóstico)

Muestra: modelo activo y contrato; líneas habilitadas con modelo; del modelo no habilitadas; advertencia de habilitadas sin modelo; el párrafo "Calidad baja" con línea y motivo; y, por coche del último cálculo (línea abierta antes de entrar a la consola):

- estado y grupo ("viene" / "puede venir si va por <ramal>", con "sentido por geometría" o "sentido por historial" (si el `recorrido` lo trae: campo a definir en F1.4); "ETA provisional: sentido sin confirmar");
- shapes de sentido sin confirmar con "sí" o "no: motivo";
- ETA anunciado;
- shapes compatibles con "sí" o "no: motivo" (si pasan por el punto);
- candidatos con ETA y metros restantes;
- descartados con motivo (`sin_sentido`, `sentido_incoherente`, `no_sirve_parada`, `paralela`, `usuario_fuera_del_recorrido`, `ya_paso`, `coche_fuera_del_recorrido`);
- en cabecera, coche de adelante encontrado y antigüedad del ping.

En la app nueva este panel se alimenta del `recorrido` del coche (candidatos, `p`, `sentido`, `d_m`) y de lo que calcula la app; es el panel de diagnóstico del laboratorio (extensión de la hoja de la línea).

## Tests de referencia

`ubicacion.test.js` (puntos conocidos dentro y fuera de CABA, huecos, checkboxes, sin posición, respaldo al rectángulo) y E2E `consola.spec.js` (por defecto solo CABA; CABA manda; "Solo sin línea" sin empresa; mapa con la flota completa en canvas y popup; mapa = filtrado; "Fijar" y zoom conservado; refresco en vivo; estático servido). Los tests de la tabla desmarcan la ubicación (`openConsola(page)`; `{ loc: true }` la deja por defecto).
