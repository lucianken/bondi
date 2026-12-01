import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { crearMapa, type MapaImperativo, type MarcadorDatos } from "./mapa-leaflet";

interface Props {
  readonly marcadores: readonly MarcadorDatos[];
  readonly className?: string;
}

/**
 * Envoltorio de React sobre el mapa imperativo. React solo monta el contenedor y le pasa los datos:
 * los marcadores los dibuja y mueve Leaflet, nunca el árbol de React.
 */
export function Mapa({ marcadores, className }: Props) {
  const contenedor = useRef<HTMLDivElement>(null);
  const mapa = useRef<MapaImperativo | null>(null);

  // El de creación va primero: React corre los efectos en orden, así que al montar el de datos
  // ya encuentra el mapa creado.
  useEffect(() => {
    if (!contenedor.current) return;
    const creado = crearMapa(contenedor.current);
    mapa.current = creado;
    return () => {
      creado.destruir();
      mapa.current = null;
    };
  }, []);

  useEffect(() => {
    mapa.current?.actualizarMarcadores(marcadores);
  }, [marcadores]);

  return <div ref={contenedor} className={cn(className)} data-testid="mapa" />;
}
