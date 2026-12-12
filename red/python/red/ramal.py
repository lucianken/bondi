"""Enchufe del identificador de ramal: quién pone la `p` de cada candidato del `recorrido` (spec
`red-recorrido.md`,
"Enchufe del identificador de ramal").

La asignación geométrica (`red.recorrido.recorrido_coche`) da los candidatos de cada coche, su
sentido y su `d_m`. Un
**identificador de ramal** solo decide cuánto pesa cada candidato. Recibe el lote entero
(`ContextoLote`: cada coche con
su historial, la flota, la hora y el paquete) y devuelve, por coche, un peso por candidato:

    class MiIdentificador:
        nombre = "mi-prior"
        historial_s = 5400          # historial que necesita (s); el caché manda al menos esto
        def asignar(self, ctx: ContextoLote) -> dict[str, dict[str, float]]:
            return {vid: {shape_id: peso, ...}, ...}

Reglas del enchufe (`repartir`):
- Un coche ausente de la respuesta, o con todos los pesos en 0, lleva la regla v0 (1/n).
- Los pesos se normalizan a suma 1 entre los candidatos del coche. Un candidato con peso 0 se omite
  del `recorrido`.
- Un `shape_id` que no es candidato del coche, o un peso negativo o no finito, es un error
  (`ValueError`): el lote se
  publica sin `recorrido` antes que con una `p` inventada.
- El identificador no cambia candidatos ni sentido ni `d_m`: eso es de la asignación (y del
  contrato).
"""

from __future__ import annotations

import importlib
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np

from red import geo_assign as G
from red.path_reference import Bundle
from red.recorrido import RecorridoCoche, p_uniforme

TZ_BA = timedelta(hours=-3)  # hora de Buenos Aires (UTC-3 fijo, como `path_reference.encode_time`)


@dataclass
class CocheLote:
    """Un coche del lote: último ping e historial (n, 4) `[ts, lat, lon, speedKmh]` ascendente, con
    el ping actual."""

    id: str
    line: str
    lat: float
    lon: float
    ts: float | None
    speed_kmh: float | None
    historial: np.ndarray


@dataclass
class ContextoLote:
    """Lo que ve un identificador de ramal en cada lote.

    coches: toda la flota del lote con línea resuelta (no solo los que tienen candidatos).
    recorridos: los coches evaluados por la asignación, con al menos un candidato.
    """

    paquete: Bundle
    snapshot_ts: float
    server_time: float | None
    coches: dict[str, CocheLote]
    recorridos: dict[str, RecorridoCoche]

    def hora_local(self) -> datetime:
        """Hora del lote (`snapshotTs`) en Buenos Aires, sin zona."""
        return datetime.fromtimestamp(self.snapshot_ts, UTC).replace(tzinfo=None) + TZ_BA

    def dia_semana(self) -> int:
        """0 = lunes (la misma convención que `dow` del modelo)."""
        return self.hora_local().weekday()


@runtime_checkable
class IdentificadorRamal(Protocol):
    nombre: str
    historial_s: float

    def asignar(self, ctx: ContextoLote) -> Mapping[str, Mapping[str, float]]: ...


class ReglaV0:
    """Servicio v0: `p` = 1/n entre los candidatos (regla 8 de `recorrido.md`)."""

    nombre = "v0"
    historial_s = float(G.HISTORY_WINDOW_S)

    def asignar(self, ctx: ContextoLote) -> dict[str, dict[str, float]]:
        return {vid: p_uniforme(rc) for vid, rc in ctx.recorridos.items()}


class PriorTabla:
    """Prior fijo leído de una tabla: peso por `shape_id` y línea, igual a cualquier hora.
    Implementación de prueba del
    enchufe (no es un modelo). JSON: `{"nombre": "...", "lineas": {"<línea>": {"<shape_id>": peso,
    ...}}}`. Un
    candidato que no figura en la tabla de su línea pesa 0; una línea que no figura queda con la
    regla v0."""

    historial_s = float(G.HISTORY_WINDOW_S)

    def __init__(self, tabla: Mapping, nombre: str = "tabla"):
        self.nombre = str(tabla.get("nombre", nombre))
        self.lineas = {
            str(ln): {str(s): float(w) for s, w in ws.items()} for ln, ws in tabla["lineas"].items()
        }

    @classmethod
    def desde_archivo(cls, ruta) -> PriorTabla:
        return cls(json.loads(Path(ruta).read_text(encoding="utf-8")), Path(ruta).stem)

    def asignar(self, ctx: ContextoLote) -> dict[str, dict[str, float]]:
        out = {}
        for vid, rc in ctx.recorridos.items():
            ws = self.lineas.get(rc.line)
            if ws is not None:
                out[vid] = {e.shape_id: ws.get(e.shape_id, 0.0) for e in rc.candidatos}
        return out


def repartir(ctx: ContextoLote, identificador: IdentificadorRamal) -> dict[str, dict[str, float]]:
    """`p` de cada candidato de cada coche de `ctx.recorridos`, según el identificador y las reglas
    del enchufe."""
    pesos = identificador.asignar(ctx) or {}
    out = {}
    for vid, rc in ctx.recorridos.items():
        cand = {e.shape_id for e in rc.candidatos}
        w = pesos.get(vid)
        if w:
            extra = set(w) - cand
            if extra:
                raise ValueError(
                    f"{identificador.nombre}: coche {vid} con pesos para recorridos que no son "
                    f"candidatos: {sorted(extra)}"
                )
            bad = [s for s, x in w.items() if not (math.isfinite(x) and x >= 0.0)]
            if bad:
                raise ValueError(
                    f"{identificador.nombre}: coche {vid} con pesos negativos o no finitos: {bad}"
                )
            tot = float(sum(w.values()))
            if tot > 0.0:
                out[vid] = {s: float(w.get(s, 0.0)) / tot for s in cand}
                continue
        out[vid] = p_uniforme(rc)
    return out


def cargar_identificador(spec: str | None) -> IdentificadorRamal:
    """Identificador por nombre: `v0` (o vacío), `tabla:<ruta.json>`, o
    `<módulo>:<objeto>[=<argumento>]` (un objeto o
    una clase importable; con `=arg`, se llama con ese string). Así la investigación enchufa su
    modelo sin tocar `red`."""
    if not spec or spec == "v0":
        return ReglaV0()
    if spec.startswith("tabla:"):
        return PriorTabla.desde_archivo(spec[len("tabla:") :])
    mod, _, obj = spec.partition(":")
    if not obj:
        raise ValueError(f"identificador desconocido: {spec!r}")
    obj, _, arg = obj.partition("=")
    x = getattr(importlib.import_module(mod), obj)
    if isinstance(x, type) or (callable(x) and not isinstance(x, IdentificadorRamal)):
        x = x(arg) if arg else x()
    if not isinstance(x, IdentificadorRamal):
        raise TypeError(f"{spec}: no cumple IdentificadorRamal (nombre, historial_s, asignar)")
    return x
