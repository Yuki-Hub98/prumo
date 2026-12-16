import { describe, expect, it } from "vitest";
import { ajustarModulo, codigoDoNome, modulosDaConta, type Pacote } from "./conta";

const planos: Pacote[] = [{ codigo: "gratis", nome: "Grátis", descricao: "", itens: ["essencial"] }];
const conta = { plano: "gratis", liberados: [] as string[], bloqueados: [] as string[] };

describe("módulos de uma conta", () => {
  it("soma os liberados e tira os bloqueados", () => {
    expect(modulosDaConta({ ...conta, liberados: ["ia"] }, planos)).toEqual(["essencial", "ia"]);
    expect(modulosDaConta({ ...conta, bloqueados: ["essencial"] }, planos)).toEqual([]);
  });
  it("guarda só o que foge do plano", () => {
    expect(ajustarModulo(conta, planos, "ia", true)).toEqual({ liberados: ["ia"], bloqueados: [] });
    expect(ajustarModulo({ ...conta, liberados: ["ia"] }, planos, "ia", false)).toEqual({ liberados: [], bloqueados: [] });
    expect(ajustarModulo(conta, planos, "essencial", false)).toEqual({ liberados: [], bloqueados: ["essencial"] });
    expect(ajustarModulo({ ...conta, bloqueados: ["essencial"] }, planos, "essencial", true)).toEqual({ liberados: [], bloqueados: [] });
  });
});

it("código a partir do nome", () => {
  expect(codigoDoNome("  Plano Obra & Construção 2 ")).toBe("plano-obra-construcao-2");
});
