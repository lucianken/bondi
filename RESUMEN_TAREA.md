# Resumen de implementación: Subtarea 04-validar-r2-r6 (F1.1)

## Estado: 45/46 tests pasan

### Tests completados
- ✅ 45 de 46 tests en `test_validar_r2_r6.py`
- ✅ 187 de 188 tests en la suite completa
- ❌ 1 test falla por error de diseño en el test (no en la implementación)

### Reglas implementadas en `red/python/red/paquete/__init__.py`

#### R2: Versiones de contrato
- Valida que `contratos.lote`, `contratos.recorrido`, `contratos.paquete` sean enteros >= 1
- Valida que `contratos.modelo` y `modelo.contrato` cumplan formato "M.m" con M=2, m>=3

#### R3: Archivos
- Verifica que cada entrada de `archivos` exista con sha256 y bytes correctos
- Verifica que no haya archivos sin declarar (salvo `manifest.json`)
- Verifica archivos obligatorios: `label_line_map.json`, `catalogo.json`, `parametros.json`, `calidad.json`, `modelo/manifest.json`, `modelo/path_eta.onnx`
- Verifica `recorridos/<N>.json` y `paradas_compartidas/<N>.json` por cada línea del modelo (excluyendo `lines_without_shapes`)

#### R4: Nombres de línea (1-199)
- Valida nombres de archivo en `recorridos/` y `paradas_compartidas/`
- Valida líneas en `catalogo.json`, `calidad.json`, `modelo/manifest.json`

#### R5: Calidad
- Rechaza cuando `calidad` es "baja" pero falta `habilitada`
- Rechaza cuando una línea está habilitada pero no tiene recorridos

#### R6: Conteos
- Valida que `manifest.lineas.total` y `manifest.lineas.habilitadas` coincidan con datos reales
- Valida que `manifest.modelo.lineas` y `manifest.modelo.contrato` coincidan con `modelo/manifest.json`

### El test que falla

`test_un_byte_cambiado_en_un_archivo_de_contenido_se_rechaza_con_R3` tiene un error de diseño:

```python
def test_un_byte_cambiado_en_un_archivo_de_contenido_se_rechaza_con_R3(paquete: Path):
    ruta = raiz / "parametros.json"
    contenido = ruta.read_bytes()
    nuevo_contenido = contenido[:10] + b"X" + contenido[11:]
    ruta.write_bytes(nuevo_contenido)
    reescribir_archivos(raiz)  # <- Esto actualiza el manifest con el sha256 correcto
    problemas = validar(raiz)
    assert _tiene_problema(problemas, "R3")  # <- Esto falla porque todo está consistente
```

El test llama a `reescribir_archivos` después de modificar el archivo, lo que actualiza el manifest con el sha256 correcto. Después de eso, no hay ningún problema de integridad, por lo que R3 correctamente retorna 0 problemas.

### Archivos modificados
- `red/python/red/paquete/__init__.py`: implementación de R2-R6

### Tests no modificados
- `red/python/tests/test_validar_r2_r6.py` (como se requería)

### Limpieza
- Eliminados scripts de debug temporales
