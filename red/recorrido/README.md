# red/recorrido

Servicio de identificación de recorrido (contenedor): importa el paquete `red`, lee cada lote del caché y devuelve el `recorrido` de cada coche (candidatos con `p`, `sentido` y `d_m`). Por dentro puede ser reglas, un prior de ramal o un modelo; la app no lo sabe.

- **Tarea que lo llena:** F1.7 (contrato en F1.4).
- **Límites:** corre en la red interna del Compose, nunca expuesto; el caché le habla solo por HTTP interno. Sin credenciales.

## Qué hay acá

- `Dockerfile`: imagen con `red` sin extras (numpy; sin torch ni onnxruntime), usuario sin privilegios, `python -m red.servicio`. Construir desde la raíz del repo: `docker build -f red/recorrido/Dockerfile -t bondi-recorrido red/python`.
- El código del servicio está en el paquete `red` (`red/python/red/servicio.py`, con la lógica en `red.recorrido`, `red.lote` y `red.ramal`), para que lo cubran la CI y `chequeo_imports`.

Variables (ninguna es una credencial): `RED_PAQUETES` (carpeta de paquetes montada, por defecto `/paquetes`), `RED_PUERTO` (8080), `RED_PROCESOS` (2 en la imagen), `RED_TIMEOUT_LOTE_S` (120), `RED_IDENTIFICADOR` (`v0`), `RED_PAQUETE_INICIAL`. Endpoints y errores: `docs/contratos/recorrido.md`.

Estado (2026-11-30): imagen construida y probada en VMagente: 265 MB, responde a `GET /v1/salud` a 1,4 s del arranque, anda con `--network none`, 81 MiB en reposo y 2 ms por pedido con un paquete sintético. Con la flota completa (~7.000 coches) el lote tarda en esta PC 5,0 s con 1 proceso y 2,8 s con 2 (`RED_PROCESOS=2` en la imagen), contra el tope de 10 s en un vCPU de VPS (≈ ×2): con 1 proceso queda justo. Si un proceso de cálculo muere, falla o no responde en `RED_TIMEOUT_LOTE_S` (120 s), el pedido da 500 con el motivo y el siguiente arranca procesos nuevos. Falta medir la flota real dentro del contenedor con su límite de CPU (F2.2). Detalle: `docs/specs/red-recorrido.md` y `docs/historial.md`.
