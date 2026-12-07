# Spec: recorridos y paradas

Parte: **producto** y **laboratorio** (datos del paquete; fuente en `red/datos/line_shapes/`). Los recorridos que dibuja la app, los que usa el servicio de identificación de recorrido para asignar y los del modelo son los mismos archivos del mismo paquete.

## Formato

- Un archivo por línea (129 líneas, 654 ramales, ~16 MB en total; el mayor 0,78 MB) más un `index.json` (`{lines: {N: {ramales, shortNames}}}`).
- Por línea: `{color, ramales: [{name, shortName, shapeId, points, stops}]}`. El `color` viene como nombre (`red`) o hex sin `#`; se normaliza a `#rrggbb`. Línea sin recorridos: 404 en el origen; la app muestra "No hay recorrido cargado para esta línea".
- `shapeId` = id de la relación OSM, o `propio_…` para un recorrido de la capa propia (ver abajo). `stops[].id` = id del nodo OSM (`n3343147508`).
- Las paradas salen de `ramales[].stops` (deduplicadas por `id` en el cliente).
- `shortName` es heterogéneo (`39A`, `42 A`, `151B21`); en 42 líneas todas las relaciones comparten `ref`. `shortName` guarda `official_ref` si existía y si no el `ref` local, sin distinguir: el chip usa `officialRef`.
- Editar una línea: tocar `data/line_shapes/N.json` y correr `node scripts/build_line_shapes_index.js` (regenera `index.json` y, al final, el índice de paradas compartidas). No se vuelve a consultar OSM ni CuandoSubo. El historial de actualizaciones va en `data/CHANGELOG_RECORRIDOS.md` (un bloque con fecha por actualización). Ver historial: recorridos de CABA 2026-11-26.
- Línea 148: sin recorrido OSM; se ven sus coches, sin recorrido.

## Recorridos propios (ADR 0010, propuesta 2026-12-07)

- `line_shapes` = base OSM + capa propia: recorridos que la calle hace y OSM no tiene (fraccionados, faltantes, correcciones), uno por archivo en `proyectoconsola/data/recorridos_propios/<línea>/<id>.json` hasta el corte (F1.3), con id `propio_…`, evidencia oficial y medida, vigencia por fecha y relación OSM madre. Formato, compatibilización con OSM y reglas: ADR 0010.
- Mismo esquema que un ramal de OSM (`{name, shortName, officialRef?, shapeId, points, stops}`); `officialRef` es la designación oficial declarada en el archivo propio. Las paradas son un tramo ordenado de la relación madre (por id de nodo, nunca por cercanía) más las declaradas en el archivo con su fuente.
- Armado: `node scripts/armar_recorridos.js --salida <dir>` (en un directorio aparte) o `--escribir` (reescribe `data/line_shapes/`, corre `build_line_shapes_index.js` y deja la huella en `data/recorridos_propios/armado.json`). Valida esquema, ids únicos y paradas en orden sobre la geometría; un conflicto con la relación madre (paradas o geometría del tramo usado cambiadas, madre ausente) no deja escribir; un recorrido de OSM con el mismo trazado se informa como candidato a `en_osm`. `build_official_ref.js` no toca los ramales `propio_*`.
- Un propio entra a `line_shapes` solo junto con el reexport del modelo. Hoy: 34A (`propio_34A_ida` Liniers → Palermo, `propio_34A_vuelta` Palermo → Liniers), desde 2026-12-07 con el modelo `path_v4_l1_s1_r20261207`.

## Paradas compartidas

Un nodo OSM miembro de varias relaciones de líneas distintas es la misma parada. `build_paradas_compartidas.js` (lógica pura en `lib/paradas_compartidas.js`, la corre `build_line_shapes_index.js`) genera `public/data/paradas/<línea>.json`: `{stopId: [{line, stopId}]}` con las OTRAS líneas de esa parada (1 MB en total, 22 KB el mayor; estático, sin tocar los 16 MB de recorridos).

Regla:

1. mismo id;
2. respaldo (decisión explícita del usuario): parada de otra línea a ≤ 10 m con otro id; entonces `stopId` es el de esa línea.

Una línea aparece una vez por parada; nunca la propia. Test de referencia: `paradas_compartidas.test.js`. Si cambian los recorridos y no se corre el script, el índice queda viejo (el paquete valida que el índice corresponda a los recorridos). Medición: ver historial: paradas compartidas 2026-11-23.

## `officialRef`

- Cada ramal puede traer `officialRef` (string): el tag `official_ref` real de la relación OSM (en un recorrido propio, la designación oficial de su archivo); ausente si no lo tiene. Hoy 186 de 654 ramales (todos los de las 27 líneas de CABA salvo 132ME, 47C y 47NO; 2 son los del 34A propio). Es etiqueta, no filtro: un recorrido sin `official_ref` que los coches hacen queda en los datos (historial, 2026-12-05). Ejemplos: 39 → 39A/B/C; 151 → 151A/B; 8 → 8D, 8A, 8B, 8G, 8F, sin `officialRef` para 8SLJ; 168 y 160 sin.
- Se genera con `node scripts/build_official_ref.js [volcado.json]` (por defecto `data/osm/official_ref_2026-11-26.json`; idempotente; lógica pura probada en `official_ref.test.js`; no toca `index.json`).
- Regenerar cuando se carguen más `official_ref` en OSM: bajar un volcado nuevo con la consulta de Overpass (relaciones `route=bus` del bbox AMBA, solo tags), guardarlo como `data/osm/official_ref_<fecha>.json` y correr el script con él; revisar que el diff solo agregue o quite `officialRef`:
  ```
  [out:json][timeout:300];
  rel["route"="bus"](-35.1,-59.1,-34.3,-57.9);
  out tags;
  ```
  El volcado del 2026-11-24 tiene 1.881 relaciones, 211 con el tag. El bbox es el de AMBA de la app.

## Qué consume la app de los recorridos

- Dibujo: un recorrido por ramal, con tooltip `shortName — nombre` y leyenda "Recorridos".
- `officialRef` por `shapeId` (`s.officialRefs`) y nombre por `shapeId` (`s.osmNames`) para chip y destino (ver `prediccion.md`).
- Paradas del encabezado, "Líneas en esta parada" y `stop-lines` (ver `linea.md`).
- El índice de paradas compartidas, como estático ≤ 22 KB por línea.

## Formas literales de los archivos

- Índice: `{lines:{N:{ramales, shortNames}}}` (`data/line_shapes/index.json`).
- Archivo de línea: `{color, ramales:[{name, shortName, shapeId, points, stops}]}`.
- Catálogo de líneas (lo que consume el home): `{date, lines:[{line, color:"#rrggbb", agencies:[nombre], hasShapes}]}`; une el índice de recorridos con las líneas AMBA del map con sufijo vigente.
- Catálogo de agencias: `{date, agencies:[{id, name, lines:[N]}]}`.
