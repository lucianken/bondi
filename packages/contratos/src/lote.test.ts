import { describe, expect, it } from 'vitest';
import { aceptaVersionLote, usaRecorridoDelLote, validarLote } from './lote';

function cocheBase(): Record<string, unknown> {
  return { id: '1234', lat: -34.6037, lon: -58.3816, ts: 1795012290 };
}

function loteBase(): Record<string, unknown> {
  return {
    v: 1,
    line: '39',
    paquete: '20261127-01',
    lote: 4821,
    proximoLote: 1795012380,
    serverTime: 1795012322,
    snapshotTs: 1795012290,
    stale: false,
    coches: [cocheBase()],
  };
}

function problemasDe(valor: unknown): string[] {
  const r = validarLote(valor);
  return r.ok ? [] : r.problemas;
}

function mencionan(problemas: string[], texto: string): boolean {
  return problemas.some((p) => p.includes(texto));
}

describe('validarLote: documento válido', () => {
  it('acepta un lote completo y devuelve el mismo documento', () => {
    const lote = loteBase();
    const r = validarLote(lote);
    expect(r.ok).toBe(true);
    if (r.ok) expect(r.lote).toEqual(lote);
  });

  it('acepta una línea sin coches', () => {
    expect(problemasDe({ ...loteBase(), coches: [] })).toEqual([]);
  });

  it('acepta proximoLote en null y sin snapshotTs', () => {
    const { snapshotTs: _omitido, ...sinSnapshot } = loteBase();
    expect(problemasDe({ ...sinSnapshot, proximoLote: null })).toEqual([]);
  });

  it('ignora los campos que no conoce', () => {
    expect(problemasDe({ ...loteBase(), campoNuevo: 1 })).toEqual([]);
  });

  it('acepta todos los campos opcionales del coche, y recorrido de cualquier forma', () => {
    const coche = {
      ...cocheBase(),
      interno: '2041',
      plate: 'AB123CD',
      speedKmh: 23,
      agency: 'Empresa',
      recorrido: { cualquier: 'cosa' },
      rumbo: 359,
      velObs: 15,
    };
    expect(problemasDe({ ...loteBase(), coches: [coche] })).toEqual([]);
  });
});

describe('validarLote: campos obligatorios', () => {
  it.each(['v', 'line', 'paquete', 'lote', 'serverTime', 'stale', 'coches'])(
    'rechaza un lote sin %s',
    (campo) => {
      const lote = loteBase();
      delete lote[campo];
      const r = validarLote(lote);
      expect(r.ok).toBe(false);
      expect(mencionan(problemasDe(lote), campo)).toBe(true);
    },
  );

  it('rechaza un valor que no es objeto', () => {
    expect(problemasDe(null)).not.toEqual([]);
    expect(problemasDe([])).not.toEqual([]);
  });

  it('rechaza line y paquete vacíos', () => {
    expect(mencionan(problemasDe({ ...loteBase(), line: '' }), 'line')).toBe(true);
    expect(mencionan(problemasDe({ ...loteBase(), paquete: '' }), 'paquete')).toBe(true);
  });

  it('rechaza stale que no es booleano', () => {
    expect(mencionan(problemasDe({ ...loteBase(), stale: 'no' }), 'stale')).toBe(true);
  });
});

describe('validarLote: tiempos en segundos', () => {
  it.each([
    ['serverTime', { serverTime: 1795012322000 }],
    ['proximoLote', { proximoLote: 1795012380000 }],
    ['snapshotTs', { snapshotTs: 1795012290000 }],
  ])('rechaza %s en milisegundos', (campo, cambio) => {
    expect(mencionan(problemasDe({ ...loteBase(), ...cambio }), campo)).toBe(true);
  });

  it('rechaza snapshotTs en null (el contrato lo omite)', () => {
    expect(mencionan(problemasDe({ ...loteBase(), snapshotTs: null }), 'snapshotTs')).toBe(true);
  });

  it('rechaza un tiempo que no es entero', () => {
    expect(mencionan(problemasDe({ ...loteBase(), serverTime: 1795012322.5 }), 'serverTime')).toBe(true);
  });

  it('rechaza ts en milisegundos del coche e indica el índice', () => {
    const coche = { ...cocheBase(), ts: 1795012290000 };
    expect(mencionan(problemasDe({ ...loteBase(), coches: [cocheBase(), coche] }), 'coches[1].ts')).toBe(true);
  });
});

describe('validarLote: coches', () => {
  it('informa el índice del coche con id faltante', () => {
    const { id: _omitido, ...sinId } = cocheBase();
    expect(mencionan(problemasDe({ ...loteBase(), coches: [cocheBase(), sinId] }), 'coches[1].id')).toBe(true);
  });

  it.each([
    ['lat', { lat: 91 }],
    ['lat', { lat: -90.5 }],
    ['lon', { lon: 181 }],
    ['lat', { lat: undefined }],
  ])('rechaza %s fuera de rango o ausente', (campo, cambio) => {
    const coche = { ...cocheBase(), ...cambio };
    expect(mencionan(problemasDe({ ...loteBase(), coches: [coche] }), `coches[0].${campo}`)).toBe(true);
  });

  it('rechaza la posición (0,0), que el caché no publica', () => {
    const coche = { ...cocheBase(), lat: 0, lon: 0 };
    expect(mencionan(problemasDe({ ...loteBase(), coches: [coche] }), '(0,0)')).toBe(true);
  });

  it('acepta un coche sin ts (se dibuja, no se predice)', () => {
    const { ts: _omitido, ...sinTs } = cocheBase();
    expect(problemasDe({ ...loteBase(), coches: [sinTs] })).toEqual([]);
  });

  it('rechaza speedKmh no entero y agency que no es string', () => {
    const coche = { ...cocheBase(), speedKmh: 12.5, agency: 7 };
    const problemas = problemasDe({ ...loteBase(), coches: [coche] });
    expect(mencionan(problemas, 'coches[0].speedKmh')).toBe(true);
    expect(mencionan(problemas, 'coches[0].agency')).toBe(true);
  });

  it.each([
    [360, false],
    [359, true],
    [-1, false],
    [0, true],
  ])('rumbo %i: válido = %s', (rumbo, valido) => {
    const coche = { ...cocheBase(), rumbo };
    expect(problemasDe({ ...loteBase(), coches: [coche] }).length === 0).toBe(valido);
  });

  it.each([
    [15, true],
    [15.1, false],
    [-0.1, false],
  ])('velObs %d: válido = %s', (velObs, valido) => {
    const coche = { ...cocheBase(), velObs };
    expect(problemasDe({ ...loteBase(), coches: [coche] }).length === 0).toBe(valido);
  });
});

describe('aceptaVersionLote', () => {
  it('acepta la versión 1 y rechaza una mayor (no se aplica) o inválida', () => {
    expect(aceptaVersionLote(1)).toBe(true);
    expect(aceptaVersionLote(2)).toBe(false);
    expect(aceptaVersionLote(0)).toBe(false);
    expect(aceptaVersionLote(1.5)).toBe(false);
  });
});

describe('usaRecorridoDelLote', () => {
  it('usa el recorrido solo si el lote trae el paquete cargado', () => {
    expect(usaRecorridoDelLote({ paquete: '20261127-01' }, '20261127-01')).toBe(true);
    expect(usaRecorridoDelLote({ paquete: '20261128-01' }, '20261127-01')).toBe(false);
  });
});
