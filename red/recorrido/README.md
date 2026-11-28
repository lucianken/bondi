# red/recorrido

Servicio de identificación de recorrido (contenedor): importa el paquete `red`, lee cada lote del caché y devuelve el `recorrido` de cada coche (candidatos con `p`, `sentido` y `d_m`). Por dentro puede ser reglas, un prior de ramal o un modelo; la app no lo sabe.

- **Tarea que lo llena:** F1.7 (contrato en F1.4).
- **Límites:** corre en la red interna del Compose, nunca expuesto; el caché le habla solo por HTTP interno. Sin credenciales.

## Qué hay acá

- `Dockerfile`: imagen con `red` sin extras (numpy; sin torch ni onnxruntime), usuario sin privilegios, `python -m red.servicio`. Construir desde la raíz del repo: `docker build -f red/recorrido/Dockerfile -t bondi-recorrido red/python`.
- El código del servicio está en el paquete `red` (`red/python/red/servicio.py`, con la lógica en `red.recorrido`, `red.lote` y `red.ramal`), para que lo cubran la CI y `chequeo_imports`.

Variables (ninguna es una credencial): `RED_PAQUETES` (carpeta de paquetes montada, por defecto `/paquetes`), `RED_PUERTO` (8080), `RED_PROCESOS` (2 en la imagen), `RED_IDENTIFICADOR` (`v0`), `RED_PAQUETE_INICIAL`. Endpoints y errores: `docs/contratos/recorrido.md`.

Estado (2026-11-28): el `Dockerfile` está escrito y no se construyó (la PC de desarrollo no tiene Docker); tamaño de imagen, arranque y prueba sin red quedan para cuando se construya (F2.2 o una corrida en VMagente).
