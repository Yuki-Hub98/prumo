import { describe, expect, it } from "vitest";
import { comEspaco, enquadrar, type Vista, zoom, incluir } from "./vista";

describe("enquadramento da planta", () => {
  it("aproxima num cômodo, com folga e o y invertido", () => {
    const sala = [[1000, 2000], [4000, 2000], [4000, 5000], [1000, 5000]];
    expect(enquadrar(sala, 500)).toEqual([500, -5500, 4000, 4000]);
  });

  it("zoom deixa o ponto do mouse parado", () => {
    const v: Vista = [0, 0, 4000, 2000];
    const n = zoom(v, [1000, 500], 0.5);
    expect(n).toEqual([500, 250, 2000, 1000]);
    expect((1000 - n[0]) / n[2]).toBeCloseTo(1000 / 4000);
  });

  it("zoom tem limite dos dois lados", () => {
    let v: Vista = [0, 0, 4000, 3000];
    for (let i = 0; i < 50; i++) v = zoom(v, [0, 0], 0.8);
    expect(Math.min(v[2], v[3])).toBeGreaterThanOrEqual(799);
    for (let i = 0; i < 80; i++) v = zoom(v, [0, 0], 1.25);
    expect(Math.max(v[2], v[3])).toBeLessThanOrEqual(60001);
  });

  it("desenhar: abre espaço em volta do centro, e não encolhe planta grande", () => {
    expect(comEspaco([0, 0, 1000, 1000])).toEqual([-4000, -3000, 9000, 7000]);
    expect(comEspaco([0, 0, 20000, 15000])).toEqual([0, 0, 20000, 15000]);
  });
});

describe("incluir", () => {
  it("abre só o lado que falta; com o ponto já folgado, não mexe", () => {
    expect(incluir([0, 0, 9000, 7000], [4000, 6500])).toEqual([0, 0, 9000, 8000]);
    expect(incluir([0, 0, 9000, 7000], [4000, 3000])).toEqual([0, 0, 9000, 7000]);
  });
});
