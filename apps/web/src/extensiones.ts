import type { ComponentType } from "react";

/**
 * Lo que el laboratorio puede enganchar en la app (ADR 0008). Solo estos puntos.
 * F3.8 agrega los demás (acciones de fila, capas del mapa, panel de diagnóstico, rutas).
 */
export interface Extensiones {
  /** Distintivo que marca que se está viendo el build del laboratorio. */
  insignia?: ComponentType;
}
