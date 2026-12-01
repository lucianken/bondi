// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { crearMapa, type MapaImperativo } from "./mapa-leaflet";

let contenedor: HTMLElement;
let mapa: MapaImperativo;

const marcadores = () => Array.from(contenedor.querySelectorAll<HTMLElement>(".bondi-marcador"));
const marcador = (clave: string) => contenedor.querySelector<HTMLElement>(`[data-clave="${clave}"]`);

beforeEach(() => {
  contenedor = document.createElement("div");
  document.body.appendChild(contenedor);
  mapa = crearMapa(contenedor, { urlTeselas: "" });
});

afterEach(() => {
  mapa.destruir();
  contenedor.remove();
});

describe("mapa imperativo", () => {
  it("muestra un marcador por cada clave", () => {
    mapa.actualizarMarcadores([
      { clave: "a", lat: -34.6, lng: -58.4 },
      { clave: "b", lat: -34.61, lng: -58.41 },
    ]);
    expect(marcadores()).toHaveLength(2);
    expect(marcador("a")).not.toBeNull();
    expect(marcador("b")).not.toBeNull();
  });

  it("mover un marcador lo actualiza en el lugar: es el mismo elemento, en otra posición", () => {
    mapa.actualizarMarcadores([{ clave: "a", lat: -34.6, lng: -58.4 }]);
    const antes = marcador("a");
    const posicionAntes = antes?.style.cssText;

    mapa.actualizarMarcadores([{ clave: "a", lat: -34.65, lng: -58.45 }]);

    expect(marcador("a")).toBe(antes);
    expect(marcadores()).toHaveLength(1);
    expect(marcador("a")?.style.cssText).not.toBe(posicionAntes);
  });

  it("repetir los mismos datos no recrea ni mueve nada", () => {
    const datos = [{ clave: "a", lat: -34.6, lng: -58.4 }];
    mapa.actualizarMarcadores(datos);
    const antes = marcador("a");
    const posicionAntes = antes?.style.cssText;

    mapa.actualizarMarcadores([...datos]);

    expect(marcador("a")).toBe(antes);
    expect(marcador("a")?.style.cssText).toBe(posicionAntes);
  });

  it("quita solo los marcadores que ya no vienen y deja intactos los demás", () => {
    mapa.actualizarMarcadores([
      { clave: "a", lat: -34.6, lng: -58.4 },
      { clave: "b", lat: -34.61, lng: -58.41 },
    ]);
    const b = marcador("b");

    mapa.actualizarMarcadores([{ clave: "b", lat: -34.61, lng: -58.41 }]);

    expect(marcador("a")).toBeNull();
    expect(marcador("b")).toBe(b);
  });
});
