/**
 * Mapa base: gris claro de ArcGIS (Esri), sin key. Es lo que dice ADR 0005 hasta que F2.7 verifique
 * los términos de uso comercial; si no sirven, se pasa a teselas propias (PMTiles).
 * Nunca `tile.openstreetmap.org` (su política lo prohíbe para aplicaciones).
 */
export const TESELAS_URL =
  "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}";
export const TESELAS_ATRIBUCION = "Esri · © OpenStreetMap · datos: API Transporte CABA";
/** Zoom máximo con teselas propias del servicio; más allá Leaflet estira. */
export const TESELAS_ZOOM_NATIVO_MAX = 16;

/** Centro y zoom iniciales: Buenos Aires. */
export const CENTRO_INICIAL = { lat: -34.6037, lng: -58.3816 };
export const ZOOM_INICIAL = 13;
