# apps/web/lab

Laboratorio: funciones de diagnóstico y a prueba (consola, "Pasó" completo, panel de diagnóstico, experimentos). Solo entra en el build `laboratorio`.

- **Tarea que lo llena:** F3.8.
- **Límites:** el producto (`apps/web` fuera de `lab/`) nunca importa nada de acá. Una función solo se engancha en los puntos de extensión del ROADMAP (acciones de fila, capas del mapa, panel de diagnóstico, rutas `/consola` y `/lab/...`, lectura de resultados y lote crudo); no cambia la predicción ni lo que ve el usuario del producto. Los tests de `lab/` bloquean solo el build del laboratorio.

## Una carpeta por función, con `lab.json`

```
apps/web/lab/<funcion>/lab.json
```

```json
{
  "creada": "2026-12-01",
  "estado": "en prueba",
  "descripcion": "Qué hace, en una línea (opcional)"
}
```

- `creada`: fecha ISO `AAAA-MM-DD` en que la función entró a `lab/`.
- `estado`: `en prueba` (sin decisión), `graduar` (pasa al producto) o `borrar`. Cambiar de estado es decisión del usuario.
- `descripcion`: opcional.

## Reporte

`npm run reporte-lab` lista las funciones con su fecha y estado y avisa las que llevan más de 6 semanas (42 días) en `en prueba`. También avisa las `graduar` y `borrar` que siguen en `lab/` pasadas las 6 semanas desde `creada`: la decisión está tomada y falta ejecutarla. Un `lab.json` inválido se informa como problema. El reporte nunca bloquea la CI: pone la decisión delante del usuario.

Para graduar: spec de producto aprobada, sistema de diseño y es-AR con axe, dato medido o decisión del usuario, E2E del producto. Al graduarse se borra la versión de `lab/`.
