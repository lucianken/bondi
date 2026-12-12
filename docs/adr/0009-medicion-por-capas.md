# 0009. Medición por capas: identificación, ETA y presentación

**Estado: aprobada (2026-12-03)**

## Contexto

Hasta 2026-12-03 la vara de producto de `prediccion colectivos` (`prediccion/replay/`, ARQUITECTURA §5) evaluaba una copia de la presentación de la app vieja (grupos «Viene» / «Puede venir», tope de 5 coches, «primer coche anunciado») y usaba esas cifras para decidir cambios de modelo y de asignación:

- **MAE del próximo coche** (banda de ETA real 3–7 min): compara el primero de la lista con el primer coche que llega. En v4 da 117 s contra 54 s del ETA por coche. 18 s de esos 117 son «otro coche de la lista llega antes» (orden entre coches, sin importancia para el usuario) y los casos de bondi fantasma, coche que ya pasó y bondi no anunciado se cobran en segundos contra otro coche (563, 277 y 484 s de error medio), no como fallos de la lista. La banda se arma con el tiempo real de paso (selección por el resultado): con la banda por ETA anunciado, la ventaja de la regla `ctrl_min` (82 contra 140 s) desaparece (166 contra 162 s).
- **Bondi fantasma / no anunciado** sobre los 5 listados: dependen del tope de la lista, del orden y del agrupamiento; un cambio que solo mueve coches de grupo las cambia sin que mejore la identificación (etapa 5a del prior de ramal).
- **Calidad por línea** del paquete (`calidad.json`: `mae_proximo_s`, `fantasma_pct`, `no_anunciado_pct`) y los avisos de calidad baja de 22 líneas salieron de esa vara.

La arquitectura de `bondi` ya separa las partes (ADR 0006): `red/recorrido` informa por coche `candidatos: [{shape_id, p, sentido, d_m}]`; el teléfono calcula el ETA y decide grupos, orden y lista. La medición no seguía esa separación.

## Decisión

Cada parte se mide sola, con su propia vara, y ninguna vara usa la presentación de otra.

**Capa 1 — Identificación de recorrido** (`red/recorrido`; la vara vive en `prediccion colectivos`, que tiene la verdad ex post).
- Unidad: (coche con ping vigente, parada adelante en alguno de sus candidatos, instante t). P = suma de las `p` de los candidatos que sirven la parada. Verdad y = el coche cruza firme la parada en (t, t + 40 min]; «ya pasó» cuenta como y = 0; los no verificables se excluyen y se informa cuántos.
- Conjunto principal: pares con ETA a la parada entre 2 y 15 min (el rango en que el usuario decide), con ETA = ETA del modelo − antigüedad del ping, sin la corrección provisoria del reloj de CABA (`CABA_TS_OFFSET_S`); 15–40 min se informa aparte. Debajo de 2 min («ahora» / llegando, incluido el coche que ya pasó dentro de la resolución del dato) se informa aparte y no cuenta como bondi fantasma ni como no anunciado (cambio del 2026-12-03, con la ADR ya aprobada, decisión del usuario).
- Métricas titulares:
  1. **Bondi fantasma** = Σ P·(1 − y) / Σ P: parte de la probabilidad informada que va a pasos que no ocurren.
  2. **Bondi no anunciado** = Σ (1 − P)·y / Σ y: parte de los pasos reales a los que se les dio probabilidad de no pasar.
  3. **Brier** de P (resume las dos y la calibración), con diagrama de calibración como diagnóstico.
- Con P de 0 o 1 las dos primeras son las tasas clásicas, sobre todos los coches visibles en vez de sobre una lista.
- Estratos fijos: línea (macro, cada línea pesa igual) y multi-ramal contra un solo recorrido; parada antes o después de la divergencia de los ramales (tronco compartido / tramo exclusivo); coche con ramal ya revelado por sus pings o no; parada a ≤ 2 km de la cabecera; banda de ETA.
- El destino del usuario no necesita una métrica propia: un coche que pasa por una parada del tramo exclusivo del ramal R es un coche que «te lleva» a un destino de R; la capa 1 lo mide en esas paradas.
- Intervalos: bootstrap por cluster línea → día → parada, pareado entre variantes.

**Capa 2 — ETA** (modelo ONNX). La vara del modelo de ARQUITECTURA §5 (`eval_seen` / `eval_heldout`, banda de ETA real 3–7 min: MAE y % que llega antes de lo anunciado > 60 s), sin cambios. Mide el ETA de cada coche por su propio recorrido real, así que no depende de la identificación ni de la presentación.

**Capa 3 — Presentación** (`packages/core` y la app).
- Se mide con el código real de la app, en un replay del laboratorio, tomando las capas 1 y 2 como entrada. Nunca con una copia de la presentación dentro de la investigación.
- Métricas por conjunto, sin identidad de coche ni orden: para cada bondi que pasa en ≤ 10 min, distancia al tiempo anunciado más cercano (tope 10 min); para cada tiempo anunciado ≤ 15 min, distancia al paso real más cercano; y bondi fantasma / no anunciado de la lista mostrada.
- Una mejora de presentación no se presenta como mejora de identificación ni de ETA, y al revés.

**Queda fuera de toda decisión:** MAE del próximo coche anunciado; cualquier banda armada con el tiempo real de paso en el replay; «sin aviso firme» (indicador de la app); reglas que convierten P en grupos con umbrales (i / ii / iii, `ctrl_min`, criterios de activación por línea).

**`p` del contrato `recorrido`:** la suma de las `p` de un coche es ≤ 1. El resto (1 − Σ p) es la probabilidad de que el coche no haga ninguno de sus candidatos hacia adelante (quieto en la cabecera, viaje que se corta, fuera de servicio). v0 sigue sumando 1.

**Calidad por línea del paquete:** provisoria hasta tener la capa 1 por línea. Los avisos `calidad`/`nota` vigentes se mantienen; `mae_proximo_s` sale del contrato y `fantasma_pct` / `no_anunciado_pct` pasan a ser los de la capa 1.

## Alternativas descartadas

- **Seguir con la vara de producto del titular:** mide presentación como si fuera modelo (ver Contexto).
- **Una sola métrica de conjunto para todo (Chamfer o CRPS de la espera):** mezcla de nuevo identificación y presentación; queda como métrica de la capa 3.
- **Medir solo logloss de ramal en la cabecera:** no dice cuánto cambia P en la parada (en la etapa 5a la correlación entre la ganancia de logloss por línea y el efecto en el replay fue 0,03).

## Consecuencias

- Gana: un cambio en `red/recorrido` se juzga solo por la capa 1; uno de modelo, por la capa 2; uno de la app, por la capa 3. Los informes basados en el titular (ARQUITECTURA §5 hasta 2026-12-03) dejan de guiar decisiones.
- Cuesta: escribir la vara de la capa 1 (persistir P de todos los coches visibles y la verdad de paso) y volver a medir la línea de base v0 y las líneas con aviso de calidad.
- Riesgo: la verdad de la capa 1 usa el recorrido ex post (acuerdo con CuandoSubo 91–97 %; en la 39, ramal A, 74 %).
- Mantenimiento manual: ninguno.

## Tareas que dependen de ella

F1.4 (contrato `recorrido`: `p` con suma ≤ 1), F1.6 (`calidad.json`), F3 en adelante (vara de la capa 3), F7 (ponderación por calidad). En `prediccion colectivos`: ARQUITECTURA §5 y §11 (ítems 0, 2, 3, 4, 10, 12).
