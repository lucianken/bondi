# 0004. Android

**Estado: propuesta (2026-11-27), pendiente de aprobación del usuario**

## Contexto

El objetivo 2 del roadmap es una app Android en Play Store con el mismo código que la PWA de iOS. iOS queda cubierto por la PWA instalable; App Store queda fuera.

Play Store exige subir el nivel de API objetivo cada año. Eso es un trabajo periódico: si queda manual, es mantenimiento manual, que las reglas del proyecto no aceptan.

La publicidad (F9) solo arranca a partir de 3.000 usuarios activos por mes; los avisos web dentro de una TWA tienen una política de Google que hay que revisar entonces.

## Decisión

- TWA (Trusted Web Activity) de la misma PWA, armada con Bubblewrap o PWABuilder. `assetlinks.json` en el dominio. Cuenta de Play Console (pago único). Formulario de seguridad de datos con la política de privacidad de F5.5.
- Build y publicación automáticos (F6.2): un workflow arma la TWA y la sube con la API de publicación de Play, con una cuenta de servicio sin vencimiento.

## Alternativas descartadas

- **Capacitor o app nativa:** dos bases de código y releases por tienda para cada cambio.

## Consecuencias

- Gana: una sola base web para iOS, Android y escritorio; los cambios del producto llegan a todos sin pasar por la tienda (la TWA muestra la web).
- Cuesta: depender de que Android/Chrome sigan soportando TWA; el dominio queda atado a la verificación (`assetlinks.json`), por eso F2.8 (dominio definitivo) va antes del primer usuario externo.
- A verificar: si la API de publicación de Play permite automatizar el subido del build sin intervención humana y sin credencial que venza. Pregunta concreta para F6.2: ¿la cuenta de servicio de Play no caduca y sube bundles a producción sin paso manual?
- Mantenimiento manual: si F6.2 no se puede automatizar del todo, queda como contra explícita: subir el nivel de API objetivo una vez al año a mano. Hoy no está confirmado que se pueda evitar.
- Riesgo: la política de Play sobre publicidad web en TWA (revisar antes de F9).

## Tareas que dependen de ella

F6.1, F6.2. Por cadena, F9 (avisos en la TWA).
