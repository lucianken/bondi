# 0006. Identificación de recorrido (asignación y ramal)

**Estado: aprobada (2026-11-27), con un cambio al aprobar (ver al final)**

## Contexto

Para predecir, cada coche necesita saber qué recorrido está haciendo, en qué sentido y a qué distancia del inicio. El ramal real del coche es desconocido en tiempo real (problema central del producto: 39 = 3 ramales × ida/vuelta = 6 shapes en las líneas con ramales).

Hoy esa asignación corre en el teléfono: `core.js` porta `geo_assign.py` y la referencia de inferencia. Eso tiene un costo concreto:

- **Contrato 2.3 (2026-11-16).** La regla de sentido `trailing_run` (racha final de pings, `forward_fraction` ≥ 0,6, avance neto ±40 m) nació en Python y obligó a portar código a la app. MAE del próximo coche en 3–7 min: 97 s con la regla, 107 s sin parche de ramal y 94 s con el parche de CuandoSubo (ARQUITECTURA §4.5, §5).
- Cada mejora (prior de ramal, asignación probabilística, ARQUITECTURA §11 ítem 3) exigiría portar a JS y verificar paridad, y desplegar la app a los teléfonos.
- El parche de ramal de CuandoSubo queda fuera de producción por decisión del usuario: costo medido +13 s de MAE del próximo coche en las 12 líneas que cubría (107 s contra 94 s, 6 días).

## Decisión

- Un **servicio de identificación de recorrido** en `red/recorrido/`, contenedor que corre junto al caché. Importa el paquete `red`. El caché le pasa cada lote por HTTP interno (con el historial de 4 h y la flota; ventana fijada por decisión del usuario, 2026-12-08); él devuelve el `recorrido` por coche, y el caché lo adjunta antes de publicar.
- Forma del recorrido (contrato 3): `recorrido: { candidatos: [{ shape_id, p, sentido, d_m }], version }`. Por dentro puede ser el juego de reglas de hoy, un prior de ramal o un modelo: la app no lo sabe.
- Versión v0 (F1.7): la asignación vigente tal cual (`geo_assign.py` + `trailing_run`), con `p` = 1/n entre los compatibles con sentido conocido. El producto arranca con la calidad actual, sin el parche de CuandoSubo.
- En el teléfono queda solo lo que depende del punto del usuario: ubicar el punto sobre los recorridos, el ETA con el ONNX para cada candidato, agrupar y presentar según `p` y `sentido`.
- Un coche sin `recorrido` se dibuja en el mapa y no se predice.
- Si el servicio no responde a tiempo, el caché publica el lote sin `recorrido` y alerta.

## Alternativas descartadas

- **Asignación portada al JS con paridad (lo de hoy):** cada cambio de lógica obliga a portar código a la app, como pasó con el contrato 2.3.

## Consecuencias

- Gana: cambios de lógica, parámetros o de reglas a modelo no tocan la app. Solo cambia la forma del `recorrido` (versión nueva del contrato, N−1 aceptada). Una sola implementación de la asignación, la misma del entrenamiento.
- Cuesta: un servicio más en el servidor, con latencia por lote (el contrato fija un tiempo máximo de respuesta); la app depende del `recorrido` para predecir.
- Riesgo: lanzar sin parche de ramal (+13 s de MAE en 12 líneas) hasta que una versión del servicio mejore la identificación del ramal. Aceptado por el usuario.
- Mantenimiento manual: ninguno.

## Tareas que dependen de ella

F1.4, F1.7, F2.1, F3.2, F3.6, F3.8 (panel de diagnóstico), F7.3.

## Cambio al aprobar (decisión del usuario, 2026-11-27)

**La app no recibe historial.** El historial de cada coche (4 h desde la decisión del usuario del 2026-12-08, para la memoria del ramal del viaje anterior; antes 20 min) es procesamiento del servidor y no viaja a la app. Por coche, el lote trae solo:
- el último ping y los datos que ya usa la app (`id`, `interno`, `plate`, `lat`, `lon`, `ts`, `snapshotTs`, `speedKmh`, `agency`);
- el `recorrido` (candidatos con `p`, `sentido`, `d_m`);
- lo que la app hoy deriva del historial, ya calculado en el servidor: rumbo del coche (flechita) y velocidad observada sobre el recorrido (banda de avance).

Así, con una sola descarga, la app tiene todo para predecir. La lista de campos es parte del contrato del lote (F1.4) y se versiona: se agregan campos cuando una función los necesita; no se mandan "por las dudas". Consecuencias: el lote es más chico, la app no guarda historial (ni en memoria ni en `localStorage`), y desaparece el "primer minuto ciego" del lado de la app, porque el recorrido ya viene calculado con todo el historial del servidor.
