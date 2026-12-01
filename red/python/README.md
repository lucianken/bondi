# red/python

Proyecto Python del paquete `red` (Python 3.13): las reglas de producción y la referencia de inferencia, una sola vez. Las importan el servicio de identificación de recorrido (F1.7) y `prediccion colectivos` (por versión). Tareas que lo llenaron: F1.5 (`docs/specs/red-reglas.md`) y F1.7 (`docs/specs/red-recorrido.md`).

## Qué contiene

| Módulo | Qué es | Origen en `prediccion colectivos` |
|---|---|---|
| `red.geo_assign` | asignación de un ping a recorrido y sentido: compatibilidad (`TOL_M`, `MARGIN_M`), sentido por geometría y por historial (`trailing_run`), máscaras del pipeline, `manifest_params` | `prediccion/v2/geo_assign.py` (entero) |
| `red.path_reference` | referencia numpy de la inferencia: `load_bundle`, `Shape`, `encode_time`, `state_vector`, `build_segments`, `eta_on_shape(s)`, `user_shapes`, `snap_to_route`, `last_bus`, `predict_from_raw` (con `snapshot_ts`, `ts_offset_s` y `eta0_s`) | `prediccion/replay/pinned/path_reference.py` (superset de `inference/path_reference.py`; sin el envoltorio `forward_fraction`, sin uso) |
| `red.stops` | paradas por tramo: `project_stops`, `load_shape_stops(lines, shapes_dir)`, `stop_features_np` | `prediccion/models/stops.py` |
| `red.geometria` | `ShapeIndex` (con modo `fast`), `ShapeGeo`, `haversine_m`, `polyline_length_m` | `pipeline/projector.py` y `models/geo.py` (partes) |
| `red.label_map` | carga de `LABEL_LINE_MAP.json` y vigencias: `load_label_line_data`, `resolve_label_line_index`, `resolve_label_line_map`, `load_label_line_map` | `pipeline/shapes_io.py` (parte) |
| `red.tiempo` | `encode_time_np` (hora de Buenos Aires y día de la semana, vectorizado) | `v2/rows.py` (parte) |
| `red.recorrido` | identificación de recorrido de un coche: `recorrido_coche` (compatibles, sentido, `d_m`), `desde_recorrido` (lo que depende del punto del usuario), `contrato` (campo `recorrido` del lote) | nuevo (F1.7): las dos mitades de `predict_from_raw` |
| `red.lote` | toda la flota de un lote: `procesar_lote`, `ProcesadorLotes` (líneas repartidas entre procesos) | nuevo (F1.7) |
| `red.proyeccion` | `proyectar` (vectorizada, igual a `Shape.project`) y `CacheProyecciones` (proyecciones reusadas entre lotes) | nuevo (F1.7) |
| `red.ramal` | enchufe del identificador de ramal: `IdentificadorRamal`, `ContextoLote`, `ReglaV0`, `PriorTabla`, `repartir`, `cargar_identificador` | nuevo (F1.7) |
| `red.derivados` | `rumbo`, `vel_obs`, `ultimos_pasos` (último paso de algún coche por parada; con el coche excluido da `last_bus`) | `public/rumbo.js` de `proyectoconsola`; el resto nuevo |
| `red.grabacion` | lectura de un día grabado de la NUC, lotes minuto a minuto y `python -m red.grabacion` (parquet) | lectura: `pipeline/reader.py` + `v2/day.py: read_day` (misma reconstrucción) |
| `red.servicio` | servicio HTTP (`POST /v1/recorrido`, carga de paquetes, salud) con la biblioteca estándar; lo corre `red/recorrido/Dockerfile` | nuevo (F1.7) |

`red.__version__` es la versión instalada (la de `pyproject.toml`); `prediccion colectivos` la registra en el `meta` de cada dataset y corrida.

Ninguna función tiene un directorio de recorridos por defecto: quien llama pasa la ruta (hoy `proyectoconsola/data/line_shapes`, hasta el corte).

`replay/core.py: memoized()` de `prediccion colectivos` reemplaza en tiempo de ejecución `Shape.project`, `_sense`, `eta_on_shapes` y `last_bus` de `red.path_reference` y `direction_from_geometry` de `red.geo_assign`. No renombrarlos sin cambiar el replay.

Los seis módulos de F1.5 se movieron tal cual (salvo `predict_from_raw`, que en F1.7 pasa a delegar en `red.recorrido`): `diff --strip-trailing-cr` contra el original muestra solo imports, rutas y los extras de la spec. Por eso quedan fuera de `ruff format` y con algunas reglas de lint apagadas (`pyproject.toml`) hasta que se cierre la ventana de mudanza.

## Dependencias

- Base: `numpy`. El servicio de identificación de recorrido instala `red` sin extras.
- Extra `referencia`: `onnxruntime` (corre la red en `Bundle.session`).
- Extra `proyeccion`: `scipy` (modo `fast` de `ShapeIndex`).
- Extra `grabaciones`: `pyarrow` (salida parquet de `red.grabacion`).
- `dev`: `pytest`, `ruff`, `vulture`.

Los extras se importan solo dentro de funciones; `tools/chequeo_imports.py` falla si `red` importa algo que no sea librería estándar, `red` o una dependencia declarada, o si importa un extra a nivel de módulo.

## Instalación

Desde un tag de `bondi` (`red-vX.Y.Z`), por HTTPS con las credenciales de Git ya guardadas en la PC (sin tokens en archivos ni variables de entorno; la clave SSH de la PC no tiene acceso a GitHub):

```
pip install "red[referencia,proyeccion] @ git+https://github.com/lucianken/bondi@red-v0.2.0#subdirectory=red/python"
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

## Identificación de recorrido (F1.7)

```
from red import path_reference as PR
from red.lote import procesar_lote, ProcesadorLotes
from red.proyeccion import CacheProyecciones

bundle = PR.load_bundle(export)
cache = CacheProyecciones()                     # una por servicio; se reusa lote a lote
res = procesar_lote(lote, historial, bundle, cache=cache)   # lote/historial: la forma de POST /v1/recorrido
res.recorridos["1234"]   # {"candidatos": [{shape_id, p, sentido, d_m}], "version": 1}
res.derivados["1234"]    # {"rumbo": 90, "velObs": 6.3}
with ProcesadorLotes(export, procesos=2, timeout_s=120) as pl:  # mismas salidas, líneas en 2 procesos
    res = procesar_lote(lote, historial, bundle, procesador=pl)
```

`ProcesadorLotes` no se cuelga: si un proceso muere, falla o no responde en `timeout_s`, cierra todos y levanta `red.lote.ErrorProcesador` (el servicio responde 500); el lote siguiente arranca procesos nuevos con las cachés vacías.

Servicio: `python -m red.servicio` (variables `RED_PAQUETES`, `RED_PUERTO`, `RED_PROCESOS`, `RED_TIMEOUT_LOTE_S`, `RED_IDENTIFICADOR`, `RED_PAQUETE_INICIAL`; ver el docstring). Imagen: `docker build -f red/recorrido/Dockerfile -t bondi-recorrido red/python`.

### Enchufar un identificador de ramal

Un identificador de ramal pone la `p` de cada candidato; la asignación (candidatos, sentido, `d_m`) no cambia. Interfaz y reglas en `red/ramal.py` y en la spec (`red-recorrido.md`, "Enchufe del identificador de ramal"):

```
class MiPrior:
    nombre = "mi-prior"
    historial_s = 900                # historial por coche que necesita (s)
    def asignar(self, ctx):          # ctx: ContextoLote (paquete, hora, flota entera, recorridos con candidatos)
        return {vid: {e.shape_id: peso(e) for e in rc.candidatos} for vid, rc in ctx.recorridos.items()}
```

Se elige por nombre: `v0`, `tabla:<ruta.json>` (`PriorTabla`, prior fijo por `shape_id`) o `<módulo>:<objeto>[=<arg>]` (cualquier clase importable). Un coche sin respuesta, o con todo en 0, queda con 1/n.

**El prior de cabecera de `prediccion colectivos`** (`prediccion/replay/prior_ramal.py`, que no se mueve: es investigación) se enchufa con un adaptador que vive allá, por ejemplo `experiments/servicio_recorrido/prior.py`:

```
from prediccion.replay.prior_ramal import PriorCtx

class PriorCabecera:
    historial_s = 1200
    def __init__(self, arg):          # "2026-09-15|data/ml/replay/prior|token"
        self.dia, self.dir, self.modo = arg.split("|")
        self.nombre, self.ctx = f"prior_{self.modo}", {}
    def asignar(self, ctx):
        out = {}
        for vid, rc in ctx.recorridos.items():
            if rc.line not in self.ctx:
                self.ctx[rc.line] = PriorCtx.load(self.dia, rc.line, ctx.paquete.lines[rc.line], self.dir)
            pc, comp = self.ctx[rc.line], [{"shape_id": e.shape_id} for e in rc.candidatos]
            e = pc.event(vid, ctx.snapshot_ts)
            w = None if e is None else pc.weights(e, ctx.snapshot_ts, "prior", self.modo, comp)
            if w is not None:
                out[vid] = {k["shape_id"]: float(x) for k, x in zip(comp, w)}
        return out
```

y se corre sobre el día, desde la raíz de `prediccion colectivos` (para que importe `experiments` y `prediccion`):

```
python -m red.grabacion --grabacion Z:/grabaciones/2026-09-15.ndjson.gz \
    --paquete data/ml/export/path_v4_l1_s1_r20261126 --label-map LABEL_LINE_MAP.json \
    --identificador "experiments.servicio_recorrido.prior:PriorCabecera=2026-09-15|data/ml/replay/prior|token" \
    --salida data/ml/replay/recorrido/2026-09-15_prior_token.parquet --procesos 2
```

`PriorCtx` usa `P_eventos.parquet`, precalculado con el día entero (`causal/eventos.py` y `modelo.py`): sirve para medir, no para producción, donde las salidas y la revelación del ramal se detectan en línea (ver la spec). La salida tiene una fila por (lote, coche, candidato) con `p`; para la vara de producto, el replay toma el lote más reciente ≤ t de cada coche y calcula P(pasa por la parada) = suma de las `p` de sus candidatos que sirven la parada, con las reglas i/ii/iii de `prior_ramal.list_for`. Ese adaptador del replay también vive en `prediccion colectivos`.

## Prueba de equivalencia (local, no CI)

`tests/test_equivalencia.py` (marcador `equivalencia`, excluido por defecto) importa en paralelo el código original de `prediccion colectivos` (solo lectura) y `red`, y exige salidas idénticas: los casos del fixture de paridad por las tres versiones de `predict_from_raw` (viva, fijada del replay y `red`) y por `desde_recorrido(recorrido_coche(...))`; un día de grabación (primitivas sobre todos los pings y el replay completo con `red` en lugar de `pinned/`); y, sobre el mismo día, la lectura de `red.grabacion` contra `read_day`, `procesar_lote` (1 y 2 procesos, con caché) contra `recorrido_coche` coche por coche cada 10 min (`RED_EQUIV_LOTE_CADA_S`), y `ultimos_pasos` contra `last_bus` del original.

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
