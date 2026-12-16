import { describe, expect, it } from "vitest";
import { caminho, inicioEm, livreEm, montarMapa, passo, type Ponto } from "./andar";
import type { Cena3D } from "./montarCena";

const ret = (x0: number, y0: number, x1: number, y1: number): Ponto[] => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const prisma = (nome: string, contorno: Ponto[], z0: number, z1: number) => ({ nome, contorno, z0, z1, material: "x" });
const movel = (nome: string, c: Ponto, t: Ponto, z = 400, extras = {}) => ({
  nome, centro: [c[0], c[1], z], tamanho: [t[0], t[1], 800], rotacao: 0, material: "x", extras,
});
const cena = (prismas: unknown[], caixas: unknown[] = []) => ({ prismas, caixas, malhas: [], materiais: {} }) as unknown as Cena3D;

const QUARTO = prisma("piso", ret(0, 0, 4000, 3000), -20, 0);

/** Dois cômodos ligados por uma porta de 800 no meio da parede. */
const DOIS = cena(
  [
    prisma("piso-a", ret(0, 0, 3000, 3000), -20, 0),
    prisma("piso-b", ret(3150, 0, 6000, 3000), -20, 0),
    prisma("soleira-p", ret(3000, 1100, 3150, 1900), -20, 0),
    prisma("parede-0", ret(3000, 0, 3150, 1100), 0, 2700),
    prisma("parede-1", ret(3000, 1900, 3150, 3000), 0, 2700),
    prisma("verga", ret(3000, 1100, 3150, 1900), 2100, 2700),
  ],
  [movel("porta", [3075, 1500], [40, 800], 1000, { acao: "abertura/p" })],
);

describe("andar dentro do 3D", () => {
  it("começa no meio do cômodo vazio", () => {
    const [x, y] = inicioEm(montarMapa(cena([QUARTO]))!, null);
    expect(Math.abs(x - 2000)).toBeLessThanOrEqual(50);
    expect(Math.abs(y - 1500)).toBeLessThanOrEqual(50);
  });

  it("com móvel no meio, começa ao lado, num lugar livre", () => {
    const m = montarMapa(cena([QUARTO], [movel("mesa", [2000, 1500], [1000, 800])]))!;
    const p = inicioEm(m, null);
    expect(livreEm(m, p)).toBe(true);
    expect(Math.hypot(p[0] - 2000, p[1] - 1500)).toBeLessThan(900);
  });

  it("não começa preso atrás do móvel", () => {
    // a faixa atrás (y < 1300) é menor que a da frente
    const m = montarMapa(cena([QUARTO], [movel("sofa", [2000, 1500], [4000, 400])]))!;
    expect(inicioEm(m, null)[1]).not.toBe(1500);
    const mm = montarMapa(cena([QUARTO], [movel("sofa", [2000, 1300], [4000, 400])]))!;
    expect(inicioEm(mm, null)[1]).toBeGreaterThan(1500);
  });

  it("tapete e armário aéreo não barram", () => {
    const tapete = { ...movel("tapete", [2000, 1500], [2000, 2000], 5), tamanho: [2000, 2000, 10] };
    const aereo = movel("aereo", [2000, 1500], [2000, 2000], 2100);
    expect(livreEm(montarMapa(cena([QUARTO], [tapete, aereo]))!, [2000, 1500])).toBe(true);
  });

  it("desvia do móvel", () => {
    const m = montarMapa(cena([QUARTO], [movel("mesa", [2000, 1500], [600, 1600])]))!;
    const c = caminho(m, [600, 1500], [3400, 1500]);
    expect(c.length).toBeGreaterThan(1);
    expect(c.every((p) => livreEm(m, p))).toBe(true);
    expect(Math.hypot(c.at(-1)![0] - 3400, c.at(-1)![1] - 1500)).toBeLessThan(50);
  });

  it("passa pela porta para o outro cômodo, não pela parede", () => {
    const m = montarMapa(DOIS)!;
    const c = caminho(m, inicioEm(m, "a"), [4500, 300]);
    expect(c.at(-1)![0]).toBeGreaterThan(4400);
    expect(livreEm(m, [3075, 1500])).toBe(true);
    expect(livreEm(m, [3075, 500])).toBe(false);
  });

  it("no teclado, escorrega na parede e não sai do piso", () => {
    const m = montarMapa(cena([QUARTO, prisma("parede", ret(4000, 0, 4150, 3000), 0, 2700)]))!;
    let p: Ponto = [3000, 1000];
    for (let i = 0; i < 100; i++) p = passo(m, p, [30, 10]);
    expect(p[0]).toBeLessThan(4000);
    expect(p[1]).toBeGreaterThan(1500);
    expect(livreEm(m, p)).toBe(true);
  });
});
