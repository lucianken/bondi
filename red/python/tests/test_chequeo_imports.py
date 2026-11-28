from pathlib import Path

import chequeo_imports


def _proyecto(
    tmp_path: Path, codigo: str, dependencias: str = "[]", alias: str = "", extras: str = ""
) -> tuple:
    paquete = tmp_path / "red"
    paquete.mkdir()
    (paquete / "modulo.py").write_text(codigo, encoding="utf-8")
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        f"[project]\nname = 'red'\nversion = '0'\ndependencies = {dependencias}\n"
        f"[project.optional-dependencies]\n{extras}\n"
        f"[tool.chequeo-imports.alias]\n{alias}\n",
        encoding="utf-8",
    )
    return paquete, pyproject


def test_acepta_libreria_estandar_red_mismo_e_imports_relativos(tmp_path):
    paquete, pyproject = _proyecto(
        tmp_path, "import json\nfrom pathlib import Path\nfrom red import x\nfrom . import y\n"
    )
    assert chequeo_imports.imports_externos(paquete, pyproject) == []


def test_rechaza_un_import_no_declarado(tmp_path):
    paquete, pyproject = _proyecto(tmp_path, "import numpy\n")
    infracciones = chequeo_imports.imports_externos(paquete, pyproject)
    assert len(infracciones) == 1
    assert "numpy" in infracciones[0]


def test_rechaza_importar_la_investigacion_aunque_sea_dentro_de_una_funcion(tmp_path):
    paquete, pyproject = _proyecto(tmp_path, "def f():\n    from prediccion.v2 import geo\n")
    assert len(chequeo_imports.imports_externos(paquete, pyproject)) == 1


def test_acepta_una_dependencia_declarada_con_version_y_extras(tmp_path):
    paquete, pyproject = _proyecto(
        tmp_path, "import numpy\nimport onnxruntime\n", "['numpy>=2', 'onnxruntime[extra]==1.2']"
    )
    assert chequeo_imports.imports_externos(paquete, pyproject) == []


def test_usa_el_alias_cuando_el_nombre_de_import_difiere(tmp_path):
    paquete, pyproject = _proyecto(
        tmp_path, "import yaml\n", "['PyYAML>=6']", alias='pyyaml = "yaml"'
    )
    assert chequeo_imports.imports_externos(paquete, pyproject) == []


EXTRAS = "referencia = ['onnxruntime>=1']\ndev = ['pytest>=8']"


def test_acepta_un_extra_importado_dentro_de_una_funcion(tmp_path):
    codigo = (
        "class B:\n    def sesion(self):\n        import onnxruntime as ort\n        return ort\n"
    )
    paquete, pyproject = _proyecto(tmp_path, codigo, extras=EXTRAS)
    assert chequeo_imports.imports_externos(paquete, pyproject) == []


def test_rechaza_un_extra_importado_a_nivel_de_modulo(tmp_path):
    paquete, pyproject = _proyecto(tmp_path, "import onnxruntime\n", extras=EXTRAS)
    infracciones = chequeo_imports.imports_externos(paquete, pyproject)
    assert len(infracciones) == 1
    assert "onnxruntime" in infracciones[0] and "extra" in infracciones[0]


def test_las_dependencias_de_dev_no_cuentan_como_extras(tmp_path):
    paquete, pyproject = _proyecto(tmp_path, "def f():\n    import pytest\n", extras=EXTRAS)
    infracciones = chequeo_imports.imports_externos(paquete, pyproject)
    assert len(infracciones) == 1
    assert "no declarado" in infracciones[0]
