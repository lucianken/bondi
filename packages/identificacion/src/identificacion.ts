// Identificación de línea por sufijo del label (LABEL_LINE_MAP v3).
// Regla: la línea de un coche sale solo del sufijo del label, nunca de route_id, trip_id ni start_time.
// Port de proyectoconsola/js/labelLineMapUtil.js. Sin red ni entorno: el reloj entra como `ahoraMs`.

/** Vigencia inclusive en AAAA-MM-DD; `to: null` = vigente. */
interface Periodo {
  from: string;
  to: string | null;
}

interface AgenciaLinea extends Periodo {
  agencyId: string;
  agencyName: string;
}

interface SufijoLinea extends Periodo {
  suffix: string;
  agencyId: string;
}

export interface EntradaLinea {
  agencies: AgenciaLinea[];
  suffixes: SufijoLinea[];
}

/** LABEL_LINE_MAP.json v3. `lines` = solo AMBA; `other_lines` = homónimos del resto del país. */
export interface LabelLineMapV3 {
  version: 3;
  lines: Record<string, EntradaLinea>;
  other_lines: Record<string, EntradaLinea>;
}

type AlcancePendiente = 'amba' | 'other' | 'unknown';

export interface SufijoPendiente extends Periodo {
  scope: AlcancePendiente;
  agencyId?: string | null;
  agencyName?: string | null;
  candidates?: string[];
}

/** pending_label_work.json: sufijos sin resolver, con candidatas. */
export interface PendientesLabel {
  pending: Record<string, SufijoPendiente>;
}

/** Entrada del índice de sufijos. `line` null = pendiente (candidatas en `lines`). */
interface EntradaSufijo {
  agencyId: string | null;
  agencyName: string | null;
  line: string | null;
  lines: string[];
}

interface AgenciaVigente {
  agencyId: string;
  agencyName: string;
  from: string;
}

const DESFASE_BA_MS = 3 * 60 * 60 * 1000;

/** Texto posterior al último guion; null si no hay guion o queda vacío. */
export function sufijoDeLabel(label: string): string | null {
  const guion = label.lastIndexOf('-');
  if (guion < 0) return null;
  const sufijo = label.slice(guion + 1);
  return sufijo === '' ? null : sufijo;
}

/** Fecha AAAA-MM-DD en America/Argentina/Buenos_Aires (UTC−3 fijo). */
export function fechaBuenosAires(ahoraMs: number): string {
  return new Date(ahoraMs - DESFASE_BA_MS).toISOString().slice(0, 10);
}

export function vigente(periodo: Periodo, fecha: string): boolean {
  return periodo.from <= fecha && (periodo.to === null || fecha <= periodo.to);
}

/**
 * Port de buildSuffixEntries. Sufijo resuelto → su línea. Pendiente → línea null con candidatas.
 * Los pendientes de alcance `other` se ignoran; un resuelto tiene prioridad sobre un pendiente.
 * Si un sufijo tuvo varias asignaciones vigentes, gana la de `from` más reciente.
 */
export function indiceDeSufijos(
  mapa: LabelLineMapV3,
  pendientes: PendientesLabel | null,
  fecha: string,
): Map<string, EntradaSufijo> {
  const resultado = new Map<string, EntradaSufijo>();
  const desdeElegido = new Map<string, string>();

  for (const [linea, entrada] of Object.entries(mapa.lines)) {
    const agenciaPorId = new Map(entrada.agencies.map((a) => [a.agencyId, a] as const));
    for (const s of entrada.suffixes) {
      if (!vigente(s, fecha)) continue;
      const desdePrevio = desdeElegido.get(s.suffix);
      if (desdePrevio !== undefined && desdePrevio > s.from) continue;
      const agencia = agenciaPorId.get(s.agencyId);
      resultado.set(s.suffix, {
        agencyId: agencia?.agencyId || s.agencyId || null,
        agencyName: agencia?.agencyName || null,
        line: linea,
        lines: [linea],
      });
      desdeElegido.set(s.suffix, s.from);
    }
  }

  for (const [sufijo, p] of Object.entries(pendientes?.pending ?? {})) {
    if (p.scope === 'other') continue; // no-AMBA: no interesa
    if (!vigente(p, fecha)) continue;
    if (resultado.has(sufijo)) continue; // el map resuelto tiene prioridad
    resultado.set(sufijo, {
      agencyId: p.agencyId || null,
      agencyName: p.agencyName || null,
      line: null,
      lines: p.candidates ?? [],
    });
  }

  return resultado;
}

/**
 * Port de buildLineAgencyIndex. Por línea, las agencias vigentes a la fecha: sin repetir agencyId
 * (gana la de `from` más reciente) y ordenadas por `from` descendente. Solo líneas con agencia vigente.
 */
export function agenciasPorLinea(mapa: LabelLineMapV3, fecha: string): Map<string, AgenciaVigente[]> {
  const indice = new Map<string, AgenciaVigente[]>();

  for (const [linea, entrada] of Object.entries(mapa.lines)) {
    const vistas = new Set<string>();
    const agencias = entrada.agencies
      .filter((a) => a.agencyId !== '' && vigente(a, fecha))
      .sort((a, b) => b.from.localeCompare(a.from))
      .filter((a) => {
        if (vistas.has(a.agencyId)) return false;
        vistas.add(a.agencyId);
        return true;
      })
      .map((a) => ({ agencyId: a.agencyId, agencyName: a.agencyName, from: a.from }));
    if (agencias.length > 0) indice.set(linea, agencias);
  }

  return indice;
}

/** Línea del coche según su sufijo; null si el sufijo está pendiente, es desconocido o el label no tiene sufijo. */
export function lineaDeLabel(label: string, indice: Map<string, EntradaSufijo>): string | null {
  const sufijo = sufijoDeLabel(label);
  if (sufijo === null) return null;
  return indice.get(sufijo)?.line ?? null;
}

const CAJA_AMBA = { latMin: -35.1, latMax: -34.3, lonMin: -59.1, lonMax: -57.9 };

/** Validación de coches: dentro del bbox AMBA, sin coordenadas 0, con label que tenga guion y no esté vacío. */
export function posicionValida(lat: number, lon: number, label: string): boolean {
  if (label === '' || !label.includes('-')) return false;
  if (lat === 0 || lon === 0) return false;
  return (
    lat >= CAJA_AMBA.latMin &&
    lat <= CAJA_AMBA.latMax &&
    lon >= CAJA_AMBA.lonMin &&
    lon <= CAJA_AMBA.lonMax
  );
}
