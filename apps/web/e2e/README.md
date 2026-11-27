# apps/web/e2e

Tests E2E de Playwright del producto. Los portados de `proyectoconsola` son el contrato del comportamiento (F3.4–F3.6); se adaptan al arranque nuevo, no a la implementación.

- **Tarea que lo llena:** F3.4–F3.6.
- **Proyectos:** todo test corre en Chromium de escritorio, salvo los que llevan `@mobile` en el título: esos corren solo en WebKit con perfil de iPhone (layout y dispositivo).
- Mientras la carpeta no tenga tests, `npm run e2e` sale sin error (`--pass-with-no-tests`) y el job `e2e` de la CI se saltea la instalación de navegadores y lo avisa.
