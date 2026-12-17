import { describe, expect, it } from "vitest";
import {
  VERSION_RECORRIDO,
  validarRecorrido,
  versionAceptada,
  type Candidato,
  type Diag,
  type Recorrido,
  type Sentido,
} from "./recorrido";

const adelante: Candidato = { shape_id: "10", p: 1, sentido: "adelante", d_m: 1523.4 };

function conCandidatos(candidatos: unknown[], extra: Record<string, unknown> = {}): unknown {
  return { candidatos, version: 1, ...extra };
}

/** Devuelve los problemas de un valor inválido; falla si el valor pasa. */
function problemasDe(valor: unknown): string[] {
  const resultado = validarRecorrido(valor);
  if (resultado.ok) throw new Error("se esperaba un recorrido inválido");
  return resultado.problemas;
}

describe("validarRecorrido: casos válidos", () => {
  it("acepta un coche con un único candidato adelante", () => {
    const resultado = validarRecorrido(conCandidatos([adelante]));
    expect(resultado.ok).toBe(true);
  });

  it("devuelve el recorrido tal como llegó", () => {
    const entrada: Recorrido = { candidatos: [adelante], version: 1 };
    const resultado = validarRecorrido(entrada);
    expect(resultado).toEqual({ ok: true, recorrido: entrada });
  });

  it("acepta candidatos vacíos (el servicio evaluó al coche y no tiene ninguno)", () => {
    expect(validarRecorrido(conCandidatos([])).ok).toBe(true);
  });

  it("acepta el provisional: ida y vuelta, ambos sin_confirmar con p 1/n", () => {
    const sentido: Sentido = "sin_confirmar";
    const provisional: Candidato[] = [
      { shape_id: "20", p: 0.5, sentido, d_m: 0 },
      { shape_id: "21", p: 0.5, sentido, d_m: 0 },
    ];
    expect(validarRecorrido(conCandidatos(provisional)).ok).toBe(true);
  });

  it("acepta una suma de p de 1 exacta", () => {
    const tres: Candidato[] = [
      { shape_id: "1", p: 0.5, sentido: "adelante", d_m: 0 },
      { shape_id: "2", p: 0.3, sentido: "adelante", d_m: 0 },
      { shape_id: "3", p: 0.2, sentido: "adelante", d_m: 0 },
    ];
    expect(validarRecorrido(conCandidatos(tres)).ok).toBe(true);
  });

  it("tolera el redondeo a 3 decimales en la suma de p (seis candidatos de 1/6)", () => {
    const seis: Candidato[] = ["1", "2", "3", "4", "5", "6"].map((shape_id) => ({
      shape_id,
      p: 0.167,
      sentido: "adelante",
      d_m: 0,
    }));
    expect(validarRecorrido(conCandidatos(seis)).ok).toBe(true);
  });

  it("acepta la suma de p menor que 1 (el resto es la probabilidad de no hacer ninguno)", () => {
    expect(validarRecorrido(conCandidatos([{ ...adelante, p: 0.4 }])).ok).toBe(true);
  });

  it("acepta diag opcional con su forma mínima", () => {
    const diag: Diag = {
      servicio: "v0 · red-0.3.0",
      fuente_sentido: "geometria",
      evaluados: [{ shape_id: "10", perp_m: 12.5, sentido: "adelante" }],
      historial: { n_pings: 4, ventana_s: 900, racha: 4 },
    };
    expect(validarRecorrido(conCandidatos([adelante], { diag })).ok).toBe(true);
  });
});

describe("validarRecorrido: violaciones", () => {
  it("rechaza un valor que no es objeto", () => {
    expect(problemasDe(null)[0]).toMatch(/^recorrido: debe ser un objeto/);
    expect(problemasDe([])[0]).toMatch(/^recorrido: debe ser un objeto/);
  });

  it("rechaza sin lista de candidatos", () => {
    expect(problemasDe({ version: 1 }).join("\n")).toMatch(/recorrido\.candidatos: debe ser una lista/);
  });

  it("rechaza sin version y con version que la app no acepta", () => {
    expect(problemasDe({ candidatos: [] }).join("\n")).toMatch(/recorrido\.version: falta/);
    expect(problemasDe(conCandidatos([], { version: 2 })).join("\n")).toMatch(/recorrido\.version: 2 no es una versión aceptada/);
    expect(problemasDe(conCandidatos([], { version: "1" })).join("\n")).toMatch(/recorrido\.version/);
  });

  it.each([0, 1.001, -0.5])("rechaza p = %s (fuera de (0, 1])", (p) => {
    expect(problemasDe(conCandidatos([{ ...adelante, p }])).join("\n")).toMatch(/recorrido\.candidatos\[0\]\.p/);
  });

  it("rechaza p con más de 3 decimales", () => {
    expect(problemasDe(conCandidatos([{ ...adelante, p: 0.1234 }])).join("\n")).toMatch(/recorrido\.candidatos\[0\]\.p/);
  });

  it("rechaza una suma de p mayor que 1 (fuera de la tolerancia de redondeo)", () => {
    const dos: Candidato[] = [
      { shape_id: "1", p: 0.6, sentido: "adelante", d_m: 0 },
      { shape_id: "2", p: 0.6, sentido: "adelante", d_m: 0 },
    ];
    expect(problemasDe(conCandidatos(dos)).join("\n")).toMatch(/la suma de p/);
  });

  it("rechaza un sentido que no es de los dos valores del contrato", () => {
    expect(problemasDe(conCandidatos([{ ...adelante, sentido: "ambos" }])).join("\n")).toMatch(
      /recorrido\.candidatos\[0\]\.sentido/,
    );
  });

  it("rechaza mezclar adelante y sin_confirmar en un mismo coche", () => {
    const mezclados: Candidato[] = [
      { shape_id: "10", p: 0.5, sentido: "adelante", d_m: 0 },
      { shape_id: "11", p: 0.5, sentido: "sin_confirmar", d_m: 0 },
    ];
    expect(problemasDe(conCandidatos(mezclados)).join("\n")).toMatch(/mezcla sentido/);
  });

  it.each([-1, 3.25])("rechaza d_m = %s (negativo o con más de 1 decimal)", (d_m) => {
    expect(problemasDe(conCandidatos([{ ...adelante, d_m }])).join("\n")).toMatch(/recorrido\.candidatos\[0\]\.d_m/);
  });

  it("rechaza shape_id vacío", () => {
    expect(problemasDe(conCandidatos([{ ...adelante, shape_id: "" }])).join("\n")).toMatch(
      /recorrido\.candidatos\[0\]\.shape_id/,
    );
  });

  it("rechaza candidatos fuera de orden por p", () => {
    const desordenados: Candidato[] = [
      { shape_id: "1", p: 0.3, sentido: "adelante", d_m: 0 },
      { shape_id: "2", p: 0.6, sentido: "adelante", d_m: 0 },
    ];
    expect(problemasDe(conCandidatos(desordenados)).join("\n")).toMatch(/orden incorrecto/);
  });

  it("rechaza, a igual p, shape_id descendente en comparación numérica (10 antes que 9)", () => {
    const empatados: Candidato[] = [
      { shape_id: "10", p: 0.5, sentido: "adelante", d_m: 0 },
      { shape_id: "9", p: 0.5, sentido: "adelante", d_m: 0 },
    ];
    expect(problemasDe(conCandidatos(empatados)).join("\n")).toMatch(/orden incorrecto/);
  });

  it("acepta a igual p el orden numérico ascendente (9 antes que 10)", () => {
    const empatados: Candidato[] = [
      { shape_id: "9", p: 0.5, sentido: "adelante", d_m: 0 },
      { shape_id: "10", p: 0.5, sentido: "adelante", d_m: 0 },
    ];
    expect(validarRecorrido(conCandidatos(empatados)).ok).toBe(true);
  });

  it("rechaza un diag sin servicio", () => {
    const diagInvalido = { evaluados: [], historial: { n_pings: 0, ventana_s: 900, racha: 0 } };
    expect(problemasDe(conCandidatos([], { diag: diagInvalido })).join("\n")).toMatch(/recorrido\.diag\.servicio/);
  });

  it("informa todos los problemas juntos, nombrando el campo", () => {
    const problemas = problemasDe(conCandidatos([{ ...adelante, p: 0, d_m: -2 }]));
    expect(problemas.length).toBeGreaterThanOrEqual(2);
    expect(problemas.some((p) => p.includes("recorrido.candidatos[0].p"))).toBe(true);
    expect(problemas.some((p) => p.includes("recorrido.candidatos[0].d_m"))).toBe(true);
  });
});

describe("versionAceptada", () => {
  it("acepta la versión vigente del contrato", () => {
    expect(versionAceptada(VERSION_RECORRIDO)).toBe(true);
  });

  it("rechaza una versión mayor, que la app ignora", () => {
    expect(versionAceptada(VERSION_RECORRIDO + 1)).toBe(false);
  });

  it("rechaza valores que no son un entero de versión", () => {
    expect(versionAceptada("1")).toBe(false);
    expect(versionAceptada(undefined)).toBe(false);
  });
});
