# Spec: "Pasó" y su registro

Para qué: medir en campo el corrimiento real del sello de la API CABA (`CABA_TS_OFFSET_S`) y, con F5.4, aportar verdad de campo. Parado en la parada, cuando el colectivo está ahí el usuario aprieta "Pasó"; se guarda la hora del teléfono junto con el último ping y el ETA que mostraba la app. Cómo se mide: el reloj del teléfono puede estar corrido (estuvo ~57 s adelantado del 2026-11-14 al 2026-11-23), así que la hora real del apretón es `t_press_ms/1000 − (coche.recibido_ms − coche.serverTime)/1000 + 0,4` (0,4 s = demora de la respuesta). Con todos los pings del coche (grabaciones de la NUC) se interpola la hora de sello `ts_cruce` en que el coche pasa por la parada sobre el shape (`mostrado.shape_id`); offset = `ts_cruce − hora real del apretón` (positivo = el sello de CABA va atrasado), para comparar con `mostrado.caba_ts_offset_s`. El ping que vio la app suele estar 100–500 m antes de la parada: no sirve solo.

## Qué va a cada lado

- **Laboratorio** (extensión de la fila): el "Pasó" completo: botón en cada fila, exportar JSON, todos los campos del registro (este documento).
- **Producto**: solo "Pasó" / "No pasó" simple dentro de "Reportar" (F5.1), con el contexto automático (línea, punto, coche, lo mostrado, versión de app y de paquete). Ambos se suben al backend por opción del usuario (F5.4).

## Botón "Pasó" (laboratorio)

- En todas las filas de la lista de predicción, a la derecha: la primera (la de más arriba entre "Viene", "Puede venir" y "Sentido sin confirmar") lleva el botón "Pasó" (`data-testid="pass-btn"`); las demás un "✓" chico (`pass-btn-mini`, área táctil de 44 px sin agrandar la fila) que registra lo mismo para ESE coche (vienen 2–3 juntos). Con la lista vacía no hay botón.
- `title` y un texto chico visible debajo de la lista: "apretalo cuando el colectivo esté exactamente en la parada".
- Al apretar se toma `Date.now()` antes que nada; aviso "Registrado HH:MM:SS · interno N" con "Deshacer" durante 8 s (borra ese registro).
- La primera vez se pide `navigator.storage.persist()` (si existe; no bloquea).

## Persistencia

`pasos` (`window.Pasos`, módulo puro): `create(storage)` → `registrar`, `deshacer`, `listar`, `contar`, `exportarJSON`; `isoLocal`. `localStorage` clave `pasos_parada_v1`: array de registros, sin TTL, tope 5000 (se descartan los más viejos). Ninguna limpieza de la app la toca. Storage roto: los registros quedan en memoria durante la sesión y el aviso lo dice.

## Exportar

En el home, botón "Exportar pasos (N)" debajo de "Recientes" y arriba de "Líneas" (oculto con N = 0). Copia al portapapeles `{"version":1,"exportado":"<ISO local>","pasos":[...]}` indentado y avisa "Copiados N pasos"; sin portapapeles (ni `execCommand`), el JSON queda en un cuadro seleccionable. No borra los registros. El formato exportado es el que lee el replay de `prediccion colectivos` (F5.4).

## Registro

- `id`, `t_press_ms`, `t_press_iso` (con offset local), `tz_offset_min` (local − UTC; Argentina −180).
- `punto`: `tipo` (`parada` | `gps` | `mapa`), `parada_id`, `parada_nombre`, `recorridos`, `lat`, `lon` (punto usado, ajustado al recorrido si es gps/mapa), `gps` (crudo del dispositivo: `lat`, `lon`, `accuracy_m`, `t_ms`; solo con "Mi ubicación").
- `coche`: `linea`, `interno`, `vehicle_id`, `agencia`, `plate`, `ts`, `lat`, `lon`, `speed_kmh`, `snapshotTs`, `recibido_ms`/`recibido_iso` (hora del teléfono al llegar la respuesta del lote), `fetchedAt`, `serverTime`, `stale`. (`cs_destino` no existe en la app nueva.) El `label` crudo no está: el lote no lo expone.
- `mostrado`: `grupo` (`seguro` | `puede_venir` | `provisional` | `cabecera`), `group`, `status`, `texto`, `detalle`, `en_cabecera`, `sense`, `eta_s`, `eta_model_s`, `ping_age_s`, `ts_age_s`, `shape_id`, `recorrido`, `depende_de`, `candidatos` [{`shape_id`, `eta_model_s`, `eta_s`, `rem_m`}], `calculado_now_s` (hora del servidor usada como "ahora"), `caba_ts_offset_s`.
- `app`: `activeModel`, `model_version`, `contract_version`, `ort_version`, `ua`; la app nueva suma la versión de la app y del paquete.

## Tests de referencia

`pasos.test.js` y E2E "pasos: ..." de `prediccion.spec.js`.
