# Spec: identificación de líneas

Parte: **producto** y **laboratorio**; la regla la aplica `packages/identificacion` (la usan el caché y la API del laboratorio). El `LABEL_LINE_MAP` llega a la app y al caché solo dentro del paquete (fuente en `red/datos/`).

## Regla sufijo → línea (crítica)

- `_label` = `{interno}-{sufijo}`; el sufijo es lo posterior al último `-`. La línea se decide **solo por el sufijo**, nunca por `route_id` (las líneas 19, 133, 140 y 184 comparten `route_id`), `trip_id` ni `start_time`.
- `LABEL_LINE_MAP.json` v3 es estrictamente 1:1 sufijo → línea por período de vigencia (fechas inclusive, `to: null` = vigente). No existe "empresa multi-línea": el "28/44/101" de la consola vieja era `labelInfo.lines.join('/')` sobre sufijos **pendientes** (`line: null`, `lines: candidates`).
- `buildSuffixEntries(map, pending, fecha)`: si `entry.line` no es null, el coche es de esa línea, exacta. Si es null (pendiente) o el sufijo no existe, el coche no se muestra en ninguna línea y se cuenta en `unresolvedTotal` (diagnóstico; también en el log). `buildLineAgencyIndex(map, fecha)` da, por línea, las agencias vigentes. Ambos en `js/labelLineMapUtil.js` de la app actual (`packages/identificacion` en la nueva).
- Una agencia opera varias líneas: se conservan los coches cuyo sufijo resuelve exactamente a la línea pedida.

## Estructura de `LABEL_LINE_MAP` v3

`{version: 3, lines: {...}, other_lines: {...}}`. `lines` = solo AMBA; `other_lines` = homónimos del resto del país. Cada línea: `{agencies: [{agencyId, agencyName, from, to}], suffixes: [{suffix, agencyId, from, to}]}`.

## Fecha de vigencia

La fecha es la de `America/Argentina/Buenos_Aires`, no UTC (entre las 21 y las 24 hs ya sería el día siguiente). El reloj se inyecta (`now`).

## Pendientes

- Lo no resuelto vive en `pending_label_work.json` (`scope`: `amba` | `other` | `unknown`). `PENDING_LABEL_WORK.md` es una vista generada (no se edita).
- Ciclo oficial (en `red/datos/`): `node scripts/resolve_pending.js` (interactivo) → corre `promote_pending.js` (`--dry-run`, `--render-only`), que valida solapamientos, sincroniza el espejo y regenera el MD. No hay script que regenere el map solo (`build_label_line_map.legacy.js` es legacy).
- No tocar `LABEL_LINE_MAP.json`, `pending_label_work.json` ni `data/line_shapes/*.json` desde el producto.
- Pendiente de datos: ~1.900 sufijos pendientes + ~480 desconocidos no aparecen en ninguna línea; resolver con `resolve_pending.js` (medir cuántos de 1–199 se pierden por día antes de F6).

## Validación de coches

- Se descartan posiciones fuera del bbox AMBA (lat −35,1…−34,3 / lon −59,1…−57,9), lat/lon 0, labels sin guion o vacíos. Campos faltantes (`_speed`, patente, timestamp) se omiten.
- Normalización única (`normalizeRaw`) con dos adaptadores al mismo modelo: JSON (`_vehicle._vehicle._label`...) y protobuf (camelCase, `timestamp` como Long, campos ausentes por `hasOwnProperty`). lat/lon en protobuf son float32 (error < 2e-5°, ~2 m). Forma JSON de la API CABA: `_entity[]._vehicle{_position{_latitude,_longitude,_speed}, _timestamp, _trip{_route_id}, _vehicle{_id,_label,_license_plate}}`.
- `speedKmh = round(_speed*3.6)`.

## Solo líneas 1–199

Solo líneas 1–199 (jurisdicción nacional metropolitana: `route_short_name` numérico 1–199). Se descartan 300, 400, 500, 700… (hay 130 < 200; no hay líneas con letras): `isAmbaLine` en `lib/lines.js` de la app actual. Una línea fuera de 1–199 o que no está en el map ni en los recorridos no existe para el producto (equivale a "Línea no encontrada"). Línea conocida sin agencia vigente: se muestra sin coches. El catálogo (`lines`) es la unión de los recorridos y las líneas AMBA del map con sufijo vigente, sin duplicados, en orden numérico, con el color normalizado a `#rrggbb`. El validador del paquete verifica solo líneas 1–199 y que el map no tenga solapamientos de vigencia.

## Datos de referencia (fixture 2026-07-15)

Con fecha 2026-07-15: de 14.814 entidades, 13.685 pasan la validación (label con guion, lat/lon no cero, dentro del bbox AMBA) y 12.284 coches quedan resueltos a una línea. Hay 291 sufijos vigentes, ninguno compartido entre líneas. El tamaño de la flota varía por día y horario y es normal (~14k un día hábil de mañana; ~9k de noche, fin de semana o feriado): no se fijan umbrales de cantidad contra la API real.

## Agencias

El catálogo de agencias (`id`, `name`, `lines`) sale del map: agencias vigentes (todas las líneas AMBA, también >= 200) y las de sufijos pendientes con `agencyId`. Lo usa la consola (laboratorio) para el selector de empresa.

## Formas literales

- Estructura v3: `{version:3, lines:{...}, other_lines:{...}}`; cada línea `{agencies:[{agencyId, agencyName, from, to}], suffixes:[{suffix, agencyId, from, to}]}`; vigente = `to:null`.
- Pendiente: `line:null` y `lines:candidates`; `scope: amba|other|unknown` en `pending_label_work.json`.
- Agencias de una línea en una fecha: `buildLineAgencyIndex(map, fecha BA)[N]`.
- Fila de la consola: `{agencyId, date, fetchedAt, serverTime, stale, cols, agencies:[nombre], rows:[[...]]}`; `all:true` y `source:"protobuf-global"` en la global.
