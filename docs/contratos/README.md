# docs/contratos

Contratos versionados entre las partes de `bondi`. Cada uno lleva número de versión; la app acepta la versión actual y la anterior (N y N−1) y rechaza la siguiente sin romperse (sigue con lo que tenía, sin mezclar).

- **Regla:** no se cambian sin el usuario; un cambio es una versión nueva.
- **Tipos y validadores:** `packages/contratos` (paquete, lote, recorrido), usados por el caché y por la app.

| Contrato | Archivo | Versión vigente | Estado | Tarea |
|---|---|---|---|---|
| Paquete de datos | [`paquete.md`](paquete.md) | 1 | propuesta (2026-11-27) | F1.1 |
| Lote del caché | [`lote.md`](lote.md) | 1 | propuesta (2026-11-27) | F2.1 (campos definidos en F1.4) |
| Recorrido del coche | [`recorrido.md`](recorrido.md) | 1 | propuesta (2026-11-27) | F1.4 |
| Modelo de ETA | [`modelo.md`](modelo.md) | 2.3 (numeración heredada de `INFERENCIA_PATH.md`) | propuesta (2026-11-27) | F1.1, F1.5, F1.6 |

Estados posibles: `propuesta (fecha)`, `aprobado (fecha)`, `reemplazado por la versión N`. Hasta que figure `aprobado`, no se implementa nada contra el contrato.

## Cómo se relacionan

```
red/ ──arma──> paquete (paquete.md) ──carga──> caché + servicio de identificación de recorrido
                                                   │  POST /v1/recorrido (recorrido.md, red interna)
caché ──publica──> lote (lote.md) ──> app ──usa──> modelo (modelo.md) con el recorrido y el paquete
```

- El **paquete** trae lo que describe la red (recorridos, modelo, `LABEL_LINE_MAP`, parámetros, calidad). El servidor es dueño de la versión activa.
- El **recorrido** es lo que el servicio calcula por coche; el caché lo adjunta al **lote**. Cada lote dice con qué `paquete` se calculó.
- El **modelo** define cómo se calcula el ETA dado un `recorrido`, un punto y el paquete; sirve igual si corre en el teléfono o en el servidor; corre en el teléfono (decidido 2026-11-28, ver Roadmap).

## Origen

- `modelo.md` sale de `prediccion colectivos/prediccion/INFERENCIA_PATH.md` (contrato de inferencia 2.3) sin su §4 (asignación del cliente), que pasó a `recorrido.md`. Al aprobarse, el original en `prediccion colectivos` queda como referencia histórica; la referencia ejecutable es `red/python/red/`.
- `lote.md` sale de la forma actual de la API del caché (`SPEC_servicio_flota_historial.md`, sección 4) y de `docs/specs/servicio-historial.md`, sin historial (ADR 0006).
- Los "campo a definir en F1.4" de `docs/specs/` (`servicio-historial.md`, `avance-rumbo.md`, `prediccion.md`, `consola.md`) se resuelven en `lote.md` y `recorrido.md`. Al aprobar los contratos, esas marcas se reemplazan por una referencia.
