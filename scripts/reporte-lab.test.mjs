import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { reporteLab } from "./reporte-lab.mjs";

const HOY = new Date("2027-02-01T12:00:00Z");

function labCon(funciones) {
  const dir = mkdtempSync(join(tmpdir(), "lab-"));
  for (const [nombre, contenido] of Object.entries(funciones)) {
    mkdirSync(join(dir, nombre));
    if (contenido !== null) writeFileSync(join(dir, nombre, "lab.json"), contenido);
  }
  return dir;
}

describe("reporteLab", () => {
  it("no tiene nada que informar si no hay carpeta", () => {
    const r = reporteLab(join(tmpdir(), "no-existe-lab-xyz"), HOY);
    expect(r).toEqual({ funciones: [], problemas: [] });
  });

  it("marca vencida solo la función con más de 6 semanas", () => {
    const dir = labCon({
      vieja: JSON.stringify({ creada: "2026-12-01", estado: "en prueba" }),
      reciente: JSON.stringify({ creada: "2027-01-20", estado: "en prueba" }),
      justa: JSON.stringify({ creada: "2026-12-21", estado: "en prueba" }), // 42 días
    });
    const { funciones } = reporteLab(dir, HOY);
    const porNombre = Object.fromEntries(funciones.map((f) => [f.nombre, f.vencida]));
    expect(porNombre).toEqual({ vieja: true, reciente: false, justa: false });
  });

  it("informa como problema el lab.json faltante, roto o con campos inválidos", () => {
    const dir = labCon({
      sinArchivo: null,
      roto: "{no es json",
      fechaMala: JSON.stringify({ creada: "ayer", estado: "en prueba" }),
      estadoMalo: JSON.stringify({ creada: "2027-01-01", estado: "quizás" }),
    });
    const { funciones, problemas } = reporteLab(dir, HOY);
    expect(funciones).toEqual([]);
    expect(problemas).toHaveLength(4);
  });
});
