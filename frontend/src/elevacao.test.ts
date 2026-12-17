import { describe, expect, it } from "vitest";
import { enquadrarDesenho, escolher, naUnidade } from "./elevacao";

describe("parede vista de frente", () => {
  it("escreve as alturas na unidade da pessoa", () => {
    expect(naUnidade("h2380 (elev. 1480)", "cm")).toBe("h238 (elev. 148)");
    expect(naUnidade("forro (pé-direito 2700)", "m")).toBe("forro (pé-direito 2,7)");
    expect(naUnidade("forro de gesso a 2600", "cm")).toBe("forro de gesso a 260");
    expect(naUnidade("m1 Cuba h910 (elev. 900)", "cm")).toBe("m1 Cuba h91 (elev. 90)");
    expect(naUnidade("AF h600", "mm")).toBe("AF h600");
  });

  it("não mexe em número do nome", () => {
    expect(naUnidade("TV 55", "cm")).toBe("TV 55");
    expect(naUnidade("Armário 2000", "cm")).toBe("Armário 2000");
  });

  it("enquadra com o y para baixo", () => {
    expect(enquadrarDesenho([[-100, -200], [900, 2800]])).toEqual([-100, -2800, 1000, 3000]);
  });

  it("trocando de cômodo continua no mesmo lado", () => {
    const l = [
      { titulo: "Frente", lado: "frente" },
      { titulo: "Fundo 1", lado: "fundo" },
      { titulo: "Fundo 2", lado: "fundo" },
    ];
    expect(escolher(l, "Fundo 2")?.titulo).toBe("Fundo 2");
    expect(escolher(l, "Fundo")?.titulo).toBe("Fundo 1");
    expect(escolher(l, "Frente 2")?.titulo).toBe("Frente");
    expect(escolher(l, "Direita")).toBeNull();
    expect(escolher(l, null)).toBeNull();
  });
});
