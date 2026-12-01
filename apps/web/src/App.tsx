import { extensiones } from "@lab-extensiones";
import { Mapa } from "@/mapa/Mapa";
import type { MarcadorDatos } from "@/mapa/mapa-leaflet";

const OBELISCO: readonly MarcadorDatos[] = [{ clave: "obelisco", lat: -34.6037, lng: -58.3816 }];

/** Pantalla mínima de la base (F3.1): monta el mapa. Las pantallas reales llegan en F3.4–F3.6. */
export function App() {
  const Insignia = extensiones.insignia;
  return (
    <div className="relative h-full w-full">
      <Mapa className="h-full w-full" marcadores={OBELISCO} />
      {Insignia ? (
        <div className="absolute top-2 right-2 z-[1000]">
          <Insignia />
        </div>
      ) : null}
    </div>
  );
}
