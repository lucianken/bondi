# ADR: registros de decisiones de arquitectura

Una ADR registra una decisión de arquitectura de `bondi`: el problema, qué se decidió, qué se descartó y qué cuesta. Se escriben en F0.2 del `ROADMAP.md`. El roadmap es el documento rector; las ADR fijan las decisiones que el roadmap da por tomadas.

## Estados

- `propuesta`: escrita, pendiente de aprobación del usuario. Las tareas que dependen de ella no empiezan.
- `aprobada`: el usuario la aprobó (con fecha). Vigente.
- `reemplazada por NNNN`: otra ADR la sustituye. Queda en el repo como historia.

## Reglas

- Una ADR aprobada no se cambia sin el usuario. Si una tarea choca con ella, se para y se propone una ADR nueva que la reemplaza; la vieja pasa a `reemplazada por NNNN`.
- Las correcciones de forma (ortografía, enlaces, IDs de tareas) no cambian el estado; el resto sí.
- El usuario aprueba una por una. Al aprobar, se anota la fecha en la línea de estado.
- Condiciones externas que no se verificaron (licencias, términos de uso, límites) figuran como "a verificar en F2.7" con la pregunta concreta. No se afirman.
- Estilo: estado vigente, directo, sin depender del chat. Los incidentes se anotan como hecho fechado.

## Índice

| ADR | Tema | Estado |
|---|---|---|
| [0001](0001-frontend.md) | Frontend | aprobada (2026-11-27) |
| [0002](0002-servidor.md) | Servidor | aprobada (2026-11-27) |
| [0003](0003-limites-y-paquete.md) | Límites entre partes y paquete de datos | aprobada (2026-11-27) |
| [0004](0004-android.md) | Android | aprobada (2026-11-27) |
| [0005](0005-mapa-base.md) | Mapa base | aprobada (2026-11-27) |
| [0006](0006-identificacion-de-recorrido.md) | Identificación de recorrido (asignación y ramal) | aprobada con un cambio (2026-11-27) |
| [0007](0007-geocodificador.md) | Geocodificador | aprobada como dirección; detalle en F7 (2026-11-27) |
| [0008](0008-producto-y-laboratorio.md) | Producto y laboratorio | aprobada (2026-11-27) |
| [0009](0009-medicion-por-capas.md) | Medición por capas: identificación, ETA y presentación | aprobada (2026-12-03) |
| [0010](0010-recorridos-propios.md) | Recorridos: base OSM más una capa propia, con vigencias por fecha | aceptada (2026-12-07) |
| [0011](0011-terminos-de-las-fuentes.md) | Términos de uso de las fuentes | propuesta (2026-11-30) |

## Plantilla

```markdown
# NNNN. Título

**Estado: propuesta (AAAA-MM-DD), pendiente de aprobación del usuario**

## Contexto
El problema concreto, con hechos, fechas y números.

## Decisión
Qué se hace. Nada que no esté en el roadmap.

## Alternativas descartadas
- Alternativa: por qué no.

## Consecuencias
- Gana:
- Cuesta:
- Riesgo:
- Mantenimiento manual: ninguno / cuál (como contra explícita).

## Tareas que dependen de ella
IDs del roadmap.
```
