# apps/web

La app: una base de código, dos builds. `producto` (sin `lab/`) y `laboratorio` (con `lab/`). Vite + TypeScript + React + Tailwind + shadcn/ui, mapa en Leaflet imperativo.

- **Tareas que lo llenan:** F3.1 (base), F3.3 (diseño), F3.4–F3.6 (pantallas), F3.7 (config remota), F4 (PWA).
- **Límites:** el producto no importa `lab/` (el build falla si lo hace); no importa nada de `red/`; no lee credenciales ni habla con la API CABA ni con CuandoSubo: solo con el caché.
- **E2E:** `playwright.config.ts` define Chromium de escritorio y WebKit con perfil de iPhone (tests con la etiqueta `@mobile`). Los tests van en `e2e/`. Con `npm run e2e` sin tests el comando termina bien: la ausencia de tests es esperada hasta F3.4.

## Base (F3.1)

- **Dos builds por modo de Vite:** `npm run build:producto` (`dist/producto`) y `npm run build:laboratorio` (`dist/laboratorio`); `npm run dev` / `npm run dev:lab` para desarrollo. El alias `@lab-extensiones` apunta a `src/extensiones-vacias.ts` en el producto y a `lab/index.ts` en el laboratorio; `src/` nunca nombra `lab/`.
- **Prueba de aislamiento:** `test/builds.test.ts` construye los dos y verifica que el bundle del producto no contiene código de `lab/`.
- **Mapa:** `src/mapa/mapa-leaflet.ts` (imperativo, mapa base de ADR 0005) y `src/mapa/Mapa.tsx` (envoltorio de React).
- **shadcn/ui:** `components.json` y `src/lib/utils.ts` listos; los componentes se agregan por pantalla con `npx shadcn@latest add <componente>` desde `apps/web`.
