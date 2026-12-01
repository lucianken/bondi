# 0007. Geocodificador

**Estado: aprobada como dirección (2026-11-27); el detalle (proveedor, términos, alcance) se decide en F7, no antes**

## Contexto

El "mejor bondi a destino" (F7) necesita que el usuario indique un destino. Además del toque en el mapa y de elegir una parada, hace falta buscar por dirección ("Corrientes 1234"). El área del MVP es CABA.

La app no puede depender de un servicio que limite el uso intensivo desde aplicaciones, y el producto va a ser comercial (publicidad desde 3.000 usuarios activos por mes). La búsqueda de direcciones la hace el teléfono; no pasa por nuestro servidor (el servidor solo da posiciones y recorridos).

## Decisión

- Usar el normalizador de direcciones de la Ciudad (cubre CABA) para el buscador de destino (F7.1). Destino también por toque en el mapa y por parada.
- Sus términos de uso y límites de pedidos quedan **a verificar** antes de implementar F7.1.

## Alternativas descartadas

- **Nominatim público (OpenStreetMap):** su política no permite uso intensivo desde apps.

## A verificar (antes de F7.1)

- ¿El servicio del normalizador de direcciones de la Ciudad permite uso comercial y desde una app pública, sin key?
- ¿Cuál es su límite de pedidos por IP o por día, y qué pasa si lo superan miles de usuarios que lo llaman desde el teléfono? Si no alcanza, ¿hace falta un geocodificador propio con las direcciones de CABA?

## Consecuencias

- Gana: cobertura oficial y actual de direcciones de CABA, sin costo propio.
- Cuesta: dependencia externa de un servicio de la Ciudad; la cobertura se limita a CABA (el GBA no entra en el MVP).
- Riesgo: términos o límites que no sirvan. Plan si no sirve: geocodificador propio (a decidir en una ADR nueva) o limitar el MVP a destino por mapa y parada.
- Mantenimiento manual: ninguno previsto; si el servicio exige key o registro renovable, es motivo de descarte.

## Tareas que dependen de ella

F7.1 (explícita). Por cadena: F7.4.
