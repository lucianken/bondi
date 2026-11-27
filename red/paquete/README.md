# red/paquete

Del checkpoint al paquete publicado: export ONNX con verificación contra el modelo entrenado, fixture de paridad para `packages/core`, armado, validación (hashes, versiones de contrato, recorridos de dibujo idénticos a los del modelo) y publicación en el almacenamiento de objetos.

- **Tareas que lo llenan:** F1.1 (paquete v0), F1.6 (armado), F1.8 (paquete sin reentrenar).
- **Límites:** `apps/` y `packages/` no importan de acá. La app solo lee el paquete ya publicado.
