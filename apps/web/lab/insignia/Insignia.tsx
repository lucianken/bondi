/** Marca visible del build del laboratorio. Reemplazable cuando F3.8 traiga las funciones reales. */
export function Insignia() {
  return (
    <span data-testid="insignia-laboratorio" className="rounded bg-amber-500 px-2 py-0.5 text-xs font-semibold">
      LABORATORIO
    </span>
  );
}
