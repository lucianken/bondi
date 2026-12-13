import sys
sys.path.insert(0, 'red/python')
sys.path.insert(0, 'red/python/tests')
import json
from pathlib import Path
from paquete_sintetico import crear_paquete_valido, reescribir_archivos
import tempfile
import hashlib

tmp = Path(tempfile.mkdtemp())
p = crear_paquete_valido(tmp)

print("=== Contenido original de parametros.json ===")
contenido = (p / 'parametros.json').read_bytes()
sha_original = hashlib.sha256(contenido).hexdigest()
print(f"SHA256 original: {sha_original}")
print(f"Primeros 20 bytes: {contenido[:20]}")

print("\n=== Cambiando byte 10 ===")
nuevo = contenido[:10] + b'X' + contenido[11:]
sha_nuevo = hashlib.sha256(nuevo).hexdigest()
print(f"SHA256 modificado: {sha_nuevo}")
print(f"Primeros 20 bytes: {nuevo[:20]}")

(p / 'parametros.json').write_bytes(nuevo)

print("\n=== ANTES de reescribir_archivos ===")
manifest = json.loads((p / 'manifest.json').read_text(encoding='utf-8'))
info_parametros = manifest['archivos'].get('parametros.json')
print(f"parametros.json en manifest: {info_parametros}")
print(f"SHA esperado: {info_parametros['sha256']}")
print(f"SHA real: {sha_original}")
print(f"Coincide: {info_parametros['sha256'] == sha_original}")

reescribir_archivos(p)

print("\n=== DESPUÉS de reescribir_archivos ===")
manifest = json.loads((p / 'manifest.json').read_text(encoding='utf-8'))
info_parametros = manifest['archivos'].get('parametros.json')
print(f"parametros.json en manifest: {info_parametros}")
print(f"SHA esperado: {info_parametros['sha256']}")
print(f"SHA real del archivo: {hashlib.sha256((p / 'parametros.json').read_bytes()).hexdigest()}")
print(f"Coincide: {info_parametros['sha256'] == hashlib.sha256((p / 'parametros.json').read_bytes()).hexdigest()}")

print("\n=== Validando el paquete ===")
from red.paquete import validar
problemas = validar(p)
print(f"Número de problemas: {len(problemas)}")
for prob in problemas:
    print(f"  - {prob}")

print("\n=== Verificación manual ===")
# Verificar manualmente lo que hace R3
contenido_real = (p / 'parametros.json').read_bytes()
sha_real = hashlib.sha256(contenido_real).hexdigest()
tamano_real = len(contenido_real)

print(f"SHA256 esperado: {info_parametros['sha256']}")
print(f"SHA256 real: {sha_real}")
print(f"Coincide: {info_parametros['sha256'] == sha_real}")
print(f"Bytes esperados: {info_parametros['bytes']}")
print(f"Bytes real: {tamano_real}")
print(f"Coincide: {info_parametros['bytes'] == tamano_real}")

print("\n=== Verificar que el JSON de parametros.json es válido ===")
try:
    data = json.loads(contenido_real)
    print(f"JSON válido: {data}")
except Exception as e:
    print(f"JSON inválido: {e}")

print("\n=== Verificar que todos los archivos están en archivos ===")
todos_los_archivos = set()
for archivo in p.rglob("*"):
    if archivo.is_file():
        ruta = archivo.relative_to(p).as_posix()
        if ruta != "manifest.json":
            todos_los_archivos.add(ruta)

archivos_declarados = set(manifest['archivos'].keys())

print(f"Archivos en la carpeta (salvo manifest): {len(todos_los_archivos)}")
print(f"Archivos declarados: {len(archivos_declarados)}")

faltantes = todos_los_archivos - archivos_declarados
sobrantes = archivos_declarados - todos_los_archivos

if faltantes:
    print(f"Archivos no declarados: {faltantes}")
if sobrantes:
    print(f"Archivos declarados que no existen: {sobrantes}")
if not faltantes and not sobrantes:
    print("Todos los archivos están declarados correctamente")

print("\n=== Verificar todas las entradas de archivos ===")
for ruta, info in manifest['archivos'].items():
    ruta_completa = p / ruta
    if ruta_completa.exists():
        contenido = ruta_completa.read_bytes()
        sha = hashlib.sha256(contenido).hexdigest()
        tamano = len(contenido)
        coincide_sha = sha == info['sha256']
        coincide_bytes = tamano == info['bytes']
        if not coincide_sha or not coincide_bytes:
            print(f"  {ruta}: NO COINCIDE")
            print(f"    SHA esperado: {info['sha256']}, real: {sha}")
            print(f"    Bytes esperados: {info['bytes']}, real: {tamano}")
        else:
            print(f"  {ruta}: OK")
    else:
        print(f"  {ruta}: NO EXISTE")
