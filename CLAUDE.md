# bondi

App de predicción de colectivos de Buenos Aires (PWA instalable en iOS, TWA en Android): el ETA corre en el teléfono y el backend es uno solo, cacheado por Cloudflare.

## Reglas que no se negocian

1. **La línea de un coche sale solo del sufijo del label**, vía `LABEL_LINE_MAP`. Nunca de `route_id`, `trip_id` ni `start_time`.
2. **La app consume, `red/` produce.** Todo lo que calcula, decide una regla o es verdad de datos (sufijo → línea, recorridos, asignación, ramal, modelo) lo define `red/` y llega en el paquete publicado o en el `recorrido` del coche. `apps/`, `packages/` y `services/` no importan nada de `red/` (lo verifica la CI).
3. **Cada regla existe una sola vez, en `red/`.** El servicio de identificación de recorrido y la investigación (`prediccion colectivos`) importan el mismo código. Sin copias.
4. **El producto solo habla con el caché.** Nunca con la API CABA ni con CuandoSubo. Las credenciales de CABA viven solo en `services/cache` y `services/lab-api`; nada fuera de `services/` lee variables de entorno de credenciales.
5. **El producto nunca tiene código ni pantallas del laboratorio:** `apps/web` fuera de `lab/` no importa `lab/`.
6. **`packages/core` no toca interfaz ni red:** sin DOM, React, `fetch` ni `http`.
7. **Tests de comportamiento observable** (entradas, salidas, efectos, contratos públicos). Sin change detector tests: nada que replique la implementación o verifique qué métodos internos se llaman y en qué orden.
8. **DNS:** en todo lo que corra en la red de la casa (PC, VMs, contenedores, scripts, Docker, red), solo `192.168.0.18` (Pi-hole) y `192.168.0.1` (router), en ese orden. Nunca DNS públicos, ni de respaldo.
9. **Ramas:** una sesión nunca cambia de rama en una carpeta que puede usar otra sesión. Para trabajo aislado, un worktree aparte.
10. **Sin mantenimiento manual escondido:** nada que haya que renovar a mano (tokens, pruebas gratis, certificados, builds de tienda). Si una tarea lo necesita, la spec lo dice como contra y propone cómo automatizarlo.
11. **Sin deuda:** nada de carpetas `legacy/` ni scripts de una sola vez; lo viejo se borra (queda en git). Las cronologías van al historial de git y a `docs/historial.md`, nunca a este archivo.

## Cómo trabaja un agente

- **Orden de lectura:** este archivo → `docs/ROADMAP.md` → la spec de la tarea en `docs/specs/` → las ADR y contratos que cite. No hace falta el chat.
- **Una tarea = un ID del roadmap** (p. ej. `F3.4`), una rama, y una **spec aprobada por el usuario antes del código**. La spec dice a qué parte pertenece (`core`, producto, laboratorio, backend, red); si no lo dice, es de laboratorio.
- Las **ADR y los contratos no se cambian sin el usuario**. Si una tarea choca con una, se frena y se propone una ADR o una versión de contrato nueva.
- **Terminado** = CI verde + spec actualizada al estado real + fila de la tabla de estado del roadmap marcada con fecha y commit.
- **Antes de cualquier push**, correr localmente `npm run check` y los chequeos de Python de abajo, y que den verde: cada falla de la CI le manda un email al usuario. El código va por rama y PR; a `main` directo solo docs.
- Los errores se anotan como hecho fechado, con lo que afectaron, en la spec o en `docs/historial.md`.

## Índice

- `docs/ROADMAP.md`: documento rector (objetivo, qué vive dónde, contratos, fases, tabla de estado). Su sección "Transición" dice cómo conviven `bondi`, `proyectoconsola` y `prediccion colectivos` hasta el corte.
- `docs/adr/`: 0001-frontend, 0002-servidor, 0003-limites-y-paquete, 0004-android, 0005-mapa-base, 0006-identificacion-de-recorrido, 0007-geocodificador, 0008-producto-y-laboratorio, 0009-medicion-por-capas, 0010-recorridos-propios.
- `docs/specs/`: comportamiento de cada módulo de la app (lo llena F0.3).
- `docs/contratos/`: paquete de datos, lote del caché, recorrido del coche, inferencia.
- `docs/porte.md`: inventario de lo que se porta desde `proyectoconsola` y `prediccion colectivos`.
- Cada carpeta de código tiene un `README.md` con qué va, qué tarea la llena y qué límites le aplican.

## Estructura

```
packages/core           ETA, punto del usuario, agrupado, destino (TS, sin DOM ni red)
packages/identificacion aplica LABEL_LINE_MAP (caché y API del laboratorio)
packages/contratos      tipos y validadores de los contratos
apps/web (+ lab/)       una app, dos builds: producto y laboratorio
services/cache          único consumidor de la API CABA; dueño de la versión activa
services/lab-api        vuelta directa a CABA, solo laboratorio
red/datos               LABEL_LINE_MAP, recorridos, paradas
red/python/red          paquete Python: asignación, sentido, entradas del modelo
red/recorrido              servicio de identificación de recorrido (contenedor)
red/paquete             export ONNX, armado, validación y publicación del paquete
```

## Cómo correr todo localmente

Node >= 22 y Python 3.13. Los comandos de Node se corren desde la raíz.

```
npm install                 # una vez; genera node_modules (usar npm ci para instalar fiel al lock)
npm run typecheck           # tsc --noEmit en cada workspace con TypeScript
npm run knip                # código muerto, archivos y dependencias sin uso
npm run limites             # dependency-cruiser + chequeo de red/DOM en core y de credenciales
npm test                    # vitest (los tests de scripts/ y de cada workspace)
npm run claude-md           # falla si este archivo pasa de 8 KB (8192 bytes)
npm run reporte-lab         # funciones de apps/web/lab con más de 6 semanas sin decisión (solo informa)
npm run build -w @bondi/web # build de producto y de laboratorio (dist/producto, dist/laboratorio)
npm run e2e                 # Playwright (Chromium escritorio y WebKit iPhone); sin tests sale bien
npm run check               # todo lo anterior salvo e2e
```

Playwright, una vez por máquina: `npx playwright install chromium webkit` (en Linux, con `--with-deps`).

Python (con un venv propio, no el del PATH):

```
pip install -e "red/python[dev]"
cd red/python
ruff check . && ruff format --check .
vulture
python tools/chequeo_imports.py     # red solo importa stdlib, red y dependencias declaradas
pytest
```

La CI (`.github/workflows/ci.yml`) corre lo mismo en push y PR a `main`: jobs `node`, `python` y `e2e`. El job `e2e` se saltea, avisándolo, mientras no haya `*.spec.ts` en `apps/web/e2e/`.

Windows: correr Vitest desde un shell cuyo directorio actual tenga la letra de unidad en mayúscula (`C:\...`). Con `c:\...` en minúscula Vitest 4 carga dos copias de sí mismo y los tests fallan con `Cannot read properties of undefined (reading 'config')`.
