// Reporte de funciones del laboratorio (apps/web/lab/<funcion>/lab.json).
// Solo informa: nunca hace fallar la CI. Formato documentado en apps/web/lab/README.md.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const ESTADOS = ["en prueba", "graduar", "borrar"];
export const DIAS_SIN_DECISION = 42; // 6 semanas
const MS_DIA = 24 * 60 * 60 * 1000;

/**
 * @param {string} dirLab carpeta apps/web/lab
 * @param {Date} hoy
 * @returns {{ funciones: Array<{nombre: string, creada: string, estado: string, dias: number, vencida: boolean}>, problemas: string[] }}
 */
export function reporteLab(dirLab, hoy = new Date()) {
  const funciones = [];
  const problemas = [];
  if (!existsSync(dirLab)) return { funciones, problemas };

  for (const entrada of readdirSync(dirLab, { withFileTypes: true })) {
    if (!entrada.isDirectory()) continue;
    const nombre = entrada.name;
    const ruta = join(dirLab, nombre, "lab.json");
    if (!existsSync(ruta)) {
      problemas.push(`${nombre}: falta lab.json`);
      continue;
    }
    let datos;
    try {
      datos = JSON.parse(readFileSync(ruta, "utf8"));
    } catch {
      problemas.push(`${nombre}: lab.json no es JSON válido`);
      continue;
    }
    const creada = datos?.creada;
    const fecha = typeof creada === "string" && /^\d{4}-\d{2}-\d{2}$/.test(creada) ? new Date(`${creada}T00:00:00Z`) : null;
    if (!fecha || Number.isNaN(fecha.getTime())) {
      problemas.push(`${nombre}: "creada" debe ser una fecha AAAA-MM-DD`);
      continue;
    }
    if (!ESTADOS.includes(datos.estado)) {
      problemas.push(`${nombre}: "estado" debe ser uno de ${ESTADOS.map((e) => `"${e}"`).join(", ")}`);
      continue;
    }
    const dias = Math.floor((hoy.getTime() - fecha.getTime()) / MS_DIA);
    funciones.push({ nombre, creada, estado: datos.estado, dias, vencida: dias > DIAS_SIN_DECISION });
  }
  funciones.sort((a, b) => a.nombre.localeCompare(b.nombre));
  return { funciones, problemas };
}

function imprimir({ funciones, problemas }) {
  const enCI = process.env["GITHUB_ACTIONS"] === "true";
  if (funciones.length === 0 && problemas.length === 0) {
    console.log("Laboratorio: sin funciones en apps/web/lab.");
    return;
  }
  console.log("Funciones del laboratorio:");
  for (const f of funciones) {
    console.log(`- ${f.nombre}: ${f.estado}, creada ${f.creada} (${f.dias} días)`);
  }
  for (const f of funciones.filter((x) => x.vencida)) {
    const que =
      f.estado === "en prueba"
        ? "lleva más de 6 semanas sin decisión: graduar o borrar"
        : `pasó más de 6 semanas y sigue en lab/ con estado "${f.estado}": ejecutar la decisión`;
    const texto = `Laboratorio: ${f.nombre} ${que}.`;
    console.log(enCI ? `::warning::${texto}` : `AVISO ${texto}`);
  }
  for (const p of problemas) {
    console.log(enCI ? `::warning::Laboratorio: ${p}` : `PROBLEMA ${p}`);
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  imprimir(reporteLab(resolve(process.argv[2] ?? "apps/web/lab")));
}
