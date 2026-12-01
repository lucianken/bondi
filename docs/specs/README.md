# Specs de comportamiento

Extraídas del `CLAUDE.md` de `proyectoconsola` (F0.3). Describen el comportamiento vigente que la app nueva (`bondi`) tiene que cumplir. Cada sección de cada spec dice si es **producto**, **laboratorio** o **ambos** (tabla "Qué va a cada lado" del `ROADMAP.md`). Los `data-testid`, textos visibles, claves de `localStorage`, números y umbrales son contrato de los E2E: se mantienen tal cual.

Las cronologías y mediciones que explican el porqué están en `../historial.md`; las specs lo citan ("ver historial: ...") y no lo repiten. Lo que no se porta y el motivo está en `no-portado.md`.

| Spec | Qué define |
|---|---|
| `inicio.md` | Home: buscador por prefijo, recientes, favoritas, chips con color. |
| `linea.md` | Pantalla de línea: mapa, hoja inferior, encabezado de parada, "Líneas en esta parada", leyenda, vista al abrir y al cambiar de línea, transición entre líneas, ubicación del dispositivo, avisos. |
| `mapa.md` | Comportamiento del mapa: sin parpadeo, zoom sin escalado ni teselas estiradas, trabajo pesado con el mapa quieto, marcadores, popup, paradas, teselas. |
| `prediccion.md` | Predicción en el teléfono: punto del usuario, habilitación, calidad baja, carga diferida, ETA anunciado, feriados y `dow`, grupos, lista, fila, chip, destino, textos; y la regla de asignación actual que pasa al servicio de identificación de recorrido. |
| `avance-rumbo.md` | Banda de avance (chevrons) y flechita de rumbo. |
| `servicio-historial.md` | Cliente del caché: arranque en caliente, reuso, cadencia, reintentos, campos del coche (sin historial de pings). |
| `pasos.md` | Botón "Pasó", su registro y exportar. |
| `consola.md` | Modo consola (laboratorio). |
| `identificacion.md` | Sufijo → línea, `LABEL_LINE_MAP` v3 con vigencias, fecha de Buenos Aires, pendientes, bbox AMBA, solo líneas 1–199. |
| `recorridos-paradas.md` | Formato de recorridos y paradas, paradas compartidas, `officialRef`, línea 148 sin recorrido. |
| `tests.md` | Estrategia de tests: E2E en paralelo, mobile solo donde importa, esperas sin sleeps, API falsa, paridad, sin change detectors. |
| `no-portado.md` | Lo que NO se porta, con motivo y la decisión del roadmap que lo respalda. |
| `red-reglas.md` | F1.5 (propuesta): paquete Python `red`; mudanza de la asignación, el sentido, la carga de recorridos y del map, las paradas por tramo y la referencia de inferencia desde `prediccion colectivos`, con la prueba de equivalencia sobre un día fijo. |
| `red-paquete.md` | F1.6 y F1.8 (propuesta): export ONNX, verificación contra el checkpoint, validador (recorridos de dibujo idénticos a los del modelo), fixture de paridad en CI, publicación inmutable, y paquete nuevo sin reentrenar. |
| `red-recorrido.md` | F1.7 (propuesta): servicio de identificación de recorrido v0 (la asignación vigente en un contenedor), su prueba contra la app actual y la medición de CPU y memoria que decide el ETA en teléfono o servidor. |
