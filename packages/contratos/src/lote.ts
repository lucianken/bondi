// Lote del caché, versión 1 (docs/contratos/lote.md): respuesta de una línea
// (`linea/<N>.json`). El campo `recorrido` se tipa como unknown: su validador vive en recorrido.ts.

export const VERSION_LOTE = 1;

/** Epoch en segundos. Un valor igual o mayor es milisegundos (el contrato fija segundos). */
const MAX_EPOCH_S = 1e11;

export interface Coche {
  id: string;
  interno?: string;
  plate?: string;
  lat: number;
  lon: number;
  ts?: number;
  speedKmh?: number;
  agency?: string;
  recorrido?: unknown;
  rumbo?: number;
  velObs?: number;
}

export interface Lote {
  v: number;
  line: string;
  paquete: string;
  lote: number;
  proximoLote?: number | null;
  serverTime: number;
  snapshotTs?: number;
  stale: boolean;
  coches: Coche[];
}

export type ResultadoLote = { ok: true; lote: Lote } | { ok: false; problemas: string[] };

type Dic = Record<string, unknown>;

const esObjeto = (x: unknown): x is Dic => typeof x === 'object' && x !== null && !Array.isArray(x);
const esEntero = (x: unknown): x is number => typeof x === 'number' && Number.isInteger(x);
const esNumero = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);

function revisarEpoch(valor: unknown, campo: string, problemas: string[]): void {
  if (!esEntero(valor)) problemas.push(`${campo} debe ser un entero (epoch en segundos)`);
  else if (valor >= MAX_EPOCH_S) problemas.push(`${campo} debe estar en segundos, no en milisegundos`);
}

function revisarCoche(valor: unknown, i: number, problemas: string[]): void {
  const campo = (nombre: string) => `coches[${i}].${nombre}`;
  if (!esObjeto(valor)) {
    problemas.push(`coches[${i}] debe ser un objeto`);
    return;
  }
  if (typeof valor.id !== 'string') problemas.push(`${campo('id')} debe ser un string`);
  if (valor.interno !== undefined && typeof valor.interno !== 'string') {
    problemas.push(`${campo('interno')} debe ser un string`);
  }
  if (valor.plate !== undefined && typeof valor.plate !== 'string') {
    problemas.push(`${campo('plate')} debe ser un string`);
  }
  const lat = valor.lat;
  const lon = valor.lon;
  if (!esNumero(lat) || lat < -90 || lat > 90) {
    problemas.push(`${campo('lat')} debe ser un número en grados entre -90 y 90`);
  }
  if (!esNumero(lon) || lon < -180 || lon > 180) {
    problemas.push(`${campo('lon')} debe ser un número en grados entre -180 y 180`);
  }
  if (lat === 0 && lon === 0) problemas.push(`${campo('lat/lon')} (0,0) no es una posición válida`);
  if (valor.ts !== undefined) revisarEpoch(valor.ts, campo('ts'), problemas);
  if (valor.speedKmh !== undefined && !esEntero(valor.speedKmh)) {
    problemas.push(`${campo('speedKmh')} debe ser un entero en km/h`);
  }
  if (valor.agency !== undefined && typeof valor.agency !== 'string') {
    problemas.push(`${campo('agency')} debe ser un string`);
  }
  const rumbo = valor.rumbo;
  if (rumbo !== undefined && (!esEntero(rumbo) || rumbo < 0 || rumbo >= 360)) {
    problemas.push(`${campo('rumbo')} debe ser un entero en [0, 360)`);
  }
  const velObs = valor.velObs;
  if (velObs !== undefined && (!esNumero(velObs) || velObs < 0 || velObs > 15)) {
    problemas.push(`${campo('velObs')} debe ser un número en m/s entre 0 y 15`);
  }
}

/** Valida la forma de un lote de línea. Los campos desconocidos se ignoran (el contrato lo pide). */
export function validarLote(valor: unknown): ResultadoLote {
  if (!esObjeto(valor)) return { ok: false, problemas: ['el lote debe ser un objeto'] };
  const problemas: string[] = [];
  if (!esEntero(valor.v) || valor.v < 1) problemas.push('v debe ser un entero mayor o igual a 1');
  if (typeof valor.line !== 'string' || valor.line === '') problemas.push('line debe ser un string no vacío');
  if (typeof valor.paquete !== 'string' || valor.paquete === '') {
    problemas.push('paquete debe ser un string no vacío');
  }
  if (!esEntero(valor.lote)) problemas.push('lote debe ser un entero');
  // proximoLote acepta null (sin estimación); snapshotTs, si está, es un entero (nunca null).
  if (valor.proximoLote !== undefined && valor.proximoLote !== null) {
    revisarEpoch(valor.proximoLote, 'proximoLote', problemas);
  }
  revisarEpoch(valor.serverTime, 'serverTime', problemas);
  if (valor.snapshotTs !== undefined) revisarEpoch(valor.snapshotTs, 'snapshotTs', problemas);
  if (typeof valor.stale !== 'boolean') problemas.push('stale debe ser booleano');
  if (!Array.isArray(valor.coches)) {
    problemas.push('coches debe ser un array');
  } else {
    valor.coches.forEach((coche: unknown, i: number) => revisarCoche(coche, i, problemas));
  }
  if (problemas.length > 0) return { ok: false, problemas };
  return { ok: true, lote: valor as unknown as Lote };
}

/** Versiones que la app lee: la actual y la anterior mientras exista (hoy solo la 1). Un `v` mayor no se aplica. */
export function aceptaVersionLote(v: number): boolean {
  return Number.isInteger(v) && v >= Math.max(1, VERSION_LOTE - 1) && v <= VERSION_LOTE;
}

/** Un recorrido solo se usa si su lote trae el mismo `paquete` que la app tiene cargado. */
export function usaRecorridoDelLote(lote: Pick<Lote, 'paquete'>, paqueteCargado: string): boolean {
  return lote.paquete === paqueteCargado;
}
