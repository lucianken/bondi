"""Servicio HTTP de identificación de recorrido (red.servicio): pedidos, carga de paquetes y
errores."""

import gzip
import hashlib
import json
import threading
import urllib.error
import urllib.request

import pytest

from red.servicio import Estado, crear_servidor

from sintetico import T, escribir_export, lineas_basicas, pt


def _paquete(carpeta, pid, lineas=None, manifest_extra=None):
    root = carpeta / pid
    escribir_export(root, lineas or lineas_basicas())
    if manifest_extra:
        m = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        m.update(manifest_extra(root))
        (root / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    return root


@pytest.fixture
def servicio(tmp_path):
    estado = Estado(tmp_path)
    srv = crear_servidor(estado, 0, "127.0.0.1")
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base, tmp_path
    srv.shutdown()
    srv.server_close()


def _pedir(url, cuerpo=None, comprimir=False):
    data = None if cuerpo is None else json.dumps(cuerpo).encode()
    headers = {"Content-Type": "application/json"}
    if comprimir and data is not None:
        data, headers["Content-Encoding"] = gzip.compress(data), "gzip"
    req = urllib.request.Request(
        url, data=data, headers=headers, method="GET" if data is None else "POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _pedido(pid, diag=False):
    h = [[T - 60 * (3 - i), *pt(600 + 150 * i, 2), 30] for i in range(4)]
    return {
        "v": 1,
        "paquete": pid,
        "lote": 1,
        "snapshotTs": T,
        "serverTime": T + 30,
        "diag": diag,
        "coches": [
            {"id": "1", "line": "39", "lat": h[-1][1], "lon": h[-1][2], "ts": T, "speedKmh": 30}
        ],
        "historial": {"1": h},
    }


def test_lote_sin_paquete_cargado_da_409_y_cargado_da_el_recorrido(servicio):
    base, carpeta = servicio
    _paquete(carpeta, "A")
    code, salud = _pedir(f"{base}/v1/salud")
    assert code == 200 and salud["ok"] is True and salud["paquetes"] == []
    assert salud["servicio"].startswith("v0 · red-")
    assert _pedir(f"{base}/v1/recorrido", _pedido("A"))[0] == 409
    assert _pedir(f"{base}/v1/paquetes/A/cargar", {})[0] == 200
    code, r = _pedir(f"{base}/v1/recorrido", _pedido("A"), comprimir=True)
    assert code == 200 and r["paquete"] == "A"
    assert [(c["shape_id"], c["p"], c["sentido"]) for c in r["recorridos"]["1"]["candidatos"]] == [
        ("ida", 1.0, "adelante")
    ]
    assert r["derivados"]["1"]["rumbo"] == 90 and "diag" not in r["recorridos"]["1"]
    assert "diag" in _pedir(f"{base}/v1/recorrido", _pedido("A", diag=True))[1]["recorridos"]["1"]
    assert _pedir(f"{base}/v1/salud")[1]["paquetes"] == ["A"]


def test_el_mismo_lote_da_lo_mismo_tras_reiniciar(tmp_path):
    _paquete(tmp_path, "A")
    salidas = []
    for _ in range(2):
        e = Estado(tmp_path)
        e.cargar("A")
        r = e.calcular(_pedido("A"))
        r.pop("ms")
        salidas.append(r)
        e.cerrar()
    assert salidas[0] == salidas[1]


def test_el_lote_usa_el_paquete_que_nombra(servicio):
    base, carpeta = servicio
    _paquete(carpeta, "A")
    sin_ida = {**lineas_basicas()}
    sin_ida["39"] = [s for s in sin_ida["39"] if s["id"] != "ida"]
    _paquete(carpeta, "B", sin_ida)
    for pid in ("A", "B"):
        assert _pedir(f"{base}/v1/paquetes/{pid}/cargar", {})[0] == 200
    a = _pedir(f"{base}/v1/recorrido", _pedido("A"))[1]["recorridos"]["1"]["candidatos"]
    b = _pedir(f"{base}/v1/recorrido", _pedido("B"))[1]["recorridos"]["1"]["candidatos"]
    assert [c["shape_id"] for c in a] == ["ida"]
    assert "ida" not in [c["shape_id"] for c in b]


def test_paquete_con_asignacion_distinta_o_hash_roto_se_rechaza_sin_tocar_el_cargado(servicio):
    base, carpeta = servicio
    _paquete(carpeta, "A")
    assert _pedir(f"{base}/v1/paquetes/A/cargar", {})[0] == 200
    _paquete(carpeta, "otra_regla", manifest_extra=lambda root: {"assignment": {"tol_m": 99}})

    def roto(root):
        b = (root / "lines" / "39.json").read_bytes()
        return {
            "files": {
                "lines/39.json": {"bytes": len(b), "sha256": hashlib.sha256(b + b"x").hexdigest()}
            }
        }

    _paquete(carpeta, "roto", manifest_extra=roto)
    for pid in ("otra_regla", "roto", "no_existe", "..%2Fetc"):
        assert _pedir(f"{base}/v1/paquetes/{pid}/cargar", {})[0] == 422
    assert _pedir(f"{base}/v1/salud")[1]["paquetes"] == ["A"]
    assert _pedir(f"{base}/v1/recorrido", _pedido("A"))[0] == 200


def test_pedido_mal_formado_da_400(servicio):
    base, _ = servicio
    assert _pedir(f"{base}/v1/recorrido", {"paquete": "A"})[0] == 400
