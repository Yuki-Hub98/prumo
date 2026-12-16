import { describe, expect, it } from "vitest";
import { type Cena3D, montarCena } from "./montarCena";
import { juntarVizinhos } from "./vizinhos";
import { papel } from "./pintar";
import { eixos, MaterialPlaca, type Placa, placaPadrao } from "./placa";
import { Mesh } from "three";

const p: Placa = {
  desenho: "placa", comprimento: 600, largura: 300, junta: 2, cor_junta: "#999999", desloca: 0, mancha: 0.04,
  angulo: 0, origem: [1000, 2000, 0], parede: null,
};

describe("desenho das peças", () => {
  it("no piso, u é o x da planta e v o y (−z no three)", () => {
    const e = eixos(p);
    expect(e.u.toArray()).toEqual([1, 0, -0]);
    expect(e.v.toArray().map((x) => x + 0)).toEqual([0, 0, -1]);
    expect(e.origem.toArray()).toEqual([1, 0, -2]);
  });

  it("na parede, u segue a face e v sobe; em pé, os dois trocam", () => {
    const e = eixos({ ...p, parede: 90 });
    expect(e.u.z).toBeCloseTo(-1);
    expect(e.v.y).toBeCloseTo(1);
    expect(eixos({ ...p, parede: 90, angulo: 90 }).u.y).toBeCloseTo(1);
  });

  it("clonar (a pintura clona cada peça) mantém o desenho", () => {
    const m = new MaterialPlaca({ color: "#aabbcc" }, p).clone();
    expect(m).toBeInstanceOf(MaterialPlaca);
    expect(m.placa).toBe(p);
    expect(m.customProgramCacheKey()).toBe("placa");
  });

  it("piso sem tipo escolhido também ganha desenho; móvel de madeira não", () => {
    expect(placaPadrao({ cor: "#d6d1c8", textura: "porcelanato" } as never)?.comprimento).toBe(600);
    const cena = {
      versao: 1,
      prismas: [{ nome: "piso", contorno: [[0, 0], [1, 0], [1, 1]], z0: -20, z1: 0, material: "piso" }],
      caixas: [{ nome: "x", centro: [0, 0, 0], tamanho: [1, 1, 1], rotacao: 0, material: "movel-x" }],
      materiais: { piso: { cor: "#b0906f", textura: "madeira" }, "movel-x": { cor: "#b0906f", textura: "madeira" } },
    } as unknown as Cena3D;
    const g = montarCena(cena);
    expect((g.getObjectByName("piso") as Mesh).material).toBeInstanceOf(MaterialPlaca);
    expect((g.getObjectByName("x") as Mesh).material).not.toBeInstanceOf(MaterialPlaca);
  });

  it("o forro é o teto que se pinta; a cerâmica não leva a tinta da parede", () => {
    const ctx = { comodo: "sala", pavimento: false, aberturas: {}, moveis: {} };
    expect(papel("forro", "forro", ctx)).toEqual({ tipo: "teto" });
    expect(papel("forro-sala", "forro-sala", { ...ctx, pavimento: true })).toEqual({ tipo: "teto" });
    expect(papel("revestimento-p1-0-0", "revestimento-p1-0", ctx, { parede: "p1" } as never)).toBeNull();
  });

  it("na imersão, a cerâmica do outro lado da parede dividida aparece", () => {
    const peca = (nome: string, extras: Record<string, string>) =>
      ({ nome, contorno: [], z0: 0, z1: 1, material: "m", extras }) as never;
    const cena = (prismas: never[]) => ({ versao: 1, prismas, caixas: [], materiais: {} }) as unknown as Cena3D;
    const junta = juntarVizinhos(
      "sala",
      cena([peca("parede-p1-0", { parede: "p1" }), peca("revestimento-p1-0-0", { parede: "p1", revestimento: "1" })]),
      cena([
        peca("parede-p1-0", { parede: "p1" }),
        peca("revestimento-p1-0-0-sala", { parede: "p1", revestimento: "1" }),
        peca("revestimento-p1-0-0-banho", { parede: "p1", revestimento: "1" }),
      ]),
    );
    expect(junta.prismas.map((x) => x.nome)).toEqual(["parede-p1-0", "revestimento-p1-0-0", "revestimento-p1-0-0-banho"]);
  });
});
