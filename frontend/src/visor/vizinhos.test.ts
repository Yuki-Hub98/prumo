import { describe, expect, it } from "vitest";
import type { Cena3D } from "./montarCena";
import { juntarVizinhos } from "./vizinhos";

const p = (nome: string, extras = {}) => ({ nome, extras, material: "x", contorno: [], z0: 0, z1: 1 });
const cena = (nomes: ReturnType<typeof p>[], materiais = {}, acoes: string[] = []) =>
  ({ versao: 1, prismas: nomes, caixas: [], malhas: [], materiais, acoes: acoes.map((id) => ({ id })) }) as unknown as Cena3D;

describe("vizinhos do cômodo", () => {
  const sala = cena([p("piso"), p("parede-ab-0", { parede: "ab" }), p("sofa-base", { movel: "sofa" })], { x: 1 }, ["porta"]);
  const pav = cena(
    [p("piso-sala"), p("piso-cozinha"), p("parede-ab-0", { parede: "ab" }), p("verga-ab", { parede: "ab" }),
     p("sofa-base-sala", { movel: "sofa" }), p("pia-cozinha", { movel: "pia" })],
    { x: 2, y: 3 },
    ["porta", "pia"],
  );
  const junta = juntarVizinhos("sala", sala, pav);

  it("nada do próprio cômodo entra duas vezes", () => {
    expect(junta.prismas.map((x) => x.nome)).toEqual(["piso", "parede-ab-0", "sofa-base", "piso-cozinha", "pia-cozinha"]);
    expect(junta.acoes?.map((a) => a.id)).toEqual(["porta", "pia"]);
  });
  it("o que é de fora vem marcado e as cores do cômodo ficam", () => {
    expect(junta.prismas.filter((x) => x.extras?.vizinho).map((x) => x.nome)).toEqual(["piso-cozinha", "pia-cozinha"]);
    expect(junta.materiais).toEqual({ x: 1, y: 3 });
  });
});
