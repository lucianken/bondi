import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { chequearClaudeMd, TOPE_BYTES } from "./chequeo-claude-md.mjs";

function archivoDe(bytes) {
  const ruta = join(mkdtempSync(join(tmpdir(), "claude-md-")), "CLAUDE.md");
  writeFileSync(ruta, "a".repeat(bytes));
  return ruta;
}

describe("chequearClaudeMd", () => {
  it("acepta un archivo justo en el tope", () => {
    expect(chequearClaudeMd(archivoDe(TOPE_BYTES)).ok).toBe(true);
  });

  it("rechaza un archivo que pasa el tope por un byte", () => {
    expect(chequearClaudeMd(archivoDe(TOPE_BYTES + 1)).ok).toBe(false);
  });

  it("rechaza un archivo inexistente", () => {
    expect(chequearClaudeMd(join(tmpdir(), "no-existe-xyz", "CLAUDE.md")).ok).toBe(false);
  });
});
