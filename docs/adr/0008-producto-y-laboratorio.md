# 0008. Producto y laboratorio

**Estado: aprobada (2026-11-27)**

## Contexto

`proyectoconsola` mezcla lo que ve el usuario con lo que usa el dueño para diagnosticar: modo consola (tabla de flota, filtros, descarga JSON), "Pasó" completo con exportar, panel de predicción, vuelta directa a la API CABA. Su `CLAUDE.md` llegó a 75 KB. El producto nuevo debe poder diagnosticar el modelo y la asignación sin que ese código ni esas pantallas lleguen a los usuarios. Además, el producto nunca llama a la API CABA; la vuelta directa existe solo en el laboratorio.

## Decisión

- Una app, dos builds del mismo commit: **producto** (sin `lab/`; el build falla si importa algo de `lab/`) y **laboratorio** (producto más `apps/web/lab/`). Dominios separados (`<dominio>` y `lab.<dominio>`), cada uno con su PWA instalable y su `localStorage`.
- **Puntos de extensión fijos**, los únicos donde `lab/` puede engancharse: acciones extra en cada fila de la lista de predicción; capas extra del mapa; panel de diagnóstico en la hoja de la línea; rutas propias (`/consola`, `/lab/...`); lectura de los resultados de predicción y del lote crudo. No puede cambiar la predicción ni lo que ve el usuario del producto. Si un experimento necesita cambiar el `core`, va detrás de un interruptor del `core`, apagado y fijo en el producto, con un test de que apagado el resultado es idéntico.
- **Qué va a cada lado:** consola, "Pasó" completo, panel de diagnóstico, interruptores de experimentos y vuelta directa a la API CABA (vía `services/lab-api`, con acceso restringido): laboratorio. Línea, mapa, lista de predicción, parada y "Pasó" / "No pasó" simple dentro de "Reportar": ambos.
- **Graduación al producto**, cuando se cumplen cuatro condiciones: (1) spec de producto aprobada por el usuario; (2) sistema de diseño, textos es-AR y axe; (3) dato medido de mejora, o decisión del usuario; (4) E2E del producto. Al graduarse se mueve de `lab/` a la app y se borra la versión de laboratorio. Paso intermedio opcional: apagada por defecto, con "Probar novedades" en ajustes.
- Tests: `core`, contratos, `red/` y producto en verde para publicar cualquier build o paquete; los de `lab/` bloquean solo el build del laboratorio.
- Cada función de `lab/` declara fecha de creación y estado (`en prueba` / `graduar` / `borrar`); un reporte de CI lista las de más de 6 semanas sin decisión (no bloquea).

## Alternativas descartadas

- **Dos bases de código:** nadie sigue la diferencia entre ambas y la deuda vieja queda.
- **Una sola app con "modo laboratorio" oculto:** el código de prueba llega a todos los usuarios.

## Consecuencias

- Gana: el producto no carga código ni superficie de ataque del laboratorio; los experimentos se prueban en producción real sin afectar a los usuarios; criterio explícito para pasar una función al producto.
- Cuesta: un sistema de build con dos salidas, dos dominios y dos PWA; disciplina en los puntos de extensión.
- Riesgo: que el laboratorio acumule funciones sin decisión. Mitigación: el reporte de CI de 6 semanas, que pone la decisión delante del usuario.
- Mantenimiento manual: el laboratorio expone una API con la cuota de CABA; el acceso restringido (Cloudflare Access o clave) no debe vencer a mano. Se define en F2.3.

## Tareas que dependen de ella

F3.1 (dos builds), F3.7, F3.8, F2.3, F5.4. Por cadena: F11.

## Nota al aprobar (2026-11-27)

Un solo dominio. El laboratorio es un subdominio del mismo (`lab.<dominio>` u otro nombre): no hay que comprar un segundo sitio. Se protege con acceso restringido (Cloudflare Access, login por email), no con un nombre difícil de adivinar: los nombres de subdominio con certificado TLS quedan publicados en los registros públicos de transparencia de certificados, así que esconder el nombre no protege nada.
