# 0001. Frontend

**Estado: propuesta (2026-11-27), pendiente de aprobación del usuario**

## Contexto

La app actual (`proyectoconsola`) es JavaScript sin build: `app.js`, `index.html` y `styles.css` a mano, con un `CLAUDE.md` que llegó a 75 KB porque es la única definición completa de su comportamiento. Funciona, pero:

- No permite usar una librería de componentes (hoja inferior, diálogos, formularios, toasts) sin reescribir cada pieza a mano.
- No permite hacer cumplir por herramienta los límites entre partes que pide el roadmap (el producto no importa `lab/`; `core` no importa interfaz ni red; `apps/` y `packages/` no importan `red/`). Sin módulos tipados y sin build, `dependency-cruiser` y `knip` no tienen sobre qué trabajar.
- El producto y el laboratorio salen como dos builds del mismo commit (ADR 0008); eso exige un build.

Restricción de comportamiento: la app tiene reglas de "sin parpadeo" (actualizar marcadores en el lugar, diff por clave, `setLatLng`, sin redibujar la lista) que no se pueden perder en el rediseño.

## Decisión

- `apps/web` con Vite + TypeScript + React + Tailwind + shadcn/ui, con dos builds (producto y laboratorio).
- shadcn/ui para la interfaz: hoja inferior con Drawer, diálogos, botones, chips, toasts, formularios.
- Mapa en Leaflet detrás de un componente imperativo, sin `react-leaflet`. Las reglas de "sin parpadeo" se conservan: React no redibuja marcadores.
- `packages/core` portado a TypeScript **sin cambios de comportamiento** (ajuste al recorrido, ETA, agrupado, textos, destino, `pasos`, `avance`, `rumbo`).
- Cambiar Leaflet por MapLibre queda fuera, salvo que ADR 0005 lleve a teselas vectoriales propias y Leaflet no las maneje bien.

## Alternativas descartadas

- **JavaScript sin build** (lo de hoy): no permite shadcn ni las reglas de CI por partes (límites, código muerto, build que falla si el producto importa `lab/`).
- **`react-leaflet`**: deja a React dueño de los marcadores y reintroduce el redibujado que las reglas de "sin parpadeo" prohíben.
- **MapLibre ya**: cambia el motor de mapa en medio de un porte con rediseño; no hay razón mientras el mapa base siga siendo ráster (ADR 0005).

## Consecuencias

- Gana: componentes accesibles ya hechos, tipos compartidos con los contratos (`packages/contratos`), límites verificables en CI.
- Cuesta: reescribir `app.js`, `index.html`, `styles.css` y `consola.js`; una cadena de build y dependencias que actualizar.
- Riesgo: porte con rediseño en el medio. Mitigación del roadmap: specs de F0.3 y E2E portados como contrato, `core` sin cambios de comportamiento, una pantalla por tarea. Un test que haya que cambiar de fondo se discute en la tarea.
- Mantenimiento manual: ninguno propio. Las actualizaciones de dependencias son de desarrollo normal, no de renovación periódica.

## Tareas que dependen de ella

F3.1 (explícita), y por cadena F3.2–F3.8, F4, F5, F7.4.
