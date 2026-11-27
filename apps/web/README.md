# apps/web

La app: una base de código, dos builds. `producto` (sin `lab/`) y `laboratorio` (con `lab/`). Vite + TypeScript + React + Tailwind + shadcn/ui, mapa en Leaflet imperativo.

- **Tareas que lo llenan:** F3.1 (base), F3.3 (diseño), F3.4–F3.6 (pantallas), F3.7 (config remota), F4 (PWA).
- **Límites:** el producto no importa `lab/` (el build falla si lo hace); no importa nada de `red/`; no lee credenciales ni habla con la API CABA ni con CuandoSubo: solo con el caché.
- **E2E:** `playwright.config.ts` define Chromium de escritorio y WebKit con perfil de iPhone (tests con la etiqueta `@mobile`). Los tests van en `e2e/`. Con `npm run e2e` sin tests el comando termina bien: la ausencia de tests es esperada hasta F3.4.
