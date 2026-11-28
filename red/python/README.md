# red/python

Proyecto Python del paquete `red` (Python 3.13): las reglas de producción y la referencia de inferencia, una sola vez. Las importan el servicio de estado (F1.7) y `prediccion colectivos` (por versión). Tarea que lo llenó: F1.5 (`docs/specs/red-reglas.md`).

## Qué contiene

| Módulo | Qué es | Origen en `prediccion colectivos` |
|---|---|---|
| `red.geo_assign` | asignación de un ping a recorrido y sentido: compatibilidad (`TOL_M`, `MARGIN_M`), sentido por geometría y por historial (`trailing_run`), máscaras del pipeline, `manifest_params` | `prediccion/v2/geo_assign.py` (entero) |
| `red.path_reference` | referencia numpy de la inferencia: `load_bundle`, `Shape`, `encode_time`, `state_vector`, `build_segments`, `eta_on_shape(s)`, `user_shapes`, `snap_to_route`, `last_bus`, `predict_from_raw` (con `snapshot_ts`, `ts_offset_s` y `eta0_s`) | `prediccion/replay/pinned/path_reference.py` (superset de `inference/path_reference.py`; sin el envoltorio `forward_fraction`, sin uso) |
| `red.stops` | paradas por tramo: `project_stops`, `load_shape_stops(lines, shapes_dir)`, `stop_features_np` | `prediccion/models/stops.py` |
| `red.geometria` | `ShapeIndex` (con modo `fast`), `ShapeGeo`, `haversine_m`, `polyline_length_m` | `pipeline/projector.py` y `models/geo.py` (partes) |
| `red.label_map` | carga de `LABEL_LINE_MAP.json` y vigencias: `load_label_line_data`, `resolve_label_line_index`, `resolve_label_line_map`, `load_label_line_map` | `pipeline/shapes_io.py` (parte) |
| `red.tiempo` | `encode_time_np` (hora de Buenos Aires y día de la semana, vectorizado) | `v2/rows.py` (parte) |

`red.__version__` es la versión instalada (la de `pyproject.toml`); `prediccion colectivos` la registra en el `meta` de cada dataset y corrida.

Ninguna función tiene un directorio de recorridos por defecto: quien llama pasa la ruta (hoy `proyectoconsola/data/line_shapes`, hasta el corte).

`replay/core.py: memoized()` de `prediccion colectivos` reemplaza en tiempo de ejecución `Shape.project`, `_sense`, `eta_on_shapes` y `last_bus` de `red.path_reference` y `direction_from_geometry` de `red.geo_assign`. No renombrarlos sin cambiar el replay.

Los seis módulos se movieron tal cual: `diff --strip-trailing-cr` contra el original muestra solo imports, rutas y los extras de la spec. Por eso quedan fuera de `ruff format` y con algunas reglas de lint apagadas (`pyproject.toml`) hasta que se cierre la ventana de mudanza.

## Dependencias

- Base: `numpy`. El servicio de estado instala `red` sin extras.
- Extra `referencia`: `onnxruntime` (corre la red en `Bundle.session`).
- Extra `proyeccion`: `scipy` (modo `fast` de `ShapeIndex`).
- `dev`: `pytest`, `ruff`, `vulture`.

Los extras se importan solo dentro de funciones; `tools/chequeo_imports.py` falla si `red` importa algo que no sea librería estándar, `red` o una dependencia declarada, o si importa un extra a nivel de módulo.

## Instalación

Desde un tag de `bondi` (`red-vX.Y.Z`), por HTTPS con las credenciales de Git ya guardadas en la PC (sin tokens en archivos ni variables de entorno; la clave SSH de la PC no tiene acceso a GitHub):

```
pip install "red[referencia,proyeccion] @ git+https://github.com/lucianken/bondi@red-v0.1.0#subdirectory=red/python"
```

En el Python de `prediccion colectivos` va sin el extra `referencia` (`red[proyeccion]`, declarado en `prediccion/requirements-train.txt`): ese entorno trae `onnxruntime-gpu`, que da el mismo módulo `onnxruntime`, y con el extra pip instala además el `onnxruntime` de CPU encima.

Para iterar, editable desde un clon local parado en el tag: `pip install -e "<clon>/red/python[referencia,proyeccion]"`.

Desarrollo (con un venv propio, no el del PATH):

```
pip install -e "red/python[dev,proyeccion]"
cd red/python
ruff check . && ruff format --check .
vulture
python tools/chequeo_imports.py
pytest
```

## Prueba de equivalencia (local, no CI)

`tests/test_equivalencia.py` (marcador `equivalencia`, excluido por defecto) importa en paralelo el código original de `prediccion colectivos` (solo lectura) y `red`, y exige salidas idénticas: los casos del fixture de paridad por las tres versiones de `predict_from_raw` (viva, fijada del replay y `red`), y un día de grabación (primitivas sobre todos los pings y el replay completo con `red` en lugar de `pinned/`).

Necesita un entorno con las dependencias de `prediccion colectivos` (pandas, pyarrow, onnxruntime, scipy) y `red` instalado. Para no tocar el Python de la investigación: un venv con `--system-site-packages` y `pip install --no-deps -e red/python`.

```
set RED_EQUIV_PREDICCION=C:\Users\LK\Documents\Dondeestaelbondi\prediccion colectivos
set RED_EQUIV_FIXTURE=C:\Users\LK\Documents\Dondeestaelbondi\proyectoconsola\test\fixtures\path_parity.json
set RED_EQUIV_GRABACIONES=Z:/grabaciones
cd red/python
pytest -m equivalencia -s tests/test_equivalencia.py
```

Opcionales: `RED_EQUIV_MODELO` (por defecto el export del `model_version` del fixture), `RED_EQUIV_RECORRIDOS`, `RED_EQUIV_DIA` (2026-09-15), `RED_EQUIV_LINEAS` (26,39,42,168), `RED_EQUIV_SALIDA` (JSON con el resumen). La parte del día tarda: correrla con `prediccion/scripts/keep_awake.py <pid>` vigilando el proceso.

## Límites

`red` no importa de `prediccion colectivos` ni de `apps/`, `packages/` ni `services/` (solo el test de equivalencia, que no corre en la CI, importa `prediccion colectivos`).
