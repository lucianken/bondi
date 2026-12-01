"""Servicio de identificación de recorrido por HTTP (`docs/contratos/recorrido.md`), solo con la
biblioteca estándar.

    POST /v1/recorrido                   lote -> {"v", "paquete", "recorridos": {id: recorrido},
    "derivados", "ms"}
    POST /v1/paquetes/<paquete>/cargar   lee <RED_PAQUETES>/<paquete>/, verifica y lo deja listo
    (200 / 422)
    GET  /v1/salud                       {"ok", "paquetes", "servicio"}

Sin estado entre lotes: cada pedido trae el historial que necesita. Lo único que guarda es la caché
de proyecciones
(optimización; un reinicio da los mismos resultados) y los paquetes cargados (el activo y el
anterior; el caché vuelve
a pedir la carga si se reinicia). No carga el ONNX ni importa onnxruntime.

Configuración por entorno (ninguna es una credencial): RED_PAQUETES (carpeta de paquetes, por
defecto /paquetes),
RED_PUERTO (8080), RED_PROCESOS (1), RED_TIMEOUT_LOTE_S (120),
RED_IDENTIFICADOR (v0; ver `red.ramal.cargar_identificador`),
RED_PAQUETE_INICIAL (paquete a cargar al arrancar, opcional).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import sys
import threading
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import red
from red import path_reference as PR
from red.lote import TIMEOUT_LOTE_S, ProcesadorLotes, procesar_lote
from red.proyeccion import CacheProyecciones
from red.ramal import cargar_identificador

MAX_PAQUETES = 2
_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


class PaqueteInvalido(Exception):
    pass


def verificar_archivos(root: Path) -> None:
    """Verifica `sha256` y `bytes` de cada archivo que lista el manifest (`archivos` del paquete o
    `files` del export)."""
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    lista = man.get("archivos") or man.get("files") or {}
    for rel, meta in lista.items():
        f = root / rel
        if not f.is_file():
            raise PaqueteInvalido(f"falta {rel}")
        data = f.read_bytes()
        if len(data) != meta.get("bytes", len(data)) or hashlib.sha256(
            data
        ).hexdigest() != meta.get("sha256"):
            raise PaqueteInvalido(f"{rel}: sha256 o bytes distintos de los del manifest")


class Estado:
    """Paquetes cargados y lo que se necesita para calcular con cada uno."""

    def __init__(
        self,
        carpeta,
        procesos: int = 1,
        identificador: str | None = None,
        timeout_lote_s: float = TIMEOUT_LOTE_S,
    ):
        self.carpeta = Path(carpeta)
        self.procesos = procesos
        self.timeout_lote_s = timeout_lote_s
        self.identificador = cargar_identificador(identificador)
        self.servicio = f"{self.identificador.nombre} · red-{red.__version__}"
        self.paquetes: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()

    def cargar(self, pid: str) -> None:
        if not _ID.match(pid):
            raise PaqueteInvalido("identificador de paquete inválido")
        root = self.carpeta / pid
        if not (root / "manifest.json").is_file():
            raise PaqueteInvalido(f"no existe {pid}")
        verificar_archivos(root)
        try:
            bundle = PR.load_bundle(root)
        except (ValueError, KeyError, OSError) as e:
            raise PaqueteInvalido(str(e)) from e
        pl = (
            ProcesadorLotes(root, self.procesos, self.timeout_lote_s) if self.procesos > 1 else None
        )
        with self.lock:
            viejo = self.paquetes.pop(pid, None)
            self.paquetes[pid] = {"bundle": bundle, "cache": CacheProyecciones(), "procesador": pl}
            while len(self.paquetes) > MAX_PAQUETES:
                _, x = self.paquetes.popitem(last=False)
                if x["procesador"] is not None:
                    x["procesador"].cerrar()
        if viejo is not None and viejo["procesador"] is not None:
            viejo["procesador"].cerrar()

    def calcular(self, pedido: dict) -> dict:
        pid = pedido.get("paquete")
        with self.lock:
            p = self.paquetes.get(pid)
            if p is None:
                raise KeyError(pid)
            t0 = time.perf_counter()
            res = procesar_lote(
                pedido,
                pedido.get("historial") or {},
                p["bundle"],
                self.identificador,
                cache=p["cache"],
                procesador=p["procesador"],
                diag=bool(pedido.get("diag")),
                servicio=self.servicio,
            )
        lineas = p["bundle"].lines
        linea_de = {str(c["id"]): str(c["line"]) for c in pedido["coches"]}
        for vid, rec in res.recorridos.items():
            if any(k["shape_id"] not in lineas[linea_de[vid]] for k in rec["candidatos"]):
                raise RuntimeError(f"coche {vid}: shape_id fuera del paquete {pid}")
        return {
            "v": 1,
            "paquete": pid,
            "recorridos": res.recorridos,
            "derivados": res.derivados,
            "ms": int(round(1000 * (time.perf_counter() - t0))),
        }

    def cerrar(self) -> None:
        for x in self.paquetes.values():
            if x["procesador"] is not None:
                x["procesador"].cerrar()


def _manejador(estado: Estado):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):  # sin registro por pedido (lo mide el caché)
            return

        def _responder(self, code: int, obj) -> None:
            body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if "gzip" in (self.headers.get("Accept-Encoding") or ""):
                body = gzip.compress(body, 5)
                self.send_response(code)
                self.send_header("Content-Encoding", "gzip")
            else:
                self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _cuerpo(self) -> bytes:
            data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
            return data

        def do_GET(self):  # noqa: N802
            if self.path == "/v1/salud":
                return self._responder(
                    200,
                    {"ok": True, "paquetes": list(estado.paquetes), "servicio": estado.servicio},
                )
            return self._responder(404, {"error": "no existe"})

        def do_POST(self):  # noqa: N802
            m = re.fullmatch(r"/v1/paquetes/([^/]+)/cargar", self.path)
            if m:
                self._cuerpo()
                try:
                    estado.cargar(m.group(1))
                except PaqueteInvalido as e:
                    return self._responder(422, {"error": str(e)})
                return self._responder(200, {"ok": True, "paquete": m.group(1)})
            if self.path != "/v1/recorrido":
                return self._responder(404, {"error": "no existe"})
            try:
                pedido = json.loads(self._cuerpo())
                if not isinstance(pedido, dict) or not isinstance(pedido.get("coches"), list):
                    raise ValueError("falta coches")
            except (ValueError, OSError) as e:
                return self._responder(400, {"error": f"pedido inválido: {e}"})
            try:
                return self._responder(200, estado.calcular(pedido))
            except KeyError:
                return self._responder(
                    409, {"error": "paquete no cargado", "paquete": pedido.get("paquete")}
                )
            except (ValueError, RuntimeError, TypeError) as e:
                return self._responder(500, {"error": str(e)})

    return H


def crear_servidor(
    estado: Estado, puerto: int = 8080, host: str = "0.0.0.0"
) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, puerto), _manejador(estado))


def main() -> int:
    estado = Estado(
        os.environ.get("RED_PAQUETES", "/paquetes"),
        int(os.environ.get("RED_PROCESOS", "1")),
        os.environ.get("RED_IDENTIFICADOR") or None,
        float(os.environ.get("RED_TIMEOUT_LOTE_S", TIMEOUT_LOTE_S)),
    )
    inicial = os.environ.get("RED_PAQUETE_INICIAL")
    if inicial:
        estado.cargar(inicial)
    srv = crear_servidor(estado, int(os.environ.get("RED_PUERTO", "8080")))
    print(
        f"servicio de identificación de recorrido en :{srv.server_address[1]} ({estado.servicio})",
        flush=True,
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        estado.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
