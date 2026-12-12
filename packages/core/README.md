# packages/core

Lógica que corre en el teléfono: ETA con ONNX, ubicar el punto del usuario sobre los recorridos, agrupado ("Viene", "Puede venir", "Sentido sin confirmar"), motor de destino, pasos, rumbo y avance. TypeScript puro.

- **Tarea que lo llena:** F3.2 (y F7.3 para el motor de destino).
- **Límites:** no importa interfaz (React, DOM, Leaflet), no hace red (`fetch`, `http`, `XMLHttpRequest`, `WebSocket`), no importa nada de `red/` ni de `apps/`. Sin reglas propias: candidatos y sentido salen del `recorrido` del coche. Lo verifican `dependency-cruiser` y `npm run limites`.
- **Tests:** paridad contra la referencia Python de `red/` con el fixture que genera F1.6.
