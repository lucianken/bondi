import { describe, expect, it } from 'vitest';
import {
  agenciasPorLinea,
  fechaBuenosAires,
  indiceDeSufijos,
  lineaDeLabel,
  posicionValida,
  sufijoDeLabel,
  vigente,
  type LabelLineMapV3,
  type PendientesLabel,
} from './identificacion';

const mapa: LabelLineMapV3 = {
  version: 3,
  other_lines: {},
  lines: {
    '12': {
      agencies: [
        { agencyId: '56', agencyName: 'Vieja', from: '2010-01-01', to: null },
        { agencyId: '56', agencyName: 'Nueva', from: '2025-01-01', to: null },
        { agencyId: '70', agencyName: 'Otra', from: '2023-05-01', to: null },
        { agencyId: '80', agencyName: 'Vencida', from: '2010-01-01', to: '2011-01-01' },
      ],
      suffixes: [],
    },
    '13': {
      agencies: [{ agencyId: '90', agencyName: 'Sola vencida', from: '2010-01-01', to: '2011-01-01' }],
      suffixes: [],
    },
    '39': {
      agencies: [
        { agencyId: '56', agencyName: 'Empresa A', from: '2020-01-01', to: '2026-06-30' },
        { agencyId: '57', agencyName: 'Empresa B', from: '2026-07-01', to: null },
      ],
      suffixes: [
        { suffix: '39A', agencyId: '56', from: '2020-01-01', to: null },
        { suffix: 'X1', agencyId: '56', from: '2020-01-01', to: '2026-06-30' },
      ],
    },
    '40': {
      agencies: [{ agencyId: '57', agencyName: 'Empresa B', from: '2026-07-01', to: null }],
      suffixes: [{ suffix: 'X1', agencyId: '57', from: '2026-07-01', to: null }],
    },
  },
};

const pendientes: PendientesLabel = {
  pending: {
    P1: {
      scope: 'amba',
      from: '2026-01-01',
      to: null,
      agencyId: '70',
      agencyName: 'Otra',
      candidates: ['12', '40'],
    },
    P2: { scope: 'other', from: '2026-01-01', to: null, candidates: ['500'] },
    P3: { scope: 'amba', from: '2026-01-01', to: '2026-02-01', candidates: ['9'] },
    X1: { scope: 'amba', from: '2020-01-01', to: null, candidates: ['1'] },
    U1: { scope: 'unknown', from: '2020-01-01', to: null, candidates: [] },
  },
};

const HOY = '2026-12-17';

describe('sufijoDeLabel', () => {
  it.each([
    ['1234-39A', '39A'],
    ['12-34-56B', '56B'],
    ['1234-P1', 'P1'],
  ])('toma lo posterior al último guion: %s → %s', (label, esperado) => {
    expect(sufijoDeLabel(label)).toBe(esperado);
  });

  it.each(['1234', '1234-', ''])('null sin guion o sin sufijo: "%s"', (label) => {
    expect(sufijoDeLabel(label)).toBeNull();
  });
});

describe('fechaBuenosAires', () => {
  it('a las 21 h de Buenos Aires ya es el día anterior en UTC', () => {
    expect(fechaBuenosAires(Date.parse('2026-12-18T00:00:00Z'))).toBe('2026-12-17');
  });

  it('justo antes de medianoche en Buenos Aires todavía es el mismo día', () => {
    expect(fechaBuenosAires(Date.parse('2026-12-18T02:59:59.999Z'))).toBe('2026-12-17');
  });

  it('a medianoche en Buenos Aires cambia el día', () => {
    expect(fechaBuenosAires(Date.parse('2026-12-18T03:00:00Z'))).toBe('2026-12-18');
  });
});

describe('vigente', () => {
  it('incluye ambos extremos del período', () => {
    const periodo = { from: '2026-07-01', to: '2026-07-31' };
    expect(vigente(periodo, '2026-07-01')).toBe(true);
    expect(vigente(periodo, '2026-07-31')).toBe(true);
  });

  it('fuera del período no está vigente', () => {
    const periodo = { from: '2026-07-01', to: '2026-07-31' };
    expect(vigente(periodo, '2026-06-30')).toBe(false);
    expect(vigente(periodo, '2026-08-01')).toBe(false);
  });

  it('to null es vigente sin fin', () => {
    expect(vigente({ from: '2026-07-01', to: null }, '2030-01-01')).toBe(true);
  });
});

describe('indiceDeSufijos', () => {
  const indice = indiceDeSufijos(mapa, pendientes, HOY);

  it('un sufijo resuelto da su línea y su agencia', () => {
    expect(indice.get('39A')).toEqual({
      agencyId: '56',
      agencyName: 'Empresa A',
      line: '39',
      lines: ['39'],
    });
  });

  it('un sufijo pendiente da línea null con sus candidatas', () => {
    expect(indice.get('P1')).toEqual({
      agencyId: '70',
      agencyName: 'Otra',
      line: null,
      lines: ['12', '40'],
    });
  });

  it('un pendiente de otro país o fuera de vigencia no entra', () => {
    expect(indice.has('P2')).toBe(false);
    expect(indice.has('P3')).toBe(false);
  });

  it('un pendiente de alcance desconocido entra como pendiente', () => {
    expect(indice.get('U1')?.line).toBeNull();
  });

  it('un sufijo resuelto tiene prioridad sobre un pendiente con el mismo sufijo', () => {
    expect(indice.get('X1')?.line).toBe('40');
  });

  it('un sufijo que no figura en ninguna parte no está en el índice', () => {
    expect(indice.has('ZZZ')).toBe(false);
  });

  it('el nombre de la agencia sale de la lista de la línea aunque ya no esté vigente', () => {
    expect(indiceDeSufijos(mapa, null, '2026-06-30').get('39A')?.agencyName).toBe('Empresa A');
  });

  it('sin pendientes solo quedan los resueltos', () => {
    expect(indiceDeSufijos(mapa, null, HOY).has('P1')).toBe(false);
  });

  it('un sufijo reasignado a otra línea cambia según la fecha', () => {
    expect(indiceDeSufijos(mapa, null, '2026-06-30').get('X1')?.line).toBe('39');
    expect(indiceDeSufijos(mapa, null, '2026-07-01').get('X1')?.line).toBe('40');
  });

  it('si dos líneas tienen el sufijo vigente, gana la asignación con from más reciente', () => {
    const dos: LabelLineMapV3 = {
      version: 3,
      other_lines: {},
      lines: {
        '5': { agencies: [], suffixes: [{ suffix: 'Z9', agencyId: '1', from: '2026-01-01', to: null }] },
        '6': { agencies: [], suffixes: [{ suffix: 'Z9', agencyId: '2', from: '2025-01-01', to: null }] },
      },
    };
    expect(indiceDeSufijos(dos, null, HOY).get('Z9')?.line).toBe('5');
  });
});

describe('agenciasPorLinea', () => {
  it('ordena por from descendente y no repite agencyId (gana el from más nuevo)', () => {
    expect(agenciasPorLinea(mapa, HOY).get('12')).toEqual([
      { agencyId: '56', agencyName: 'Nueva', from: '2025-01-01' },
      { agencyId: '70', agencyName: 'Otra', from: '2023-05-01' },
    ]);
  });

  it('solo cuenta las agencias vigentes en la fecha pedida', () => {
    expect(agenciasPorLinea(mapa, '2026-06-30').get('39')).toEqual([
      { agencyId: '56', agencyName: 'Empresa A', from: '2020-01-01' },
    ]);
    expect(agenciasPorLinea(mapa, HOY).get('39')).toEqual([
      { agencyId: '57', agencyName: 'Empresa B', from: '2026-07-01' },
    ]);
  });

  it('una línea sin agencia vigente no aparece', () => {
    expect(agenciasPorLinea(mapa, HOY).has('13')).toBe(false);
  });
});

describe('lineaDeLabel', () => {
  const indice = indiceDeSufijos(mapa, pendientes, HOY);

  it('devuelve la línea del sufijo resuelto', () => {
    expect(lineaDeLabel('1234-39A', indice)).toBe('39');
  });

  it('un sufijo pendiente no da línea', () => {
    expect(lineaDeLabel('1234-P1', indice)).toBeNull();
  });

  it('un sufijo desconocido no da línea', () => {
    expect(lineaDeLabel('1234-ZZZ', indice)).toBeNull();
  });

  it('un label sin sufijo no da línea', () => {
    expect(lineaDeLabel('1234', indice)).toBeNull();
  });
});

describe('posicionValida', () => {
  const LABEL = '1234-39A';

  it('acepta una posición dentro del AMBA', () => {
    expect(posicionValida(-34.6, -58.4, LABEL)).toBe(true);
  });

  it.each([
    [-35.1, -59.1],
    [-34.3, -57.9],
  ])('acepta los bordes del bbox (lat %s, lon %s)', (lat, lon) => {
    expect(posicionValida(lat, lon, LABEL)).toBe(true);
  });

  it.each([
    [-35.1001, -58.4],
    [-34.2999, -58.4],
    [-34.6, -59.1001],
    [-34.6, -57.8999],
  ])('rechaza fuera del bbox (lat %s, lon %s)', (lat, lon) => {
    expect(posicionValida(lat, lon, LABEL)).toBe(false);
  });

  it('rechaza coordenadas en 0', () => {
    expect(posicionValida(0, -58.4, LABEL)).toBe(false);
    expect(posicionValida(-34.6, 0, LABEL)).toBe(false);
  });

  it('rechaza un label sin guion o vacío', () => {
    expect(posicionValida(-34.6, -58.4, '1234')).toBe(false);
    expect(posicionValida(-34.6, -58.4, '')).toBe(false);
  });

  it('rechaza coordenadas no numéricas', () => {
    expect(posicionValida(Number.NaN, -58.4, LABEL)).toBe(false);
  });
});
