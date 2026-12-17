import { describe, expect, it } from "vitest";
import { alturaTotal, area, CASAS, distancia, espaco, laterais, PASSOS, ponta, quadro, tracos } from "./casas";

describe.each(CASAS.map((c) => [c.nome, c] as const))("%s", (_, c) => {
  it("vãos cabem na parede, sem um em cima do outro", () => {
    for (const a of c.andares)
      for (const p of a.paredes) {
        const comp = Math.hypot(p.ate[0] - p.de[0], p.ate[1] - p.de[1]);
        let fim = 0;
        for (const v of p.vaos ?? []) {
          expect(v.d).toBeGreaterThan(fim);
          fim = v.d + v.larg;
          expect(v.piso + v.alt).toBeLessThan(a.alt);
        }
        expect(fim).toBeLessThan(comp);
      }
  });
  it("móveis dentro da casa e abaixo do teto", () => {
    for (const a of c.andares)
      for (const m of a.moveis) {
        expect(Math.abs(m.x) + m.l / 2).toBeLessThanOrEqual(c.l / 2);
        expect(Math.abs(m.z) + m.p / 2).toBeLessThanOrEqual(c.p / 2);
        expect(m.y + m.a).toBeLessThanOrEqual(a.y + a.alt + 0.15);
      }
  });
  it("a câmera entra por uma porta de verdade", () => {
    const frente = c.andares[0].paredes[0];
    const d = c.porta[0] - frente.de[0];
    const v = frente.vaos!.find((x) => x.piso === 0)!;
    expect(d).toBeCloseTo(v.d + v.larg / 2, 1);
  });
  it("o prumo começa e termina o risco nas pontas das paredes", () => {
    const ts = tracos(c);
    expect(ponta(ts, 0)).toEqual(ts[0].de);
    ponta(ts, 1).forEach((v, i) => expect(v).toBeCloseTo(ts[ts.length - 1].ate[i]));
    expect(ts[ts.length - 1].fim).toBeCloseTo(1);
  });
});

it("cada casa começa e termina vazia, e no meio está pronta", () => {
  expect(quadro(0)).toMatchObject({ risco: 0, obra: 0, aberta: 0, luz: 0 });
  expect(quadro(PASSOS.fim)).toMatchObject({ risco: 0, obra: 0, aberta: 0, luz: 0 });
  expect(quadro(PASSOS.abrir)).toMatchObject({ risco: 1, obra: 1, aberta: 0, luz: 1, passo: "Vista por dentro" });
});

it("área soma os andares", () => {
  expect(area(CASAS[1])).toBeCloseTo(7.4 * 6.6 * 2);
  expect(alturaTotal(CASAS[2])).toBe(2.6);
});

it("a casa fica fora do cartão, em tela larga e no celular", () => {
  expect(espaco(1400, 800)).toMatchObject({ larg: 940, dx: -230, dy: -75 });
  expect(espaco(844, 390)).toMatchObject({ larg: 484, dx: -180 }); // celular deitado
  const cel = espaco(390, 800);
  expect(cel.dx).toBe(0);
  expect(cel.dy).toBeLessThan(0);
  expect(distancia(6, cel, 800, 35)).toBeGreaterThan(distancia(6, espaco(1400, 800), 800, 35));
});

it("casas da tela de projetos ficam fora da coluna da lista, ou não aparecem", () => {
  expect(laterais(390, 844)).toBeNull();
  expect(laterais(1024, 768)).toBeNull();
  for (const [l, a] of [[1280, 720], [1366, 768], [1920, 1080], [3440, 1440]]) {
    const { escala, esquerda, direita } = laterais(l, a)!;
    const maior = Math.max(...CASAS.map((c) => Math.hypot(c.l, c.p)));
    expect(direita[0] - (maior * escala) / 2).toBeGreaterThanOrEqual(384 - 1);
    expect(direita[0] + (maior * escala) / 2).toBeLessThanOrEqual(l / 2 + 1);
    expect(esquerda[0]).toBe(-direita[0]);
  }
});
