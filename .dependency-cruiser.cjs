/** Límites entre partes. Se corre con `npm run limites`. */
const NO_ES_LAB = "^apps/web/lab/";

/** Módulos nativos de Node y paquetes que dan red o interfaz: prohibidos en packages/core. */
const RED_O_INTERFAZ_NATIVOS =
  "^(node:)?(http|https|http2|net|tls|dgram|dns|child_process|worker_threads)$";
const RED_O_INTERFAZ_NPM =
  "(^|/)node_modules/(react|react-dom|leaflet|axios|node-fetch|undici|ws|got|ky)(/|$)";

module.exports = {
  forbidden: [
    {
      name: "producto-no-importa-lab",
      comment: "El producto (apps/web fuera de lab/) nunca importa código del laboratorio.",
      severity: "error",
      from: { path: "^apps/web/", pathNot: NO_ES_LAB },
      to: { path: NO_ES_LAB },
    },
    {
      name: "app-y-servicios-no-importan-red",
      comment: "La app consume y red/ produce: apps/, packages/ y services/ no importan de red/.",
      severity: "error",
      from: { path: "^(apps|packages|services)/" },
      to: { path: "^red/" },
    },
    {
      name: "core-sin-red-nativa",
      comment: "packages/core no hace red (http, net, etc.).",
      severity: "error",
      from: { path: "^packages/core/" },
      to: { dependencyTypes: ["core"], path: RED_O_INTERFAZ_NATIVOS },
    },
    {
      name: "core-sin-interfaz-ni-red-npm",
      comment: "packages/core no importa interfaz (React, Leaflet) ni clientes de red.",
      severity: "error",
      from: { path: "^packages/core/" },
      to: { path: RED_O_INTERFAZ_NPM },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    exclude: { path: "(^|/)(node_modules|dist|test-results|playwright-report)/" },
    tsPreCompilationDeps: true,
    moduleSystems: ["es6", "cjs"],
  },
};
