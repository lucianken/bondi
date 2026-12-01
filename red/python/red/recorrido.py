"""Identificación de recorrido de un coche: en qué recorrido (ramal y sentido) puede ir y dónde
está.

Es la mitad de `path_reference.predict_from_raw` que depende solo del coche (spec
`red-recorrido.md`, D1):

  recorrido_coche(bundle, line, vehicle, history)  -> RecorridoCoche   (compatibilidad, sentido,
  posición)
  desde_recorrido(bundle, rc, user, now_ts, ...)   -> dict             (lo que depende del punto del
  usuario)

`predict_from_raw(...)` es `desde_recorrido(bundle, recorrido_coche(...), ...)`: mismo resultado,
bit a bit (prueba de
equivalencia en `tests/test_equivalencia.py`). `contrato(rc, p)` lo convierte en el campo
`recorrido` del lote
(`docs/contratos/recorrido.md`): `{candidatos: [{shape_id, p, sentido, d_m}], version, diag?}`.

Las reglas no se escriben acá: se llaman por atributo de módulo (`G.compatible_shapes`,
`G.direction_from_geometry`,
`PR._sense`, `PR.user_shapes`, `PR.last_bus`, `PR.eta_on_shapes`), así los reemplazos de
`memoized()` del replay de
`prediccion colectivos` siguen teniendo efecto.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from red import geo_assign as G
from red import path_reference as PR

VERSION_CONTRATO = 1
ADELANTE = "adelante"
SIN_CONFIRMAR = "sin_confirmar"
FUERA = "coche_fuera_del_recorrido"
# Edad máxima del ping respecto de `snapshotTs` (hoy `maxPingAgeS` de
# `proyectoconsola/public/config/prediccion.json`;
# pasa a `parametros.json` del paquete con F1.6).
MAX_PING_AGE_S = 600.0


@dataclass(frozen=True)
class Evaluado:
    """Resultado de un recorrido de la línea para el coche.

    sentido_conocido: el coche va hacia adelante por ese recorrido (por historial, o sin sentido por
    historial pero con
      sentido por geometría). motivo: None si sentido_conocido; si no, `coche_fuera_del_recorrido`,
      `sin_sentido` o
      `sentido_incoherente`. d_m: proyección del ping sobre el recorrido (solo compatibles). perp_m:
      error perpendicular.
    """

    shape_id: str
    perp_m: float
    d_m: float | None
    sentido_conocido: bool
    motivo: str | None


@dataclass
class RecorridoCoche:
    """Identificación de recorrido de un coche. `evaluados` sigue el orden de los recorridos de la
    línea en el paquete."""

    line: str
    vehicle: dict
    en_modelo: bool
    geo: bool = False
    evaluados: list[Evaluado] = field(default_factory=list)
    n_pings: int = 0

    @property
    def sentido(self) -> str | None:
        """`adelante` si algún recorrido tiene sentido conocido; `sin_confirmar` si solo hay
        compatibles sin sentido."""
        if any(e.sentido_conocido for e in self.evaluados):
            return ADELANTE
        if any(e.motivo == G.REASON_NO_DIRECTION for e in self.evaluados):
            return SIN_CONFIRMAR
        return None

    @property
    def candidatos(self) -> list[Evaluado]:
        """Recorridos candidatos (reglas 4 y 5 de `recorrido.md`): los de sentido conocido o, si no
        hay ninguno, los
        compatibles sin sentido (provisional). Nunca mezclados."""
        known = [e for e in self.evaluados if e.sentido_conocido]
        if known:
            return known
        return [e for e in self.evaluados if e.motivo == G.REASON_NO_DIRECTION]

    @property
    def motivo_vacio(self) -> str | None:
        """Por qué no hay candidatos (`coche_fuera_del_recorrido` o `sin_sentido`); None si los
        hay."""
        if self.candidatos:
            return None
        if all(e.motivo == FUERA for e in self.evaluados):
            return FUERA
        return G.REASON_NO_DIRECTION


def recorrido_coche(
    bundle: PR.Bundle,
    line: str,
    vehicle: dict,
    history: list[dict] | None = None,
    only_shapes: list[str] | None = None,
) -> RecorridoCoche:
    """Recorridos compatibles del coche, su sentido y su posición (reglas 1 a 5 de `recorrido.md`).

    vehicle: {lat, lon, ts, speed_mps?} (último ping). history: pings del coche [{ts, lat, lon}]
    ascendentes (puede traer el
    actual: `_sense` usa solo los anteriores a vehicle["ts"]). only_shapes: los del replay
    (variantes `sentido`/`ramal`).
    """
    if line not in bundle.lines:
        return RecorridoCoche(line, vehicle, en_modelo=False)
    shapes = bundle.lines[line]
    lat, lon = vehicle["lat"], vehicle["lon"]
    comp = {sid: (perp, d) for sid, perp, d in G.compatible_shapes(lat, lon, shapes)}
    geo = G.direction_from_geometry(lat, lon, shapes)
    hist = history or []
    ev = []
    for sid, sh in shapes.items():
        if only_shapes is not None and sid not in only_shapes:
            continue
        if sid not in comp:
            ev.append(Evaluado(sid, sh.project(lat, lon)[1], None, False, FUERA))
            continue
        ok, why = PR._sense(sh, hist, vehicle)
        if not ok and why == G.REASON_NO_DIRECTION and geo:
            ok, why = (
                True,
                None,
            )  # sentido por geometría: el historial no alcanza pero no lo contradice
        ev.append(Evaluado(sid, comp[sid][0], comp[sid][1], ok, why))
    return RecorridoCoche(line, vehicle, True, geo, ev, len(hist))


def desde_recorrido(
    bundle: PR.Bundle,
    rc: RecorridoCoche,
    user: tuple[float, float],
    now_ts: float,
    others: list[dict] | None = None,
    user_kind: str = "punto",
    stop_recorridos: list[str] | None = None,
    snapshot_ts: float | None = None,
    ts_offset_s: float = 0.0,
) -> dict:
    """Lo que depende del punto del usuario: shapes que lo sirven, "ya pasó", "llegando", grupos y
    ETA. Misma salida que
    `path_reference.predict_from_raw` (ver su docstring) con el coche ya identificado por
    `recorrido_coche`."""
    c = bundle.const
    empty = {
        "status": "linea_fuera_del_modelo",
        "eta_s": None,
        "shape_id": None,
        "candidates": [],
        "en_cabecera": False,
        "group": None,
        "depends_on": [],
        "sense": None,
        "compatible": [],
        "provisional": [],
        "discarded": [],
    }
    if not rc.en_modelo:
        return empty
    line, vehicle = rc.line, rc.vehicle
    shapes = bundle.lines[line]
    age = max(0.0, now_ts - vehicle["ts"])
    feat_age = age if snapshot_ts is None else max(0.0, snapshot_ts - vehicle["ts"])
    us = PR.user_shapes(bundle, line, user, user_kind, stop_recorridos)
    cands, compat, discarded = [], [], []
    p_cands, p_compat = (
        [],
        [],
    )  # evaluación provisional: shapes cercanos con sentido aún desconocido (sin_sentido)
    llegando = pasado = near_any = p_llegando = p_pasado = False
    geo = rc.geo
    for e in rc.evaluados:
        sid, sh = e.shape_id, shapes[e.shape_id]
        if e.motivo == FUERA:
            discarded.append({"shape_id": sid, "reason": FUERA})
            continue
        d_p = e.d_m
        near_any = True
        ok, why = e.sentido_conocido, e.motivo
        prov = (not ok) and why == "sin_sentido"
        if not ok:
            discarded.append({"shape_id": sid, "reason": why})
            if not prov:
                continue
        cl, cd = (p_compat, p_cands) if prov else (compat, cands)
        serves, why = us[sid]
        if not serves:
            cl.append({"shape_id": sid, "passes": False, "reason": why})
            if not prov:
                discarded.append({"shape_id": sid, "reason": why})
            continue
        d_t, _ = sh.project(*user)
        rem = d_t - d_p
        if rem < 0:
            if prov:
                p_pasado = True
            else:
                pasado = True
            cl.append({"shape_id": sid, "passes": False, "reason": "ya_paso"})
            if not prov:
                discarded.append({"shape_id": sid, "reason": "ya_paso"})
            continue
        if rem < c["min_rem_m"]:
            if prov:
                p_llegando = True
            else:
                llegando = True
            cl.append({"shape_id": sid, "passes": True, "reason": "llegando"})
            continue
        tlb, lbf = (
            PR.last_bus(c, sh, others or [], d_t, vehicle["ts"])
            if others
            else (PR.STATE_FALLBACK_TLB_S, False)
        )
        cd.append({"shape": sh, "d0": d_p, "rem": rem, "tlb": tlb, "lbf": lbf})
        cl.append({"shape_id": sid, "passes": True, "reason": None})
    res = {
        **empty,
        "compatible": compat,
        "provisional": p_compat if not compat else [],
        "discarded": discarded,
    }
    # Sin ningún shape con sentido conocido: ETA provisional si el usuario queda adelante en algún
    # shape de sentido desconocido.
    provisional = not compat and bool(p_compat)
    if not compat and not provisional:
        res["status"] = "sin_sentido" if near_any else "sin_candidatos"
        return res
    if provisional and not any(k["passes"] for k in p_compat):
        res["status"] = "pasado" if p_pasado else "sin_candidatos"
        return res
    if not provisional and not any(k["passes"] for k in compat):
        res["status"] = "pasado" if pasado else "sin_candidatos"
        return res
    if provisional:
        res["group"] = "provisional"
    else:
        res["group"] = "seguro" if all(k["passes"] for k in compat) else "puede_venir"
        res["sense"] = "geometria" if geo else "historial"
        if res["group"] == "puede_venir":
            res["depends_on"] = [k["shape_id"] for k in compat if k["passes"]]
    cands = p_cands if provisional else cands
    llegando = p_llegando if provisional else llegando
    out = []
    if cands:
        etas = PR.eta_on_shapes(
            bundle,
            line,
            cands,
            vehicle["ts"],
            vehicle.get("speed_mps", 0.0),
            min(feat_age, c["ts_age_cap_s"]),
        )
        out = [
            {
                "shape_id": k["shape"].id,
                "d_p": k["d0"],
                "rem_m": k["rem"],
                "eta_model_s": float(e),
                "eta_s": max(0.0, float(e) - age - ts_offset_s),
                "eta0_s": max(0.0, float(e) - age),
                "last_bus_found": k["lbf"],
            }
            for k, e in zip(cands, etas, strict=True)
        ]
    res["candidates"] = out
    if llegando:
        res["status"], res["eta_s"], res["eta0_s"] = (
            ("provisional" if provisional else "llegando"),
            0.0,
            0.0,
        )
        return res
    best = min(out, key=lambda r: r["eta_s"])
    res.update(
        status="provisional" if provisional else "ok",
        eta_s=best["eta_s"],
        eta0_s=best["eta0_s"],
        shape_id=best["shape_id"],
        en_cabecera=(vehicle.get("speed_mps", 0.0) or 0.0) < c["stopped_mps"]
        and best["d_p"] < c["terminal_zone_m"],
    )
    return res


# ── campo `recorrido` del lote (docs/contratos/recorrido.md) ─────────────────


def _orden_shape(sid: str):
    return (0, int(sid), "") if sid.isdigit() else (1, 0, sid)


def p_uniforme(rc: RecorridoCoche) -> dict[str, float]:
    """Regla v0 (regla 8 de `recorrido.md`): 1/n entre los candidatos."""
    cs = rc.candidatos
    return {e.shape_id: 1.0 / len(cs) for e in cs}


def contrato(
    rc: RecorridoCoche, p: Mapping[str, float] | None = None, diag: bool = False, servicio: str = ""
) -> dict:
    """Campo `recorrido` del coche. p: {shape_id: probabilidad} de sus candidatos (None = regla v0,
    1/n). Un candidato
    con p = 0 no se publica. `d_m` con 1 decimal y `p` con 3 (mínimo 0,001); orden por p descendente
    y shape_id."""
    pp = p_uniforme(rc) if p is None else p
    sentido = rc.sentido
    cands = []
    for e in rc.candidatos:
        pv = float(pp.get(e.shape_id, 0.0))
        if pv <= 0.0:
            continue
        cands.append(
            {
                "shape_id": e.shape_id,
                "p": max(0.001, round(pv, 3)),
                "sentido": sentido,
                "d_m": round(e.d_m, 1),
            }
        )
    cands.sort(key=lambda k: (-k["p"], _orden_shape(k["shape_id"])))
    out: dict = {"candidatos": cands, "version": VERSION_CONTRATO}
    if diag:
        out["diag"] = diagnostico(rc, servicio)
    return out


def diagnostico(rc: RecorridoCoche, servicio: str = "", motivo: str | None = None) -> dict:
    """`diag` de `recorrido.md` (solo laboratorio). motivo: el del lote (`sin_ts`, `ping_viejo`) si
    lo hay."""
    sentido = rc.sentido
    d: dict = {"servicio": servicio}
    m = motivo or rc.motivo_vacio
    if m:
        d["motivo"] = m
    if sentido == ADELANTE:
        d["fuente_sentido"] = "geometria" if rc.geo else "historial"
    cand = {e.shape_id for e in rc.candidatos}
    ev = []
    for e in rc.evaluados:
        x: dict = {
            "shape_id": e.shape_id,
            "perp_m": round(e.perp_m, 1) if math.isfinite(e.perp_m) else None,
        }
        if e.shape_id in cand:
            x["sentido"] = sentido
        if e.motivo is not None and e.shape_id not in cand:
            x["descartado"] = e.motivo
        ev.append(x)
    d["evaluados"] = ev
    d["historial"] = {"n_pings": rc.n_pings, "ventana_s": G.HISTORY_WINDOW_S}
    return d
