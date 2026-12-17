import { describe, expect, it } from "vitest";
import {
  VERSIONES_SOPORTADAS,
  compatibilidad,
  validarManifest,
  type Calidad,
  type Catalogo,
  type Compatibilidad,
  type Contratos,
  type Manifest,
  type Parametros,
  type ResultadoManifest,
} from "./paquete";

const HEX = "a".repeat(64);

const VALIDO: Manifest = {
  contrato: 1,
  paquete: "20261127-01",
  creado: "2026-11-27T12:00:00Z",
  red: "red-0.3.0",
  contratos: { paquete: 1, lote: 1, recorrido: 1, modelo: "2.3" },
  modelo: { version: "path_v4_l1_s1_r20261205", contrato: "2.3", lineas: 129 },
  fuentes: {
    label_line_map: { sha256: HEX },
    recorridos: { commit: "d0fc327", fecha: "2026-12-05" },
    checkpoint: { path: "path_eta.pt", sha256: HEX },
  },
  lineas: { total: 129, habilitadas: 118 },
  archivos: {
    "modelo/path_eta.onnx": { sha256: HEX, bytes: 2649787 },
    "recorridos/39.json": { sha256: HEX, bytes: 1000 },
  },
};

type Mapa = Record<string, unknown>;
const copia = (): Mapa => JSON.parse(JSON.stringify(VALIDO)) as Mapa;
const sub = (m: Mapa, clave: string) => m[clave] as Mapa;

describe("validarManifest", () => {
  it("acepta un manifest válido sin cambiarlo", () => {
    const r: ResultadoManifest = validarManifest(copia());
    expect(r).toEqual({ ok: true, manifest: VALIDO });
  });

  it("rechaza lo que no es un objeto", () => {
    expect(validarManifest(null)).toMatchObject({ ok: false });
  });

  it.each<[string, (m: Mapa) => void]>([
    ["paquete", (m) => delete m["paquete"]],
    ["paquete", (m) => (m["paquete"] = "20261127-1")],
    ["paquete", (m) => (m["paquete"] = 20261127)],
    ["creado", (m) => (m["creado"] = "27/11/2026")],
    ["red", (m) => (m["red"] = "")],
    ["contrato", (m) => (m["contrato"] = 1.5)],
    ["contratos", (m) => delete m["contratos"]],
    ["contratos.modelo", (m) => (sub(m, "contratos")["modelo"] = 2.3)],
    ["modelo", (m) => delete m["modelo"]],
    ["modelo.lineas", (m) => (sub(m, "modelo")["lineas"] = -1)],
    ["fuentes", (m) => delete m["fuentes"]],
    ["lineas.total", (m) => (sub(m, "lineas")["total"] = "129")],
    ["archivos", (m) => delete m["archivos"]],
    ["archivos.modelo/path_eta.onnx.sha256", (m) => (sub(sub(m, "archivos"), "modelo/path_eta.onnx")["sha256"] = "XYZ")],
    ["archivos.modelo/path_eta.onnx.bytes", (m) => (sub(sub(m, "archivos"), "modelo/path_eta.onnx")["bytes"] = 1.5)],
    ["archivos.recorridos/39.json.bytes", (m) => (sub(sub(m, "archivos"), "recorridos/39.json")["bytes"] = -1)],
  ])("reporta el campo %s cuando falta o es inválido", (campo, mutar) => {
    const m = copia();
    mutar(m);
    const r = validarManifest(m);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.problemas.some((p) => p.startsWith(`manifest.${campo}:`))).toBe(true);
  });

  it("reporta todos los problemas, no solo el primero", () => {
    const m = copia();
    m["paquete"] = "x";
    m["red"] = "";
    const r = validarManifest(m);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.problemas).toHaveLength(2);
  });
});

describe("compatibilidad", () => {
  const con = (contratos: Partial<Contratos>): Manifest => ({
    ...VALIDO,
    contratos: { ...VALIDO.contratos, ...contratos },
  });

  it("usa las versiones soportadas tal como están declaradas", () => {
    const { paquete, lote, recorrido } = VERSIONES_SOPORTADAS;
    const r: Compatibilidad = compatibilidad(con({ paquete, lote, recorrido, modelo: "2.3" }));
    expect(r).toEqual({ usar: true });
  });

  it.each([{}, { modelo: "2.4" }])("acepta el modelo 2.3 o posterior del mismo mayor: %j", (c) => {
    expect(compatibilidad(con(c))).toEqual({ usar: true });
  });

  it("los archivos del paquete tienen la forma de su contrato", () => {
    // Ejemplos de paquete.md: calidad, catálogo y parámetros del paquete v0.
    const calidad: Calidad = { lineas: { "61": { habilitada: false, calidad: "baja", nota: "motivo medido" } } };
    const catalogo: Catalogo = { lineas: { "39": { color: "e30613", agencias: ["Empresa"], nombres_cortos: ["39"] } } };
    const parametros: Parametros = {
      punto_usuario: { tol_m: 45, margin_m: 20, stop_max_perp_m: 100, stop_fallback_perp_m: 25 },
      eta: { ts_offset_s: 30, min_rem_m: 100, terminal_zone_m: 300, stopped_mps: 0.5 },
      ping: { max_ping_age_s: 600 },
    };
    expect(calidad.lineas["61"]?.habilitada).toBe(false);
    expect(catalogo.lineas["39"]?.color).toMatch(/^[0-9a-f]{6}$/);
    expect(parametros.eta.ts_offset_s).toBe(30);
  });

  it.each<[string, Partial<Contratos>]>([
    ["paquete", { paquete: 2 }],
    ["lote", { lote: 2 }],
    ["recorrido", { recorrido: 2 }],
    ["modelo", { modelo: "3.0" }],
    ["modelo", { modelo: "2.2" }],
  ])("rechaza %s con un motivo que lo nombra: %j", (campo, c) => {
    expect(compatibilidad(con(c))).toMatchObject({ usar: false, motivo: expect.stringContaining(campo) });
  });
});
