# Servicio de identificación de recorrido (F1.7). Construir desde la raíz del repo, con contexto red/python:
#   docker build -f red/recorrido/Dockerfile -t bondi-recorrido red/python
# Solo `red` sin extras (numpy): sin torch ni onnxruntime. Sin credenciales ni puertos publicados (red interna del
# Compose). Los paquetes se montan en /paquetes (solo lectura).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    RED_PAQUETES=/paquetes RED_PUERTO=8080 RED_PROCESOS=2

COPY . /src/red-python
RUN pip install /src/red-python && rm -rf /src/red-python \
    && useradd --system --no-create-home --uid 10001 recorrido \
    && python -c "import importlib.util as u, red.servicio; assert u.find_spec('onnxruntime') is None and u.find_spec('torch') is None"

USER recorrido
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request as r; r.urlopen('http://127.0.0.1:8080/v1/salud', timeout=4)"
CMD ["python", "-m", "red.servicio"]
