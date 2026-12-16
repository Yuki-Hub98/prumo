import { describe, expect, it } from "vitest";
import { nomeDoArquivo, urlExportar } from "./exportar";

describe("exportar", () => {
  it("endereço da casa toda e de um cômodo", () => {
    expect(urlExportar("casa", "pdf", null, "cm")).toMatch(/\/projetos\/casa\/exportar\/pdf\?unidade=cm$/);
    expect(urlExportar("casa", "medidas", "sala", "mm")).toMatch(/medidas\?unidade=mm&comodo=sala$/);
  });
  it("nome do arquivo vem da API", () => {
    expect(nomeDoArquivo('attachment; filename="casa-v3.json"', "x")).toBe("casa-v3.json");
    expect(nomeDoArquivo(null, "x.json")).toBe("x.json");
  });
});
