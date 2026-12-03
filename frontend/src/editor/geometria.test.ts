import { describe, expect, it } from "vitest";
import { alinharOutraPonta, direcaoSeta, moverCantoNasParedes, encaixar, paraId, passoTeclado, proximoId, vertices } from "./geometria";

describe("editor", () => {
  const cantos = vertices([
    [[0, 0], [4000, 0]],
    [[4000, 0], [4000, 3000]],
  ]);

  it("acha os cantos únicos", () => {
    expect(cantos).toEqual([[0, 0], [4000, 0], [4000, 3000]]);
  });

  it("gruda no canto, arredonda na grade e alinha reto", () => {
    expect(encaixar([3920, 60], cantos)).toEqual([4000, 0]);
    expect(encaixar([1234, 5678], cantos)).toEqual([1230, 5680]);
    expect(encaixar([2003, 104], cantos, [0, 0])).toEqual([2000, 0]); // quase horizontal
    expect(encaixar([60, 2504], cantos, [0, 0])).toEqual([0, 2500]); // quase vertical
    expect(encaixar([1500, 900], cantos, [0, 0])).toEqual([1500, 900]); // diagonal fica
    expect(encaixar([3990, 10], cantos, null, [4000, 0])).toEqual([3990, 10]); // ignora o próprio
  });

  it("gera ids", () => {
    expect(proximoId("p", ["p1", "p2", "p4"])).toBe("p3");
    expect(paraId("Área de Serviço 2")).toBe("area-de-servico-2");
  });
});

describe("alinharOutraPonta", () => {
  const paredes = [
    { id: "h", eixo: [[0, 0], [3000, 0]] },
    { id: "v", eixo: [[3000, 0], [3000, 2000]] },
    { id: "diag", eixo: [[0, 0], [-1000, 1000]] },
  ];

  it("parede reta que ficou torta: a outra ponta vai para a linha do canto movido", () => {
    const r = alinharOutraPonta(paredes, [3000, 0], [3200, 50]);
    expect(r.map((x) => [x.parede, x.de, x.para])).toEqual([
      ["h", [0, 0], [0, 50]],
      ["v", [3000, 2000], [3200, 2000]],
    ]);
    expect(r[0].graus).toBeGreaterThan(0);
  });

  it("continua reta ou já era torta: nada a perguntar", () => {
    expect(alinharOutraPonta(paredes, [3000, 0], [3400, 0]).map((x) => x.parede)).toEqual(["v"]);
    expect(alinharOutraPonta(paredes, [0, 0], [0, 30]).map((x) => x.parede)).toEqual(["h"]);
  });

  it("torta demais é de propósito (diagonal)", () => {
    expect(alinharOutraPonta(paredes, [3000, 0], [3000, 1500])).toEqual([]);
  });

  it("em cascata: ajustar uma ponta pode entortar a parede seguinte", () => {
    const casa = [...paredes, { id: "v2", eixo: [[0, 0], [0, 2000]] }];
    const depois = moverCantoNasParedes(casa, [3000, 0], [3000, 50]);
    expect(depois.find((p) => p.id === "v")!.eixo).toEqual([[3000, 50], [3000, 2000]]);
    const [h] = alinharOutraPonta(casa, [3000, 0], [3000, 50]);
    expect(h).toMatchObject({ parede: "h", de: [0, 0], para: [0, 50] });
    // levar a ponta (0,0) para (0,50) mexe a v2 sem entortar (continua vertical)
    expect(alinharOutraPonta(depois, h.de, h.para)).toEqual([]);
  });
});

describe("teclado", () => {
  it("passo e direção", () => {
    expect(passoTeclado({ shiftKey: false, altKey: false })).toBe(10);
    expect(passoTeclado({ shiftKey: true, altKey: false })).toBe(100);
    expect(passoTeclado({ shiftKey: false, altKey: true })).toBe(1);
    expect(direcaoSeta("ArrowUp")).toEqual([0, 1]);
    expect(direcaoSeta("a")).toBeNull();
  });
});
