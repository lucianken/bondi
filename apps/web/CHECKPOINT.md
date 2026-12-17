# CHECKPOINT F3.1: base de `apps/web`

## Hecho
- Vite 8 + TypeScript + React 19 + Tailwind 4 (`@tailwindcss/vite`) en `apps/web`; shadcn/ui configurado (`components.json`, `cn`).
- Dos builds por modo de Vite (`producto` / `laboratorio`), salida en `dist/<modo>`.
- Mapa imperativo Leaflet 1.9 sin `react-leaflet`, mapa base ArcGIS gris claro (ADR 0005), diff por clave y `setLatLng`.
- Pantalla mínima (`src/App.tsx`) que monta el mapa; en el laboratorio muestra la insignia `LABORATORIO`.
- Chequeos del repo en verde; CI con paso de build.

## Decisiones
- **Distinción de builds:** modo de Vite. Las ADR no lo fijan; es lo más simple. El producto resuelve `@lab-extensiones` a un módulo vacío y el laboratorio a `lab/index.ts`, así `src/` no importa `lab/` (dependency-cruiser lo verifica) y el código del lab no entra al bundle del producto (lo verifica `test/builds.test.ts`).
- **Insignia del laboratorio** (`lab/insignia`, con `lab.json`): función mínima para poder probar el aislamiento; F3.8 la reemplaza o borra.
- **Sin ESLint:** el repo no lo usa; la barrera son `tsc` estricto, knip y dependency-cruiser. No lo agregué.
- **Tests de mapa en jsdom** (docblock `@vitest-environment jsdom`), sin tocar la config raíz.
- **URL de teselas** copiada de la conocida del servicio ArcGIS World_Light_Gray_Base (no leí `proyectoconsola`); verificar contra la de la app actual y contra F2.7.
- `tailwindcss` en `ignoreDependencies` de knip (se usa desde el CSS, que knip no ve).

## Falta
- Ícono provisorio: `public/icon.svg`, copia de `proyectoconsola/public/icon.svg` (P4 de `docs/porte.md`, 2026-12-12) hasta F2.8.
- Sin PWA (F4), sin sistema de diseño ni componentes shadcn (F3.3), sin pantallas (F3.4–F3.6), sin puntos de extensión salvo la insignia (F3.8), sin E2E (F3.4).
- Mapa: solo marcadores; paradas, trazo y popup llegan con F3.5. `config.ts` hace de override de teselas en tests de E2E futuros (hoy solo por opción `urlTeselas`).

## Correr
Desde la raíz, con `C:\` en mayúscula en Windows:
```
npm install
npm run check
npm run build -w @bondi/web     # los dos builds
npm run dev -w @bondi/web       # producto
npm run dev:lab -w @bondi/web   # laboratorio
```

## Lockfile y CI (2026-12-12)
La primera CI del PR falló en `npm ci` (job `node`): `Missing: @emnapi/core@1.11.3, @emnapi/runtime@1.11.3 from lock file`. El `@napi-rs/wasm-runtime` de primer nivel (opcional, wasm) los pide como peer. El npm 11 de Windows no los anota en el lock, y el npm 10 que trae Node 22 en la CI exige que estén. Se regeneró el lock con `npm install --package-lock-only` usando el npm 10 de Node 22 en Linux (WSL, Node portable en `/tmp`). Ese lock pasa `npm ci` con npm 10 y con npm 11 en Linux, y en Windows. **Si se cambian dependencias desde Windows, puede volver a pasar:** regenerar el lock así antes del push.
