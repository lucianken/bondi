// Contrato del paquete de datos (docs/contratos/paquete.md, versión 1).
// TS valida solo la forma del manifest y las versiones. El validador autoritativo
// (archivos, dibujo = modelo, vigencias) es el de Python en red/paquete (red-paquete.md, D4).

/** Versiones de contrato que esta versión de la app sabe leer (sin N−1 todavía). */
export const VERSIONES_SOPORTADAS = {
  paquete: 1,
  lote: 1,
  recorrido: 1,
  modelo: { mayor: 2, menor: 3 },
} as const;

export interface Contratos {
  paquete: number;
  lote: number;
  recorrido: number;
  modelo: string;
}

export interface Manifest {
  contrato: number;
  paquete: string;
  creado: string;
  red: string;
  contratos: Contratos;
  modelo: { version: string; contrato: string; lineas: number };
  fuentes: {
    label_line_map: { sha256: string };
    recorridos: { commit: string; fecha: string };
    checkpoint: { path: string; sha256: string };
  };
  lineas: { total: number; habilitadas: number };
  archivos: Record<string, { sha256: string; bytes: number }>;
}

export interface Calidad {
  lineas: Record<
    string,
    { habilitada: boolean; calidad?: "baja"; nota?: string; fantasma_pct?: number; no_anunciado_pct?: number }
  >;
}

export interface Catalogo {
  lineas: Record<string, { color: string; agencias: string[]; nombres_cortos: string[] }>;
}

export interface Parametros {
  punto_usuario: { tol_m: number; margin_m: number; stop_max_perp_m: number; stop_fallback_perp_m: number };
  eta: { ts_offset_s: number; min_rem_m: number; terminal_zone_m: number; stopped_mps: number };
  ping: { max_ping_age_s: number };
}

export type ResultadoManifest = { ok: true; manifest: Manifest } | { ok: false; problemas: string[] };

export type Compatibilidad = { usar: true } | { usar: false; motivo: string };

// Esquema declarativo: una hoja es una regla; un nodo, un objeto con sus campos.
interface Regla {
  valida: (v: unknown) => boolean;
  descr: string;
}
type Esquema = { [clave: string]: Regla | Esquema };

const RE_SHA256 = /^[0-9a-f]{64}$/i;
const RE_VERSION = /^\d+\.\d+$/;
const DESCR_SHA256 = "sha256 de 64 caracteres hexadecimales";

const esObjeto = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const esRegla = (r: Regla | Esquema): r is Regla => "valida" in r;
const regla = (valida: (v: unknown) => boolean, descr: string): Regla => ({ valida, descr });
const texto = regla((v) => typeof v === "string" && v.length > 0, "texto no vacío");
const patron = (re: RegExp, descr: string) => regla((v) => typeof v === "string" && re.test(v), descr);
const entero = (min: number) =>
  regla((v) => typeof v === "number" && Number.isInteger(v) && v >= min, `entero >= ${min}`);

const ESQUEMA_MANIFEST: Esquema = {
  contrato: entero(1),
  paquete: patron(/^\d{8}-\d{2}$/, "texto AAAAMMDD-NN"),
  creado: patron(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$/, "fecha ISO 8601 UTC"),
  red: texto,
  contratos: {
    paquete: entero(1),
    lote: entero(1),
    recorrido: entero(1),
    modelo: patron(RE_VERSION, "versión N.M"),
  },
  modelo: { version: texto, contrato: patron(RE_VERSION, "versión N.M"), lineas: entero(0) },
  fuentes: {
    label_line_map: { sha256: patron(RE_SHA256, DESCR_SHA256) },
    recorridos: { commit: texto, fecha: texto },
    checkpoint: { path: texto, sha256: patron(RE_SHA256, DESCR_SHA256) },
  },
  lineas: { total: entero(0), habilitadas: entero(0) },
  archivos: {}, // cada entrada se valida aparte, con ESQUEMA_ARCHIVO
};

const ESQUEMA_ARCHIVO: Esquema = {
  sha256: patron(RE_SHA256, DESCR_SHA256),
  bytes: entero(0),
};

// Un campo ausente se reporta como "falta"; uno de otro tipo, como "debe ser ...".
function chequear(valor: unknown, esquema: Esquema, ruta: string, problemas: string[]): void {
  if (!esObjeto(valor)) {
    problemas.push(`${ruta}: debe ser un objeto`);
    return;
  }
  for (const [clave, hoja] of Object.entries(esquema)) {
    const sub = `${ruta}.${clave}`;
    const v = valor[clave];
    if (v === undefined) problemas.push(`${sub}: falta`);
    else if (esRegla(hoja)) {
      if (!hoja.valida(v)) problemas.push(`${sub}: debe ser ${hoja.descr}`);
    } else chequear(v, hoja, sub, problemas);
  }
}

export function validarManifest(valor: unknown): ResultadoManifest {
  const problemas: string[] = [];
  chequear(valor, ESQUEMA_MANIFEST, "manifest", problemas);
  const archivos = esObjeto(valor) ? valor.archivos : undefined;
  if (esObjeto(archivos)) {
    for (const [ruta, archivo] of Object.entries(archivos)) {
      chequear(archivo, ESQUEMA_ARCHIVO, `manifest.archivos.${ruta}`, problemas);
    }
  }
  return problemas.length === 0 ? { ok: true, manifest: valor as Manifest } : { ok: false, problemas };
}

const versionModelo = (v: string): { mayor: number; menor: number } | undefined => {
  const m = /^(\d+)\.(\d+)$/.exec(v);
  return m ? { mayor: Number(m[1]), menor: Number(m[2]) } : undefined;
};

export function compatibilidad(manifest: Manifest): Compatibilidad {
  const { contratos: c } = manifest;
  for (const k of ["paquete", "lote", "recorrido"] as const) {
    if (c[k] !== VERSIONES_SOPORTADAS[k]) {
      return { usar: false, motivo: `contratos.${k} ${c[k]}: esta app lee la versión ${VERSIONES_SOPORTADAS[k]}` };
    }
  }
  // modelo: mismo mayor y menor igual o superior al que la app implementa (modelo.md).
  const { mayor, menor } = VERSIONES_SOPORTADAS.modelo;
  const modelo = versionModelo(c.modelo);
  if (!modelo || modelo.mayor !== mayor || modelo.menor < menor) {
    return {
      usar: false,
      motivo: `contratos.modelo ${c.modelo}: esta app implementa ${mayor}.${menor} (mismo mayor, menor igual o superior)`,
    };
  }
  return { usar: true };
}
