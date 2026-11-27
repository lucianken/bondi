# Spec: inicio (home)

Parte: **producto** y **laboratorio** (el enlace "Modo consola" y "Exportar pasos" son solo del laboratorio). Ruta `#/` (hash router; la ruta de una línea es `#/linea/:n`).

## Contenido

- **Buscador** numérico por prefijo de línea. Enter abre la primera coincidencia. El filtro del buscador muestra chips de las líneas que coinciden.
- **Chips con color**: una chip por línea del catálogo, con el color de la línea (`#rrggbb`). El catálogo sale del paquete (catálogo de líneas: número, color, agencias, si tiene recorridos), **solo líneas 1–199**, en orden numérico, sin duplicados (ver `identificacion.md`).
- **Recientes**: las últimas 8 líneas abiertas, en `localStorage` clave `dondeestaelbondi.recent` (lectura y escritura en `try/catch`).
- **Favoritas**: hasta 12 líneas, en `localStorage` clave `dondeestaelbondi.favs`. En la pantalla de línea, junto al título, una estrella `☆`/`★` (`data-testid="fav-toggle"`, `aria-pressed`) la agrega o quita. La sección "Favoritas" del home aparece cuando hay favoritas.
- Orden de secciones del home: Recientes, Favoritas, Líneas. (En el laboratorio, "Exportar pasos (N)" va debajo de "Recientes" y arriba de "Líneas": ver `pasos.md`.)
- Pie del home (laboratorio): enlace discreto "Modo consola" a `#/consola` (ver `consola.md`). El producto no lo tiene.
- En el pie del home queda reservado el lugar de un aviso publicitario (F3.3); nunca en otro lado.

## Reglas de comportamiento

- Sin parpadeo: recientes, favoritas y el filtro del buscador se concilian por clave (`data-line`): una chip que sigue no se recrea (ver `mapa.md`, "Sin parpadeo").
- El home y las líneas no habilitadas no descargan nada del modelo (ver `prediccion.md`, "Carga diferida").
- Al abrir la app se dispara el arranque en caliente de favoritas y recientes (ver `servicio-historial.md`).
- Sin servidor (caché caído y sin red) el home, las favoritas y los recorridos del último paquete siguen disponibles desde el teléfono.
- Entrar a una línea desde el home deja el mapa oculto hasta su primer encuadre (ver `linea.md`).

## Estrella de favorita

La estrella alterna entre `☆` (no favorita) y `★` (favorita).
