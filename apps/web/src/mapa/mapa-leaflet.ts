import L from "leaflet";
import {
  CENTRO_INICIAL,
  TESELAS_ATRIBUCION,
  TESELAS_URL,
  TESELAS_ZOOM_NATIVO_MAX,
  ZOOM_INICIAL,
} from "./config";

export interface MarcadorDatos {
  /** Identidad estable del marcador (p. ej. el coche). Con la misma clave se reusa el marcador. */
  readonly clave: string;
  readonly lat: number;
  readonly lng: number;
}

export interface MapaImperativo {
  /**
   * Sincroniza los marcadores con la lista dada, en el lugar: los que siguen se mueven con
   * `setLatLng` (el elemento del DOM es el mismo), los nuevos se crean y los que faltan se quitan.
   */
  actualizarMarcadores(marcadores: readonly MarcadorDatos[]): void;
  destruir(): void;
}

interface OpcionesMapa {
  /** Plantilla de teselas; por defecto la de `config.ts`. Los tests pasan una vacía para no pedir red. */
  readonly urlTeselas?: string;
}

const ICONO = L.divIcon({ className: "bondi-marcador", iconSize: [16, 16], html: "" });

/** Crea el mapa de Leaflet dentro de `contenedor`. React no toca nada de lo que dibuja Leaflet. */
export function crearMapa(contenedor: HTMLElement, opciones: OpcionesMapa = {}): MapaImperativo {
  const mapa = L.map(contenedor, { zoomControl: true }).setView(
    [CENTRO_INICIAL.lat, CENTRO_INICIAL.lng],
    ZOOM_INICIAL,
  );
  const urlTeselas = opciones.urlTeselas ?? TESELAS_URL;
  if (urlTeselas) {
    L.tileLayer(urlTeselas, {
      attribution: TESELAS_ATRIBUCION,
      maxNativeZoom: TESELAS_ZOOM_NATIVO_MAX,
      maxZoom: 19,
    }).addTo(mapa);
  }

  const marcadores = new Map<string, L.Marker>();

  return {
    actualizarMarcadores(nuevos) {
      const vistas = new Set<string>();
      for (const { clave, lat, lng } of nuevos) {
        vistas.add(clave);
        const existente = marcadores.get(clave);
        if (existente) {
          const actual = existente.getLatLng();
          if (actual.lat !== lat || actual.lng !== lng) existente.setLatLng([lat, lng]);
          continue;
        }
        const marcador = L.marker([lat, lng], { icon: ICONO, keyboard: false }).addTo(mapa);
        marcador.getElement()?.setAttribute("data-clave", clave);
        marcadores.set(clave, marcador);
      }
      for (const [clave, marcador] of marcadores) {
        if (vistas.has(clave)) continue;
        marcador.remove();
        marcadores.delete(clave);
      }
    },
    destruir() {
      marcadores.clear();
      mapa.remove();
    },
  };
}
