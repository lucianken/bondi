# Spec: estrategia de tests

Parte: **ambos**. Los E2E y los tests de backend de `proyectoconsola` son el contrato de comportamiento: se adaptan al arranque nuevo (servidor de prueba y caché falso), no a la implementación. Un test que haya que cambiar de fondo se discute en la tarea. Los `data-testid` vigentes se mantienen.

## Reglas

- **No se escriben change detector tests**: solo comportamiento observable (entradas, salidas, efectos, contratos públicos).
- Todo offline.
- **Tests por parte**: `core`, contratos, `red/` y producto en verde para publicar cualquier build o paquete; los de `lab/` bloquean solo el build del laboratorio.

## Comandos (referencia de la app actual)

```bash
npm test               # backend rápido (~5 s): paridad con muestra
npm run test:rapido    # para iterar (~40 s): npm test + E2E solo desktop
npm run test:e2e       # E2E completo (~40 s): desktop (136 tests) + mobile Pixel 7 (14, los de tag @mobile)
npm run test:full      # antes de publicar (~55 s): backend completo (paridad con todos los casos) + E2E completo
npx playwright install chromium   # una vez
```

## Paridad

- Muestreada en `npm test`: 1 de cada 8 casos del fixture más los 4 primeros de cada categoría (nombre sin números), de modo que ningún escenario queda sin cubrir. `PARIDAD_COMPLETA=1` (lo pone `test:full`) corre todos.
- El fixture de paridad se genera en CI desde `red/paquete/`, sin archivos grandes versionados. Ver `prediccion.md`, "Paridad".

## E2E en paralelo, un servidor por worker

- La configuración de Playwright levanta N servidores (servidor de la app + API CABA falsa; N = `E2E_WORKERS` o núcleos/2, tope 6) en puertos `E2E_PORT + 2k` / `E2E_MOCK_PORT + 2k` (por defecto 4173/4174, 4175/4176…) y `fullyParallel`.
- Cada spec importa `test`, `expect`, `MOCK`, `resetMock` y `mapQuiet` de `test/support/e2e-env.js` (no de `@playwright/test`): el `baseURL` y `MOCK` salen del worker (`TEST_PARALLEL_INDEX`), y el `beforeEach` de cada spec llama `resetMock` (deja el falso como nuevo).
- Un test nunca depende de otro ni del estado que dejó otro. Para correr dos suites a la vez, cambiar `E2E_PORT`/`E2E_MOCK_PORT`.

## Mobile solo donde importa

El proyecto `mobile` (Pixel 7) tiene `grep: /@mobile/`. Un test se corre también en mobile si lleva `{ tag: '@mobile' }` (hoja inferior, tamaños táctiles, geolocalización, axe mobile, tabla de la consola, encuadre); el resto, solo en desktop. Etiquetar `@mobile` solo si depende del layout o del dispositivo. En la app nueva, además, WebKit en perfil iPhone para los tests de layout y dispositivo (F0.1).

## Esperas

Nada de sleeps para esperar algo que pasa: `expect.poll`/`toHaveX`, `mapQuiet(page)` (mapa quieto) y `f.settle()` en `servicio.spec.js` (nada en vuelo hacia el servicio falso). Los `waitForTimeout` que quedan son márgenes cortos para afirmar que NO pasa algo.

## API falsa y soporte

- `fake_ba_api.js`: API CABA falsa (con `json=1` sirve JSON; sin `json=1` sirve protobuf codificando el mismo fixture con `FeedMessage.encode`; `globalMode` (`ok|down|badbody`) y `globalDelayMs` en `/__control` afectan solo a la global; `fake.log` = `{agencyId, json}` por pedido; soporta `agency_id`; la agencia de cada coche sale del map por sufijo; `fake.requests` lista los `agency_id` pedidos, `null` = flota total, que no debe aparecer nunca). Sirve `vp_live_2026-07-15.json` (14.814 entidades) y se controla por `POST /__control`. En la app nueva el falso es el del caché (y el de la API del laboratorio), a `services/`.
- `harness.js`: app real en proceso con reloj inyectable. Falla el test si el falso recibe un pedido JSON sin `agency_id` (solo se permite el protobuf global).
- `mapwalk.js`: derivación independiente de la expectativa desde el map (no usa la implementación).
- `e2e-server.js`: levanta el falso y luego el servidor contra él (TTL 0, fecha fija 2026-07-15, reloj `BONDI_FAKE_NOW`). Sirve la config con el servicio apagado salvo que el test intercepte su servicio falso; responde los feriados con `dates: []`.
- Fixtures: `node test/fetch_fixtures.js` descarga snapshots nuevos.
- Los E2E interceptan el CDN y sirven onnxruntime-web desde `node_modules`.
- Sin `page.route` en los tests de zoom, para que funcione el caché del navegador.

## Otros tests de backend de referencia

`prediccion_paridad.test.js`, `prediccion_calidad.test.js`, `tiempos_ping.test.js` (`Cache-Control: no-store` y descarga por pedido, `snapshotTs`, `ts_age_s`, ETA con `CABA_TS_OFFSET_S`), `instalar_modelo.test.js`, `feriados.test.js`, `vercel_bundle.test.js` (solo en `test:full`; no se porta: ver `no-portado.md`), `rumbo.test.js`, `avance.test.js`, `pasos.test.js`, `servicio.test.js`, `ubicacion.test.js`, `paradas_compartidas.test.js`, `official_ref.test.js`, `prediccion_fila.test.js`, `prediccion_texto.test.js`, y los E2E `app.spec.js`, `prediccion.spec.js`, `servicio.spec.js`, `suavidad.spec.js`, `zoom.spec.js`, `transicion.spec.js`, `consola.spec.js`. El test de colocación de íconos de Leaflet es geométrico (±3 px).

## Rutas completas de los tests y soportes de referencia (app actual)

Backend: `test/backend/avance.test.js`, `test/backend/feriados.test.js`, `test/backend/instalar_modelo.test.js` (base del validador de `red/paquete/`), `test/backend/official_ref.test.js`, `test/backend/paradas_compartidas.test.js`, `test/backend/pasos.test.js`, `test/backend/prediccion_calidad.test.js`, `test/backend/prediccion_fila.test.js`, `test/backend/prediccion_paridad.test.js`, `test/backend/prediccion_texto.test.js`, `test/backend/rumbo.test.js`, `test/backend/servicio.test.js`, `test/backend/tiempos_ping.test.js`, `test/backend/ubicacion.test.js`.
No se portan: `test/backend/ramal_cuandosubo.test.js` (parche de ramal de CuandoSubo) y `test/backend/vercel_bundle.test.js` (bundle de las funciones de Vercel); ver `no-portado.md`.

E2E: `test/e2e/app.spec.js`, `test/e2e/consola.spec.js` (laboratorio), `test/e2e/prediccion.spec.js`, `test/e2e/servicio.spec.js`, `test/e2e/suavidad.spec.js`, `test/e2e/transicion.spec.js`, `test/e2e/zoom.spec.js`. Configuración: `playwright.config.js`.

Soporte y fixtures: `test/support/e2e-server.js`, `test/support/fake_ba_api.js`, `test/support/harness.js`, `test/support/mapwalk.js`, `test/fixtures/path_parity.json`, `test/fixtures/vp_live_2026-07-15.json`.

Línea de comandos del backend rápido: `--test-skip-pattern="bundle de api"` saltea el test de bundle de Vercel (que no se porta). El fixture de paridad actual se generó con `python -m prediccion.scripts.gen_path_parity_fixture --export data/ml/export/<versión> --out ../proyectoconsola/test/fixtures/path_parity.json`; en la app nueva lo genera `red/paquete/` en CI.
