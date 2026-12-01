import type { Extensiones } from "../src/extensiones";
import { Insignia } from "./insignia/Insignia";

/** Build del laboratorio: el alias `@lab-extensiones` apunta acá. */
export const extensiones: Extensiones = { insignia: Insignia };
