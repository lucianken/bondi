# red/paquete

Del checkpoint al paquete publicado: export ONNX con verificación contra el modelo entrenado, fixture de paridad para `packages/core`, armado, validación (hashes, versiones de contrato, recorridos de dibujo idénticos a los del modelo) y publicación en el almacenamiento de objetos.

- **Tareas que lo llenan:** F1.1 (paquete v0), F1.6 (armado), F1.8 (paquete sin reentrenar).
- **Límites:** `apps/` y `packages/` no importan de acá. La app solo lee el paquete ya publicado.

## Hoy (F1.1, 2026-12-17)

El código vive en el paquete instalable `red`, en `red/python/red/paquete/`, para que lo corran la CI y los tests de `red`. Esta carpeta queda para lo que no es librería (export ONNX, publicación) cuando lleguen F1.6 y F1.8.

- `validar(carpeta)`: reglas R1–R11 del contrato (`docs/contratos/paquete.md`). Falta la paridad ONNX, que es de F1.6.
- `armar(...)` (`armado.py`): arma el paquete desde las fuentes vigentes. Se apoya en `recorridos_paquete.py` (verifica que el modelo y el dibujo sean los mismos recorridos), `catalogo.py` y `calidad_parametros.py`.

Armar el paquete con las fuentes de producción (hasta el corte, `proyectoconsola`), desde la carpeta `Dondeestaelbondi`:

```
python -m red.paquete armar --export "prediccion colectivos/data/ml/export/<modelo vigente>" \
  --line-shapes proyectoconsola/data/line_shapes --paradas proyectoconsola/public/data/paradas \
  --label-map proyectoconsola/LABEL_LINE_MAP.json --calidad bondi/red/datos/calidad_por_linea.json \
  --salida <carpeta>
python -m red.paquete validar <carpeta>/<paquete>
```

Primer paquete real: `20261217-02`, con el modelo `path_v4_l1_s1_r20261215d`. Tiene 129 líneas (todas habilitadas), 674 recorridos y pesa 22,8 MB (recorridos 18,9 MB, ONNX 2,65 MB, paradas compartidas 1,0 MB). La habilitación y los avisos coinciden con `proyectoconsola/public/config/prediccion.json`. Todavía no se publica: el almacenamiento y la publicación son F1.6 y F2.1.
