/**
 * Recorrido del coche (contrato `docs/contratos/recorrido.md`, versión 1).
 * Tipos y validador. Sin red ni interfaz.
 */

/** Versión de este contrato que produce el servicio. */
export const VERSION_RECORRIDO = 1;

/** Versiones que la app acepta: la actual y N−1 cuando exista (todavía no existe). */
const VERSIONES_ACEPTADAS: readonly number[] = [VERSION_RECORRIDO];

/** Un `recorrido` con otra versión se ignora: el coche no se predice. */
export function versionAceptada(version: unknown): boolean {
  return typeof version === "number" && VERSIONES_ACEPTADAS.includes(version);
}

export type Sentido = "adelante" | "sin_confirmar";

export interface Candidato {
  shape_id: string;
  p: number;
  sentido: Sentido;
  d_m: number;
}

export interface Evaluado {
  shape_id: string;
  perp_m: number;
  sentido?: Sentido;
  descartado?: "sin_sentido" | "sentido_incoherente" | "coche_fuera_del_recorrido";
}

/** Solo en la respuesta del laboratorio. */
export interface Diag {
  servicio: string;
  motivo?: "sin_ts" | "ping_viejo" | "coche_fuera_del_recorrido" | "sin_sentido";
  fuente_sentido?: "geometria" | "historial";
  evaluados: Evaluado[];
  historial: {
    n_pings: number;
    ventana_s: number;
    racha: number;
    forward_fraction?: number;
    avance_neto_m?: number;
  };
}

export interface Recorrido {
  candidatos: Candidato[];
  version: number;
  diag?: Diag;
}

/** Cada p se redondea a 3 decimales: la suma puede pasarse de 1 hasta medio milésimo por candidato. */
const TOLERANCIA_P_POR_CANDIDATO = 0.0005;

type Registro = Record<string, unknown>;

function esRegistro(valor: unknown): valor is Registro {
  return typeof valor === "object" && valor !== null && !Array.isArray(valor);
}

function esNumeroFinito(valor: unknown): valor is number {
  return typeof valor === "number" && Number.isFinite(valor);
}

/** Verdadero si `n` tiene como mucho `decimales` decimales (con tolerancia de punto flotante). */
function tieneDecimales(n: number, decimales: number): boolean {
  const escala = 10 ** decimales;
  return Math.abs(n * escala - Math.round(n * escala)) < 1e-6;
}

function problemasCandidato(candidato: unknown, indice: number): string[] {
  const prefijo = `recorrido.candidatos[${indice}]`;
  if (!esRegistro(candidato)) return [`${prefijo}: debe ser un objeto`];

  const problemas: string[] = [];
  if (typeof candidato.shape_id !== "string" || candidato.shape_id === "") {
    problemas.push(`${prefijo}.shape_id: debe ser un texto no vacío`);
  }
  const p = candidato.p;
  if (!esNumeroFinito(p) || p <= 0 || p > 1 || !tieneDecimales(p, 3)) {
    problemas.push(`${prefijo}.p: debe estar en (0, 1] con 3 decimales`);
  }
  if (candidato.sentido !== "adelante" && candidato.sentido !== "sin_confirmar") {
    problemas.push(`${prefijo}.sentido: debe ser "adelante" o "sin_confirmar"`);
  }
  const dM = candidato.d_m;
  if (!esNumeroFinito(dM) || dM < 0 || !tieneDecimales(dM, 1)) {
    problemas.push(`${prefijo}.d_m: debe ser un número >= 0 con 1 decimal`);
  }
  return problemas;
}

/** Orden de la lista: `p` descendente y, a igual `p`, `shape_id` ascendente (numérico). */
function problemaDeOrden(anterior: Registro, siguiente: Registro): boolean {
  const pa = anterior.p;
  const pb = siguiente.p;
  if (!esNumeroFinito(pa) || !esNumeroFinito(pb)) return false;
  if (pa < pb) return true;
  if (pa > pb) return false;
  const ia = Number(anterior.shape_id);
  const ib = Number(siguiente.shape_id);
  if (typeof anterior.shape_id !== "string" || typeof siguiente.shape_id !== "string") return false;
  if (!Number.isFinite(ia) || !Number.isFinite(ib)) return false;
  return ia > ib;
}

function problemasDiag(diag: unknown): string[] {
  if (!esRegistro(diag)) return ["recorrido.diag: debe ser un objeto"];
  const problemas: string[] = [];
  if (typeof diag.servicio !== "string") problemas.push("recorrido.diag.servicio: debe ser un texto");
  if (!Array.isArray(diag.evaluados)) problemas.push("recorrido.diag.evaluados: debe ser una lista");
  if (!esRegistro(diag.historial)) problemas.push("recorrido.diag.historial: debe ser un objeto");
  return problemas;
}

/**
 * Valida el `recorrido` de un coche según el contrato v1.
 * Un `candidatos` vacío es válido (el servicio evaluó al coche y no tiene ninguno).
 */
export function validarRecorrido(
  valor: unknown,
): { ok: true; recorrido: Recorrido } | { ok: false; problemas: string[] } {
  if (!esRegistro(valor)) {
    return { ok: false, problemas: ["recorrido: debe ser un objeto"] };
  }

  const problemas: string[] = [];

  if (!Number.isInteger(valor.version)) {
    problemas.push("recorrido.version: falta o no es un entero");
  } else if (!versionAceptada(valor.version)) {
    problemas.push(
      `recorrido.version: ${String(valor.version)} no es una versión aceptada (${VERSIONES_ACEPTADAS.join(", ")})`,
    );
  }

  if (!Array.isArray(valor.candidatos)) {
    problemas.push("recorrido.candidatos: debe ser una lista");
  } else {
    const candidatos: unknown[] = valor.candidatos;
    candidatos.forEach((candidato, indice) => {
      problemas.push(...problemasCandidato(candidato, indice));
    });

    const registros = candidatos.filter(esRegistro);
    const ps = registros.map((c) => c.p).filter(esNumeroFinito);
    const suma = ps.reduce((acumulado, p) => acumulado + p, 0);
    if (suma > 1 + candidatos.length * TOLERANCIA_P_POR_CANDIDATO + 1e-9) {
      problemas.push(`recorrido.candidatos: la suma de p es ${suma.toFixed(3)} y debe ser <= 1`);
    }

    const sentidos = new Set(registros.map((c) => c.sentido));
    if (sentidos.has("adelante") && sentidos.has("sin_confirmar")) {
      problemas.push(
        "recorrido.candidatos: mezcla sentido \"adelante\" y \"sin_confirmar\"; un coche tiene todos de un solo tipo",
      );
    }

    for (let i = 1; i < registros.length; i++) {
      const anterior = registros[i - 1];
      const siguiente = registros[i];
      if (anterior && siguiente && problemaDeOrden(anterior, siguiente)) {
        problemas.push(
          `recorrido.candidatos[${i}]: orden incorrecto (p descendente y, a igual p, shape_id ascendente)`,
        );
      }
    }
  }

  if (valor.diag !== undefined) {
    problemas.push(...problemasDiag(valor.diag));
  }

  if (problemas.length > 0) return { ok: false, problemas };
  return { ok: true, recorrido: valor as unknown as Recorrido };
}
