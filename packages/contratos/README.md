# packages/contratos

Tipos y validadores de los contratos: paquete de datos (manifest), lote del caché y recorrido del coche. Los usan el caché y la app. Los contratos se definen y versionan en `docs/contratos/`; acá vive su código.

- **Tareas que lo llenan:** F1.1 (paquete), F1.4 (recorrido), F2.1 (lote).
- **Límites:** sin dependencias de interfaz ni de red; no importa nada de `red/`. La app acepta la versión N y la N−1 de cada contrato y rechaza N+1 sin romperse.
