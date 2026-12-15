# Spec: predicción en el teléfono

Parte: **`core` (ambos)** para el cálculo; la presentación es **producto** y **laboratorio**; el panel de diagnóstico y la consola son solo **laboratorio** (ver `consola.md`). Fuente de datos: solo el lote del caché (ver `servicio-historial.md`). Las constantes de asignación y los parámetros de ajuste vienen en el paquete de datos; la app no tiene umbrales de asignación en su código.

## Qué hace la app y qué no

Para una línea habilitada, la app calcula en el teléfono el ETA de cada coche al punto del usuario con `onnxruntime-web` (WASM, un hilo). Ninguna función del backend participa.

**La app no asigna coche a recorrido ni decide el sentido.** Eso sale del campo `recorrido` de cada coche (contrato "Recorrido del coche" del roadmap):

```
recorrido: { candidatos: [{ shape_id, p, sentido, d_m }], version }
```

`candidatos` son los recorridos del paquete activo que el coche puede estar haciendo: `p` probabilidad, `sentido` (hacia adelante, o sin confirmar) y `d_m` (metros desde el inicio del recorrido). Un coche sin `recorrido` se dibuja en el mapa pero no se predice. La app no sabe cómo se calculó el `recorrido` (reglas, prior de ramal o modelo).

**Queda en el teléfono** (depende del punto del usuario, que cambia con cada toque):

1. Ajustar el punto del usuario al recorrido (`snap_to_route`) con los parámetros del paquete.
2. Decidir qué recorridos sirven el punto: parada = los que la tienen en su lista; punto = los compatibles.
3. El ETA: ONNX con las entradas armadas para cada candidato del `recorrido` hasta el punto del usuario.
4. Agrupar y presentar según `p` y `sentido`.

Esta parte tiene referencia en Python en `red/` y un test de paridad (ver "Paridad").

## Habilitación de líneas

- Se predice solo si la línea está en `enabledLines` Y en `manifest.lines` del modelo activo. Cambiar de modelo no habilita líneas. Estados: `habilitada`, `no_habilitada` (sin panel ni descarga), `sin_modelo` (habilitada y ausente del modelo: no predice; advertencia en el laboratorio).
- La línea sale solo del sufijo del label (ver `identificacion.md`); nunca `route_id`, `trip_id` ni `start_time`.
- `enabledLines` es una entrada `{line}` por línea, con `quality`/`qualityNote` opcionales; `maxPingAgeS` = 600 (con ping más viejo no se predice); `activeModel` es la versión del modelo. Todo esto viaja en el paquete (hoy en `public/config/prediccion.json`, con `_doc` solo comentario).
- Modelo vigente de referencia: `path_v4_l1_s1` (modelo por tramos L1 con paradas por tramo, 129 líneas AMBA < 200, contrato 2.3; ONNX 2,65 MB, export 17 MB). Líneas habilitadas: 118 (las 46 de v3 con sus avisos de calidad más 72 nuevas sin aviso de calidad). No habilitadas del modelo: 61 y 88 (decisión del usuario), 49, 97, 119, 153, 154, 163, 185, 193 (n < 100 en la vara del modelo) y 164 (MAE de la banda 3–7 min 72,4 s > 1,3 × la mediana de las habilitadas). Ver historial: modelo v4. Habilitar una línea = agregar `{ "line": "N" }` a `enabledLines` (debe estar en `manifest.lines`); deshabilitarla = quitar la entrada.
- `checkContract` exige contrato 2.2 o mayor, `stops.next_cap_m` y `stops_m` en cada shape cuando `stops_feature` es verdadero; rechaza 1.x, 3.x, un manifest sin `assignment` completo o sin `assignment.direction_rule = 'trailing_run'`. Un modelo sin paradas (2.1) sigue funcionando.
- Contrato de inferencia: `INFERENCIA_PATH.md` (versión 2.2 con las paradas por tramo; 2.3 con la regla `trailing_run`); referencia ejecutable `predict_from_raw` en `path_reference.py`.

### Paradas por tramo (contrato 2.2)

Cada shape trae `stops_m` (paradas proyectadas, metros desde el inicio, ordenadas) y el manifest `stops_feature` y `stops.next_cap_m`. `buildSegments` agrega por tramo `seg_stop_n` (paradas con `lo ≤ parada < hi`) y `seg_stop_next` (metros a la primera parada `≥ lo`, tope `next_cap_m`), con `stopFeatures` (réplica de `stop_features_np`); `makeOrtRunner` las pasa al ONNX. La app no calcula paradas propias. `Shape.project` desempata los segmentos a ≤ `PROJECT_TIE_M` (1e-6 m) de la mínima por el primero, igual que `path_reference.py`.

### onnxruntime-web

Versión fija 1.24.3. En el producto se sirve desde el dominio propio (F4.3); la referencia actual es `https://cdn.jsdelivr.net/npm/onnxruntime-web@1.24.3/dist/ort.wasm.min.js` con SRI sha384 y `wasmPaths` al mismo directorio. Cambiar la versión: actualizar `ORT_VERSION` y `ORT_SRI` en `prediccion.js`, el `package.json` y la ruta que interceptan los E2E.

## Carga diferida

Al abrir una línea solo se pide la config de predicción y `manifest.json` (~9 KB). onnxruntime-web (~16 KB + ~9 KB + ~2,6 MB de wasm con brotli) y el modelo (`path_eta.onnx` 2,64 MB, `lines/N.json` 10–255 KB) se bajan recién cuando el usuario elige su punto en una línea habilitada. El home y las líneas no habilitadas no descargan nada del modelo. Archivos del modelo: `manifest.json`, `path_eta.onnx`, `lines/<línea>.json` (shapes y celdas; son los mismos recorridos del paquete que dibuja la app).

## Punto del usuario

El ETA es al punto proyectado sobre cada recorrido. Se elige de tres maneras (**ambos**):

- **"Mi ubicación"**: geolocalización del dispositivo, `timeout` 8 s, `maximumAge` 60 s. Secuencia como un solo movimiento: (1) el punto y el encabezado (la hoja toma su alto; el estado "Buscando…" va en el botón, `aria-busy`, y en `sheet-status`, sin línea nueva en la hoja); (2) `flyToBounds` de un bounds chico + `fitPadding()` con ese alto (zoom 16; 15 si `accuracy` > 200 m; animación 0,6 s; no `fitBounds` animado); (3) recién con el mapa quieto el modelo y la predicción. La lista agranda la hoja: durante 4 s se hace un paneo corto solo si el punto quedó tapado, nunca con el mapa en movimiento. Con la ubicación ya a la vista (fuera de la hoja) y zoom ≥ 15 el mapa no se mueve; el botón `locate-device` siempre centra. Los refrescos no hacen fit. Si falla, vence o no existe, pasa a "Elegir en el mapa" sin mover el mapa.
- **Toque en el mapa** (tipo `punto`; igual que GPS).
- **Tocar una parada** (tipo `parada`, con los nombres de los recorridos que la listan).

Se dibuja un punto azul. Toque y GPS se ajustan al recorrido (`snap_to_route` del contrato: el punto más cercano de los shapes del modelo de la línea; baja solo `lines/<línea>.json`):

- a ≤ T (`manifest.assignment.tol_m`) el punto ajustado es el del usuario;
- más lejos, el toque no se acepta ("Tocá sobre el recorrido.", sigue el modo elegir) y la ubicación no se usa ("Tu ubicación no está sobre el recorrido. Elegí una parada o tocá sobre el recorrido.").
- Las paradas no se ajustan.

Panel "Mi ubicación / Elegir en el mapa" en la hoja de la línea.

### Recorridos que sirven el punto

- **Parada**: shapes cuyo nombre figura en los recorridos de la parada y a ≤ `stop_max_perp_m`; sin coincidencia por nombre, shapes a ≤ `stop_fallback_perp_m`.
- **GPS o mapa**: los shapes compatibles con el punto con las mismas T y M (si no: descartado `paralela` o `usuario_fuera_del_recorrido`).

Ambas reglas usan los parámetros del paquete (`manifest.assignment`).

## Sin historial en el teléfono

La app no guarda pings anteriores: ni en memoria (no hay `Prediccion.record` ni `s.trails`) ni en `localStorage` (no hay caché `bondi.hist.v1.<línea>`). Usa solo el último ping de cada coche, su `recorrido` y los derivados del lote. El sentido, la asignación y el pase de "Sentido sin confirmar" a "Viene" salen del `recorrido`, que el servidor calcula con todo su historial; la app no espera a juntar historial.

- **Coche de adelante**: la app lo busca con el último ping y el `recorrido` (`d_m`) de los demás coches de la línea. Si el modelo necesita algún dato más de los otros coches: campo a definir en F1.4.

## ETA anunciado

- `ts_age_s` (entrada del modelo) = `min(snapshotTs − ts, 600)`, con `snapshotTs` el máximo `ts` de la misma descarga de la API CABA (viene por coche en el lote; si falta, el máximo `ts` de los coches de la respuesta), igual que en entrenamiento. No es la hora actual.
- **ETA anunciado** = `max(0, eta_modelo − (ahora − ts) − CABA_TS_OFFSET_S)`, con `CABA_TS_OFFSET_S` = 30 s desde 2026-12-15 (exportada por `PrediccionCore`; antes 60 s). No cambia `ts_age_s` ni la hora del día del modelo. Valor medido con los pasos en parada (ver historial: corrimiento del sello, 2026-12-12 y 2026-12-15, y `pasos.md`).
- `predictFromRaw` toma `snapshotTs` y `tsOffsetS` en `opts` (por defecto `nowTs` y `CABA_TS_OFFSET_S`); el test de paridad pasa `tsOffsetS: 0` porque `path_reference.py` no aplica el corrimiento.
- Sin `ts` o con ping de más de `maxPingAgeS`: no se predice.
- ETA de un coche = mínimo entre los candidatos que pasan, descontada la antigüedad del ping. `start_unknown = 1` y `time_since_start = 0` siempre.
- "Ahora" = `serverTime` + tiempo local desde el último pedido.

## `dow` y feriados

- `dow` = el de la fecha de Buenos Aires del ping (UTC-3 fijo; 0 = lunes ... 6 = domingo, igual que `encode_time_np`), salvo que esa fecha sea feriado nacional: entonces `dow = 6` (`DOW_DOMINGO`). `encodeTime(ts, holidays)` y `opts.holidays` de `predictFromRaw`. (Ver historial: feriados.)
- Fuente: el caché publica una vez por día el archivo de feriados (roadmap F2.5): `{year, years, tiposComoDomingo, dates, tipos}`; `dates` trae los tipos de `TIPOS_COMO_DOMINGO` (`inamovible`, `trasladable` y `puente`: los puentes cuentan como feriado, decisión del usuario 2026-11-23); `tipos` trae todas las fechas con su tipo. Origen de los datos: ArgentinaDatos (`https://api.argentinadatos.com/v1/feriados/{año}`) del año BA actual y el siguiente; los `trasladable` se mueven según la Ley 27.399 (martes/miércoles al lunes anterior, jueves/viernes al lunes siguiente; idempotente). Solo feriados nacionales. Quitar `'puente'` de `TIPOS_COMO_DOMINGO` si una medición lo pide: el cliente no cambia.
- Cliente: `Core.createHolidayLoader` pide el archivo una vez al arrancar (promesa memoizada), guarda el último bueno en `localStorage` clave `bondi.feriados.v1` (`try/catch`) y, sin red o con `dates` vacío, usa ese; sin nada, calendario normal.
- Los E2E no salen a la red: el servidor de test responde `dates: []`.

## Calidad baja (aviso, no apaga)

Una entrada de `enabledLines` puede traer `"quality": "baja"` y `"qualityNote"` (motivo medido). La línea sigue habilitada y predice igual; solo cambia la presentación:

- En la hoja de la línea, bajo los botones: "Predicción poco confiable en esta línea: <motivo>" (`data-testid="pred-quality"`, discreto).
- "⚠" delante de cada tiempo de la lista (`pred-warn`) y del ETA del popup.
- En la consola (laboratorio): el párrafo "Calidad baja" con línea y motivo.
- `PrediccionCore.lineQuality(cfg, línea)` → `{quality, note}` o `null`; sin el campo, sin aviso. La calidad por línea viaja en el paquete como dato.
- Líneas marcadas y su motivo (2026-11-15): 180 y 197 (muchos coches anunciados no pasan), 188, 29 y 98 (suele llegar antes de lo anunciado), 28 (omite muchos coches), 7 (a veces anuncia coches que no vienen), 194 (suele llegar bastante después de lo anunciado).
- Test de referencia: E2E "calidad baja" en `prediccion.spec.js`.

## Grupos

Se agrupa según los candidatos del `recorrido` que sirven el punto con el usuario adelante del coche:

- **`seguro` ("Viene")**: todos los candidatos del coche con sentido conocido sirven el punto con el usuario adelante, aunque el ramal sea desconocido.
- **`puede_venir` ("Puede venir")**: solo algunos lo sirven; se muestra el ramal del que depende.
- **`provisional` ("Sentido sin confirmar")**: el coche no tiene ningún candidato de sentido conocido; se evalúan los candidatos con sentido sin confirmar (ambos sentidos) con las mismas reglas del punto; si el usuario queda adelante en alguno, `status = provisional` y ETA = el mínimo entre ellos.
- Ningún candidato sirve el punto: no se lista. Si el coche ya pasó o ningún candidato pasa por el punto: `pasado` o `sin_candidatos`; no se muestra nada.
- Un coche pasa de "Sentido sin confirmar" a "Viene", "Puede venir" o desaparece (si ya pasó) cuando el `recorrido` del lote trae sentido conocido; la app no junta historial. "Ya pasó" se decide con `d_m` del candidato contra la posición del punto del usuario sobre el recorrido.

Pendiente de definir: si `p` de los candidatos modifica el agrupado (por ejemplo, un umbral de `p`). Con el servicio de identificación de recorrido v0, `p = 1/n` entre los candidatos de sentido conocido y el agrupado es el de arriba.

## Lista de predicción

- Máximo **5 coches en total** (`PRED_LIST_MAX` = 5), en tres secciones:
  1. **"Viene"** (`seguro`, ordenados por ETA); vacía: "Ningún coche viene hacia tu punto ahora.".
  2. Con los lugares que queden, por ETA: **"Puede venir"** (estilo tenue, cada coche con "si va por <ramal>").
  3. **"Sentido sin confirmar"** (ETA "~X min" con la marca "sentido sin confirmar", "en cabecera" si aplica).
- La selección de coches de la lista (`predSelection`) es la misma que usa la banda de avance (ver `avance-rumbo.md`).
- El popup del coche lleva el ETA: "Solo si va por <ramal>" en `puede_venir`; en provisional, "Sentido sin confirmar: por acá pasan recorridos en distintos sentidos y el servidor todavía no tiene historial suficiente; se toma el caso más temprano."
- El laboratorio puede agregar acciones extra en cada fila (punto de extensión): el botón "Pasó" completo (ver `pasos.md`). Sin avisos publicitarios en la lista.

### Fila (dos renglones, desktop y mobile)

Sin corchetes en ningún texto. Arriba: chip con el color de la línea (`pred-line`), "int N" (`<abbr title="interno">`), el tiempo alineado a la derecha con cifras tabulares y el botón en 64 px (columnas fijas, `grid-area` explícito). Abajo, en gris chico (`pred-dest`, 12 px, ancho completo): el destino, completo y recortado con "…" solo si excede 2 líneas (`line-clamp`, texto entero en `title`). Sin destino no hay renglón (nada vacío). Lógica pura: `PrediccionCore.rowLabel(v, r, línea, {officialRef})` y `osmDestino` en `core.js`: solo presentación, no asigna ramal ni filtra. Tests de referencia: `prediccion_fila.test.js` y E2E "fila:" (dos renglones sin superposición en mobile, `official_ref` de 39).

### Chip

Solo si el ramal se conoce de verdad: coche en "Viene" con sentido conocido y recorrido asignado confirmado (el `recorrido` trae un solo candidato). En este orden:

1. `officialRef` del recorrido asignado (tag `official_ref` de OSM; ver `recorridos-paradas.md`);
2. si no, el número de la línea.

Nunca el `ref` local de OSM (39-1, 8SA, 160AG, 151B21) ni texto libre. Con varios recorridos posibles, "Puede venir" o sentido sin confirmar, el número. `officialRef` lo arma la app por `shapeId` desde los recorridos del paquete (`s.officialRefs`), sin tocar el modelo ni la paridad.

### Destino

Sale solo del `name` del recorrido (recorridos del paquete; la app arma `s.osmNames` por `shapeId` y lo pasa como `osmName`):

- **Ramal confirmado** (mismo criterio que el chip): todo lo posterior a la PRIMERA flecha "→", con espacios normalizados alrededor de las flechas. "Línea 39 - Ramal 1: Barracas → x Córdoba → Chacarita" → "x Córdoba → Chacarita"; "Línea 168: San Isidro →x Lacroze→ La Boca" → "x Lacroze → La Boca"; "Línea 151: Constitución → Puente Saavedra" → "Puente Saavedra". Nombre sin flecha: nada.
- **No confirmado**: si todos los recorridos candidatos del coche (los del `recorrido` con sentido conocido que sirven el punto) terminan en el mismo destino (lo posterior a la ÚLTIMA flecha), "→ <destino>" (ej. "→ Chacarita"); si difieren, nada.
- Sin nada de lo anterior, sin renglón.

### Textos de tiempo

- "en X min".
- **"ahora"** (una sola palabra, clase `eta pasando`, mismo verde, sin detalle): coche a < 100 m (`status = llegando`), ETA < 60 s (`LLEGANDO_UMBRAL_S` = 60), ETA consumido (`eta_consumed`: `eta_model_s − discount ≤ 0`) o banda de avance que cubre el punto (ver `avance-rumbo.md`); también en provisional bajo el umbral (con su detalle "sentido sin confirmar"). No hay otro texto de llegada. Solo presentación: `eta_s`, el modelo y la paridad no cambian; lista, popup y `Prediccion.describe` usan la misma función (`describeEta(r, {bandCovers})`).
- **"en cabecera"** con "no antes de X min": coche quieto a < 300 m del inicio con sentido conocido (el modelo no predice la salida; su ETA es cota inferior).
- Coche que ya pasó, ningún compatible pasa por el punto o ping viejo: no se muestra nada.

## Paridad

`packages/core` tiene que dar lo mismo que la referencia Python de `red/` (ajuste al recorrido y ETA de cada candidato, dado el `recorrido`), con el fixture que genera `red/paquete/`. El fixture de referencia actual (`path_parity.json`: 7.502 casos y los `snaps` sobre las 48 líneas del modelo v3; 20.105 casos en la versión completa) cubre: azar, historial, otros coches, llegando, pasado, cabecera, fuera de recorrido, ping viejo, línea fuera del modelo, sin historial, provisionales, ya pasó con historial, historial al revés, calle paralela a ~100 m, ruido de GPS de 10 m, ida y vuelta por la misma calle (con historial, sin historial e historial inverso), coche pasada la bifurcación sobre un tramo exclusivo de otro ramal que no sirve el punto, parada que sirve un solo recorrido, tronco compartido, ramal único, y sentido por geometría sin historial (calle de un solo shape → `seguro`; tronco de un solo sentido con parada de todos los ramales → `seguro`; parada después de la bifurcación → `puede_venir`; ida y vuelta por la misma calle → `provisional`; línea 168 en Gascón y Corrientes → `seguro`). El test compara estado, grupo, `sense`, shapes compatibles y descartados con motivo, shape y ETA (±0,5 s; diferencia observada ≤ 0,003 s) y el punto ajustado de `snapToRoute`. Con shapes superpuestos el desempate del mínimo puede variar por ruido de float32: se acepta si el shape de Python queda a ≤ 0,5 s del mínimo en JS. `bundle.lines[línea]` es un `Map` para conservar el orden del archivo (los ids son numéricos). Con el `recorrido` como entrada, los casos de asignación se verifican contra el servicio de identificación de recorrido (ver `tests.md`).

## Reglas que hoy aplica la app y pasan al servicio de identificación de recorrido

Esta sección es la especificación que el servicio de identificación de recorrido v0 (`red/recorrido/`, F1.7) tiene que reproducir exactamente. En la app nueva no corre en el teléfono: el servicio, con el historial de cada coche que guarda el servidor (al menos 20 min, o más si hace falta), devuelve `recorrido` por coche. Con el mismo historial calcula los dos derivados del lote que la app antes sacaba de los pings: el rumbo del coche y la velocidad observada sobre el recorrido (reglas en `avance-rumbo.md`). Constantes de `manifest.assignment`: `tol_m` T = 45 m, `margin_m` M = 20 m, `heading_tol_deg` 45°, `history_window_s`, `min_near_pings`, `min_near_frac`, `min_forward_frac`, `min_net_forward_m`, `step_moving_m`, `step_jump_m`, `stop_max_perp_m`, `stop_fallback_perp_m`. Primitivas de `geo_assign.py`: `compatibleShapes`, `directionFromGeometry`, `directionFromHistory`, `forwardFraction`, proyección.

1. **Shapes compatibles del coche**: `compatibleShapes` sobre su ping: perpendicular ≤ T y ≤ (mínima perpendicular de la línea + M). Si ninguno: descartado `coche_fuera_del_recorrido`.
2. **Sentido por geometría** (`directionFromGeometry` sobre el ping): todos los compatibles con el mismo rumbo local (±`heading_tol_deg`) y ninguno que pase ahí en los dos sentidos → sentido sin historial. `sense = 'geometria'`.
3. **Sentido por historial** (`directionFromHistory`, regla `trailing_run`, contrato 2.3): por cada shape compatible, con los pings propios de los `history_window_s` anteriores más el actual, decide sobre la racha final de pings consecutivos a ≤ `tol_m` del shape (todos los de la racha):
   - racha < `min_near_pings` → `sin_sentido`;
   - `forward_fraction` < `min_forward_frac` o avance neto ≤ −`min_net_forward_m` → `sentido_incoherente`;
   - avance neto < +`min_net_forward_m` → `sin_sentido`;
   - si no, hacia adelante.
   - No hay fracción mínima de pings cercanos en la ventana. `sense = 'historial'`.
4. **Resultado por shape**: hacia adelante por historial, o `sin_sentido` con sentido por geometría → candidato con sentido hacia adelante (se predice). `sentido_incoherente` descarta el shape aunque la geometría dé el sentido. `sin_sentido` sin geometría deja el shape para el ETA provisional.
5. **Provisionales**: un coche sin ningún shape de sentido conocido (ni por geometría ni por historial) tiene como candidatos de sentido sin confirmar los shapes compatibles con `sin_sentido` (ambos sentidos). Los `sentido_incoherente` no participan.
6. **Motivos de descarte** (los ve el laboratorio en el panel de diagnóstico): `sin_sentido`, `sentido_incoherente`, `no_sirve_parada`, `paralela`, `usuario_fuera_del_recorrido`, `ya_paso`, `coche_fuera_del_recorrido`. Los cuatro que dependen del punto del usuario (`no_sirve_parada`, `paralela`, `usuario_fuera_del_recorrido`, `ya_paso`) los decide la app; `sin_sentido`, `sentido_incoherente` y `coche_fuera_del_recorrido` salen del servicio.
7. **Sin ramal por CuandoSubo**: el servicio no usa `csRamal`. El ramal queda desconocido salvo que un solo shape sea compatible.
8. **`d_m`** de cada candidato = metros de la proyección del ping sobre el shape, desde el inicio.
9. **`p`** = 1/n entre los candidatos de sentido conocido (servicio v0).
10. Un coche sin `ts`, o con ping de más de `maxPingAgeS`, no se predice.

Los candidatos que sirven el punto, el grupo, el "coche de adelante" (campo a definir en F1.4 si no alcanza con el último ping y `d_m`) y el ETA los calcula luego la app con el `recorrido`.

## Fórmulas literales de referencia

- ETA anunciado: `= max(0, eta_modelo − (ahora − ts) − CABA_TS_OFFSET_S)` con `CABA_TS_OFFSET_S = 30`.
- ETA consumido: `eta_model_s - discount <= 0` (el coche está en la parada o ya pasó) → "ahora".
- Provisional: `group = provisional`, `status = provisional`.
- Modelo y contrato de referencia en la app actual: `../prediccion colectivos/prediccion/INFERENCIA_PATH.md` (`prediccion/inference/path_reference.py`, `prediccion/v2/geo_assign.py`, `prediccion/v2/rows.py` para `encode_time_np`); informe del modelo v4: `../prediccion colectivos/data/ml/v4_sub/runs/INFORME.md`; latencia de fuentes: `../prediccion colectivos/analisis_latencia_fuentes/INFORME.md`. En la app actual la presentación usa `r.shape_id` (recorrido asignado) y `r.candidates` (candidatos que sirven el punto), `s.stops` (paradas con los nombres de sus recorridos) y `Prediccion.snap` (ajuste al recorrido, que llama a `snapToRoute`); en `bondi` los candidatos salen del `recorrido`.
