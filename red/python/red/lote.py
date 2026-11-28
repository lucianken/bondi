"""Identificación de recorrido de toda la flota de un lote (requisito de tiempo de F1.7).

    procesar_lote(lote, historial, paquete, identificador=None, cache=None, procesador=None) ->
    ResultadoLote

`lote` e `historial` tienen la forma del pedido `POST /v1/recorrido`
(`docs/contratos/recorrido.md`):
`lote = {"snapshotTs", "serverTime"?, "coches": [{id, line, lat, lon, ts, speedKmh}]}` y
`historial = {id: [[ts, lat, lon, speedKmh], ...]}` (ascendente, con el ping actual).

Da lo mismo que aplicar `red.recorrido.recorrido_coche` coche por coche (test), más rápido:
- proyección incremental: cada posición se proyecta una vez sobre los recorridos de su línea y se
  reusa en los lotes
  siguientes (`CacheProyecciones`); en régimen solo se proyecta el ping nuevo de cada coche;
- proyección vectorizada por línea (todos los puntos nuevos de la línea contra cada recorrido de una
  vez);
- reparto de líneas entre procesos (`ProcesadorLotes`), cada uno con su caché; cada línea queda
  siempre en el mismo
  proceso para que su caché sirva.
Las reglas de asignación (`geo_assign`, `_sense`) se llaman tal cual, con recorridos que responden
`project` desde la
caché (`red.proyeccion.ShapeProyectado`): no hay una segunda copia de ninguna regla.
"""

from __future__ import annotations

import contextlib
import multiprocessing as mp
from dataclasses import dataclass, field

import numpy as np

from red import path_reference as PR
from red import recorrido as REC
from red.derivados import rumbo_lote, vel_obs
from red.proyeccion import CacheProyecciones, paquete_proyectado
from red.ramal import CocheLote, ContextoLote, IdentificadorRamal, ReglaV0, repartir


@dataclass
class ResultadoLote:
    """recorridos: {id: campo `recorrido`} de cada coche evaluado (línea en el paquete). internos:
    la identificación
    completa de los coches con ping vigente. p: la `p` de cada candidato. derivados: {id: {"rumbo",
    "velObs"}} (solo los
    que existen). motivos: {id: "sin_ts" | "ping_viejo"} de los coches sin ping vigente."""

    recorridos: dict[str, dict] = field(default_factory=dict)
    internos: dict[str, REC.RecorridoCoche] = field(default_factory=dict)
    p: dict[str, dict[str, float]] = field(default_factory=dict)
    derivados: dict[str, dict] = field(default_factory=dict)
    motivos: dict[str, str] = field(default_factory=dict)


def coches_del_lote(lote: dict, historial: dict) -> dict[str, CocheLote]:
    out = {}
    for c in lote["coches"]:
        vid = str(c["id"])
        h = historial.get(vid)
        if h is None:
            h = historial.get(c["id"], [])
        arr = np.asarray(h, dtype=np.float64).reshape(-1, 4) if len(h) else np.empty((0, 4))
        out[vid] = CocheLote(
            vid, str(c["line"]), c["lat"], c["lon"], c.get("ts"), c.get("speedKmh"), arr
        )
    return out


def _vehiculo(c: CocheLote) -> dict:
    return {"lat": c.lat, "lon": c.lon, "ts": c.ts, "speed_mps": (c.speed_kmh or 0.0) / 3.6}


def _historia(c: CocheLote) -> list[dict]:
    return [{"ts": float(r[0]), "lat": float(r[1]), "lon": float(r[2])} for r in c.historial]


def recorridos_de_coches(
    bundle: PR.Bundle, coches: list[CocheLote], cache: CacheProyecciones | None = None
) -> dict[str, REC.RecorridoCoche]:
    """`recorrido_coche` de cada coche (con ping vigente), con la proyección vectorizada y reusada
    entre lotes."""
    cache = cache if cache is not None else CacheProyecciones()
    por_linea: dict[str, list[CocheLote]] = {}
    for c in coches:
        if c.line in bundle.lines:
            por_linea.setdefault(c.line, []).append(c)
    out = {}
    for line, cs in por_linea.items():
        la = [c.lat for c in cs] + [float(x) for c in cs for x in c.historial[:, 1]]
        lo = [c.lon for c in cs] + [float(x) for c in cs for x in c.historial[:, 2]]
        tab = cache.tabla(bundle, line, la, lo)
        proy = paquete_proyectado(bundle, line, tab)
        for c in cs:
            out[c.id] = REC.recorrido_coche(proy, line, _vehiculo(c), _historia(c))
    return out


def _trabajador(conn, root: str) -> None:
    bundle = PR.load_bundle(root)
    cache = CacheProyecciones()
    while True:
        msg = conn.recv()
        if msg is None:
            return
        out = recorridos_de_coches(bundle, msg, cache)
        cache.podar()
        conn.send(out)


class ProcesadorLotes:
    """Procesos que calculan `recorridos_de_coches` repartiendo las líneas; cada uno carga el
    paquete y guarda su caché.
    Usar como contexto (`with ProcesadorLotes(ruta, 2) as pl:`) o llamar `cerrar()`."""

    def __init__(self, root, procesos: int = 2):
        self.root = str(root)
        self.n = procesos
        ctx = mp.get_context("spawn")
        self._conns, self._procs = [], []
        for _ in range(procesos):
            a, b = ctx.Pipe()
            p = ctx.Process(target=_trabajador, args=(b, self.root), daemon=True)
            p.start()
            self._conns.append(a)
            self._procs.append(p)
        self._asignada: dict[str, int] = {}
        self._carga = [0.0] * procesos
        self._segs: dict[str, int] = {}

    def _costo(self, bundle, line: str, n: int) -> float:
        if line not in self._segs:
            self._segs[line] = sum(len(sh.ab_x) for sh in bundle.lines[line].values())
        return float(n * self._segs[line])

    def recorridos(
        self, bundle: PR.Bundle, coches: list[CocheLote]
    ) -> dict[str, REC.RecorridoCoche]:
        por_linea: dict[str, list[CocheLote]] = {}
        for c in coches:
            if c.line in bundle.lines:
                por_linea.setdefault(c.line, []).append(c)
        # Líneas nuevas al proceso menos cargado, de la más cara a la más barata (LPT); las vistas
        # quedan donde estaban.
        nuevas = sorted(
            (ln for ln in por_linea if ln not in self._asignada),
            key=lambda ln: -self._costo(bundle, ln, len(por_linea[ln])),
        )
        for ln in nuevas:
            k = int(np.argmin(self._carga))
            self._asignada[ln] = k
            self._carga[k] += self._costo(bundle, ln, len(por_linea[ln]))
        partes: list[list[CocheLote]] = [[] for _ in range(self.n)]
        for ln, cs in por_linea.items():
            partes[self._asignada[ln]].extend(cs)
        for conn, parte in zip(self._conns, partes, strict=True):
            conn.send(parte)
        out: dict[str, REC.RecorridoCoche] = {}
        for conn in self._conns:
            out.update(conn.recv())
        return out

    def cerrar(self) -> None:
        for conn in self._conns:
            with contextlib.suppress(BrokenPipeError, OSError):
                conn.send(None)
        for p in self._procs:
            p.join(timeout=10)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()


def procesar_lote(
    lote: dict,
    historial: dict,
    paquete: PR.Bundle,
    identificador: IdentificadorRamal | None = None,
    cache: CacheProyecciones | None = None,
    procesador: ProcesadorLotes | None = None,
    diag: bool = False,
    max_ping_age_s: float = REC.MAX_PING_AGE_S,
    servicio: str = "",
    derivados: bool = True,
) -> ResultadoLote:
    """Campo `recorrido` de cada coche del lote (reglas de `recorrido.md`): línea fuera del paquete,
    sin `recorrido`;
    sin `ts` o con el ping más viejo que `max_ping_age_s` respecto de `snapshotTs`, `candidatos:
    []`; el resto, la
    asignación vigente con la `p` del identificador de ramal (por defecto, v0)."""
    identificador = identificador or ReglaV0()
    coches = coches_del_lote(lote, historial)
    snap = lote.get("snapshotTs")
    if snap is None:
        snap = max((c.ts for c in coches.values() if c.ts is not None), default=0.0)
    res = ResultadoLote()
    vigentes = []
    for c in coches.values():
        if c.line not in paquete.lines:
            continue
        if c.ts is None:
            res.motivos[c.id] = "sin_ts"
        elif snap - c.ts > max_ping_age_s:
            res.motivos[c.id] = "ping_viejo"
        else:
            vigentes.append(c)
    if procesador is not None:
        res.internos = procesador.recorridos(paquete, vigentes)
    else:
        cache = cache if cache is not None else CacheProyecciones()
        res.internos = recorridos_de_coches(paquete, vigentes, cache)
        cache.podar()
    con_cand = {vid: rc for vid, rc in res.internos.items() if rc.candidatos}
    ctx = ContextoLote(paquete, float(snap), lote.get("serverTime"), coches, con_cand)
    res.p = repartir(ctx, identificador)
    for vid, m in res.motivos.items():
        r = {"candidatos": [], "version": REC.VERSION_CONTRATO}
        if diag:
            r["diag"] = {"servicio": servicio, "motivo": m}
        res.recorridos[vid] = r
    for vid, rc in res.internos.items():
        res.recorridos[vid] = REC.contrato(rc, res.p.get(vid), diag, servicio)
    if derivados:
        for vid, c in coches.items():
            d = {}
            r = rumbo_lote(c.historial)
            if r is not None:
                d["rumbo"] = r
            v = _vel_obs_coche(paquete, c, res.recorridos.get(vid))
            if v is not None:
                d["velObs"] = v
            if d:
                res.derivados[vid] = d
    return res


def _vel_obs_coche(paquete: PR.Bundle, c: CocheLote, rec: dict | None) -> float | None:
    """velObs sobre el candidato de mayor `p` (el primero), solo con sentido `adelante`
    (`lote.md`)."""
    if not rec or not rec["candidatos"] or rec["candidatos"][0]["sentido"] != REC.ADELANTE:
        return None
    h = c.historial
    if len(h) < 2 or c.ts is None or float(h[-1, 0]) != float(c.ts):
        return None
    sh = paquete.lines[c.line][rec["candidatos"][0]["shape_id"]]
    return vel_obs(
        sh, (float(h[-2, 0]), float(h[-2, 1]), float(h[-2, 2])), (float(c.ts), c.lat, c.lon)
    )
