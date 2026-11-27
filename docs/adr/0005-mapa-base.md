# 0005. Mapa base

**Estado: propuesta (2026-11-27), pendiente de aprobación del usuario**

## Contexto

El mapa de la app usa hoy un gris claro de ArcGIS sin key, con Leaflet. El roadmap prevé publicidad a partir de 3.000 usuarios activos por mes y publicación en Play Store, es decir uso comercial. No se verificaron los términos de uso de ese servicio para ese caso: ni si exigen key o cuenta, ni si permiten uso comercial, ni sus límites de teselas por día.

El mapa base es una dependencia externa que se cae o cambia de condiciones sin aviso, y una dependencia no verificada es un riesgo de lanzamiento.

## Decisión

- Revisar los términos del servicio de ArcGIS que se usa hoy (tarea F2.7).
- Si no sirven para uso comercial, pasar a teselas vectoriales propias del AMBA en un archivo PMTiles, servido desde nuestra infraestructura (sin dependencia de terceros).
- Si se pasa a teselas vectoriales y Leaflet no las maneja bien, se reabre el cambio a MapLibre (hoy fuera de alcance, ADR 0001).

## Alternativas descartadas

- **Teselas de OpenStreetMap (`tile.openstreetmap.org`):** su política de uso las prohíbe para aplicaciones.

## A verificar en F2.7

- ¿El servicio de ArcGIS que se usa hoy permite uso comercial (con publicidad) y publicación en Play Store sin key ni cuenta? ¿Qué atribución exige?
- ¿Tiene límite de teselas por día o por usuario que alcance con miles de usuarios activos por mes?
- Si se hacen teselas propias: ¿qué licencia aplica a los datos de OSM usados (atribución) y cuál es el costo de almacenamiento y servicio del archivo PMTiles?

Resultado de la verificación: se anota acá (o en una ADR nueva que reemplace esta) antes de monetizar.

## Consecuencias

- Gana: el mapa no depende de un tercero cuyas condiciones no controlamos (si se va a PMTiles).
- Cuesta: generar y mantener las teselas propias del AMBA; posible cambio a MapLibre.
- Riesgo: la ADR queda abierta hasta F2.7. El producto puede lanzar con el mapa actual solo si F2.7 concluye que es válido.
- Mantenimiento manual: las teselas propias envejecen frente a OSM. Hay que automatizar su regeneración (CI programada); si no se logra, es una contra explícita.

## Tareas que dependen de ella

F2.7, F3.1 (mapa), F9 (avisos requieren F2.7).
