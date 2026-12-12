# 0003. Límites entre partes y paquete de datos

**Estado: aprobada (2026-11-27)**

## Contexto

Hoy las reglas de producción están repartidas entre dos proyectos: `proyectoconsola` (app, recorridos de dibujo, `LABEL_LINE_MAP`) y `prediccion colectivos` (asignación, sentido, modelo, export). Tres hechos:

- **La 42 y el Trambus (2026-11-25/27).** Con los desvíos del Trambus se rehicieron los recorridos de dibujo de la 42; los recorridos del modelo de `path_v4_l1_s1` siguieron siendo los viejos. La app dibujaba el recorrido correcto y decía que no venía ningún coche, porque los coches quedaban fuera del recorrido del modelo. Se arregló reexportando el modelo a mano.
- **Contrato 2.3 (2026-11-16).** La regla de sentido `trailing_run` obligó a portar código a la app (ver ADR 0006): la misma regla existe en Python y en JS.
- **Espejos.** `LABEL_LINE_MAP.json` se espeja entre proyectos; hay dos fuentes vivas.

`prediccion colectivos` pesa 1,9 GB de investigación, con `legacy/`, `docs_old/`, código del A3 y `data/ml` versionado. `proyectoconsola` tiene un `CLAUDE.md` de 75 KB.

## Decisión

- Todo lo de producción en un repo, `bondi` (privado, `lucianken/bondi`): la app (producto y laboratorio), su backend (`services/`) y la red (`red/`: datos fuente, reglas, servicio de identificación de recorrido, armado del paquete).
- **La app consume y `red/` produce.** La app no tiene reglas propias y no importa nada de `red/` (lo verifica la CI). Solo lee el paquete publicado y el lote del caché.
- **Cada regla existe una sola vez, en `red/`**, importada por el servicio de identificación de recorrido y por la investigación (`prediccion colectivos` importa el paquete Python `red` por versión, tag de git, y la registra en el `meta` de datasets y corridas).
- **Paquete inmutable por versión**, con `manifest.json` (versión, sha256 y tamaño por archivo, versión de cada contrato, versión de `red`). Todo lo que describe la red viaja en un solo corte: `LABEL_LINE_MAP`, recorridos y paradas, modelo ONNX, parámetros de ubicación del punto, calidad por línea. Los recorridos de dibujo, los del servicio de identificación de recorrido y los del modelo son los mismos archivos.
- **El servidor es dueño de la versión activa:** `red/` publica y propone; el servidor activa cuando el caché y el servicio de identificación de recorrido lo cargaron y validaron. Volver atrás es activar la anterior. La app sigue la versión del lote y nunca mezcla archivos de dos versiones.
- La CI verifica los límites: `dependency-cruiser` y chequeo de imports en Python; `knip` y `vulture` para código muerto; `CLAUDE.md` ≤ 8 KB.
- `prediccion colectivos` queda como laboratorio de investigación: su salida es un checkpoint; no corre nada de producción.
- Transición (roadmap): `proyectoconsola` congelado hasta el corte; los datos fuente se mudan a `red/datos/` en el corte (F1.2, F1.3), nunca antes.

## Alternativas descartadas

- **Producción en `prediccion colectivos`:** hereda 1,9 GB de investigación, `legacy/` y código del A3, y no admite CI.
- **Repo productor aparte (red separada de la app):** la cadena paquete → recorrido → app no se prueba entera en una CI y los contratos se publican entre repos.

## Consecuencias

- Gana: el caso de la 42 deja de ser posible (validador: recorridos de dibujo idénticos a los del modelo); un cambio de recorridos sale como paquete nuevo sin tocar la app (F1.8); una sola CI prueba toda la cadena; vuelta atrás por versión.
- Cuesta: mover código que ya funciona (F1.5: pipeline y replay deben dar los mismos resultados con `red` importado, sobre un día fijo); durante la ventana de F1.5 se congelan archivos en `prediccion colectivos`; las versiones de `red` se suben a mano en la investigación cuando cambia una regla (decisión de desarrollo, no renovación periódica).
- Riesgo: que mover las reglas rompa la investigación (mitigación: la prueba de F1.5 antes de borrar la copia); más trabajo dentro del plazo (F1.2 y F1.3 pueden esperar al corte; F1.5–F1.7 no).
- Mantenimiento manual: ninguno recurrente.

## Tareas que dependen de ella

F0.1, F0.4, F1.1–F1.8, F2.1, F3.2, F11.
