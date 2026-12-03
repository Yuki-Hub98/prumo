import { describe, expect, it } from "vitest";
import {
  fechaContorno,
  folhasAuto,
  furoNoCentro,
  furoParaRetangulo,
  girar90,
  grudarNoEixo,
  lajeComContorno,
  lugarDoPilar,
  novaEscada,
  novaLaje,
  novaViga,
  novoEnvidracamento,
  nomeElemento,
  paredeToda,
  novoPilar,
  ordenar,
  resumoEscada,
  retanguloParaFuro,
  vigaEntre,
} from "./estruturas";

describe("estruturas", () => {
  it("novos elementos com chute e obs dizendo de onde veio", () => {
    const p = novoPilar("pilar-1", [1234.4, 99.6]);
    expect(p.centro).toEqual([1234, 100]);
    expect(p.largura).toMatchObject({ valor: 200, origem: "estimada" });
    expect(p.largura.obs).toContain("estimada");
    const v = novaViga("viga-1", { eixo: [[0, 0], [3000, 0]], espessura: 150 });
    expect([v.inicio, v.fim, v.largura.valor, v.altura.valor]).toEqual([[0, 0], [3000, 0], 150, 300]);
    expect(novaLaje("laje-1")).toMatchObject({ tipo: "laje", espessura: { valor: 120, origem: "estimada" } });
  });

  it("furo ↔ retângulo", () => {
    const furo = furoNoCentro([2000, 3000]);
    expect(furo).toEqual([[1500, 1750], [2500, 1750], [2500, 4250], [1500, 4250]]);
    const r = furoParaRetangulo(furo);
    expect(r).toEqual({ x: 1500, y: 1750, largura: 1000, comprimento: 2500 });
    expect(retanguloParaFuro({ ...r, largura: 1200 })[1]).toEqual([2700, 1750]);
  });

  it("ordem da aba: lajes, vigas, pilares", () => {
    const itens = [{ tipo: "pilar", id: "b" }, { tipo: "laje", id: "z" }, { tipo: "viga", id: "a" }, { tipo: "pilar", id: "a" }];
    expect(ordenar(itens).map((i) => `${i.tipo}:${i.id}`)).toEqual(["laje:z", "viga:a", "pilar:a", "pilar:b"]);
  });
});

describe("escadas", () => {
  it("nova escada na grade, subindo para +x, com largura chutada", () => {
    const e = novaEscada("escada-1", [1234, 567], "U");
    expect(e).toMatchObject({ forma: "U", inicio: [1230, 570], direcao: 0, largura: { valor: 900, origem: "estimada" } });
    expect([girar90(0), girar90(270), girar90(undefined)]).toEqual([90, 0, 90]);
  });

  it("resumo da conta", () => {
    const c = { espelhos: 16, espelho: 176.2, piso: 280, blondel: 632.4, desnivel: 2820, lances: [7, 7], degraus: [], caminho: [], giro: null };
    const cm = (mm: number) => `${(mm / 10).toFixed(1)} cm`;
    expect(resumoEscada(c, cm)).toEqual([
      "16 espelhos de 17.6 cm para vencer 282.0 cm",
      "piso de 28.0 cm · 2 × espelho + piso = 63.2 cm",
      "7 degraus + patamar + 7 degraus",
    ]);
  });
});

describe("estruturas pela planta", () => {
  const paredes = [
    { eixo: [[0, 0], [4000, 0]], espessura: 150 },
    { eixo: [[4000, 0], [4000, 3000]], espessura: 200 },
  ];

  it("ponto gruda no eixo da parede perto, na grade", () => {
    expect(grudarNoEixo([1234, 80], paredes)).toEqual([1230, 0]);
    expect(grudarNoEixo([3900, 1500], paredes)).toEqual([4000, 1500]);
    expect(grudarNoEixo([2000, 1500], paredes)).toEqual([2000, 1500]);
  });

  it("viga sobre a parede fica da largura dela; solta, 15 cm", () => {
    expect(vigaEntre("viga-1", [4000, 0], [4000, 3000], paredes).largura.valor).toBe(200);
    const solta = vigaEntre("viga-2", [0, 1500], [4000, 1500], paredes);
    expect([solta.inicio, solta.fim, solta.largura.valor, solta.largura.origem]).toEqual([[0, 1500], [4000, 1500], 150, "estimada"]);
  });

  it("laje com contorno e fechamento no 1º ponto", () => {
    const pts: [number, number][] = [[0, 0], [4000, 0], [4000, 3000]];
    expect(fechaContorno(pts, [80, 60])).toBe(true);
    expect(fechaContorno(pts.slice(0, 2), [0, 0])).toBe(false);
    expect(lajeComContorno("laje-2", pts)).toMatchObject({ tipo: "laje", contorno: pts, espessura: { origem: "estimada" } });
  });

  it("pilar nasce no canto livre do cômodo, não no centro", () => {
    const poligono = [[75, 75], [3925, 75], [3925, 2900], [75, 2900]];
    const cantos: [number, number][] = [[0, 0], [4000, 0], [4000, 3000], [0, 3000]];
    expect(lugarDoPilar(poligono, cantos, [], [2000, 1500])).toEqual([0, 0]);
    expect(lugarDoPilar(poligono, cantos, [[0, 0]], [2000, 1500])).toEqual([4000, 0]);
    expect(lugarDoPilar(poligono, cantos, cantos, [2000, 1500])).toEqual([2600, 1500]);
  });
});

describe("envidraçamento", () => {
  const parede = { id: "frente", eixo: [[0, 0], [8650, 0]] as number[][], espessura: 150 };

  it("nasce ocupando a parede inteira de face a face, com guarda-corpo de vidro", () => {
    const e = novoEnvidracamento("envidracamento-1", parede);
    expect(e).toMatchObject({ tipo: "envidracamento", parede: "frente", guarda_corpo: "vidro", recolhe: "inicio" });
    expect(e.distancia_inicio.valor).toBe(75);
    expect(e.largura.valor).toBe(8500);
    expect(e.largura.origem).toBe("estimada");
  });

  it("parede toda numa parede inclinada usa o comprimento do eixo", () => {
    const t = paredeToda({ eixo: [[0, 0], [3000, 4000]], espessura: 100 });
    expect(t.distancia_inicio.valor).toBe(50);
    expect(t.largura.valor).toBe(4900);
  });

  it("sacada de vidro: aberta em cima, com outro nome na lista", () => {
    const e = novoEnvidracamento("sacada-1", parede, "aberto");
    expect(e).toMatchObject({ em_cima: "aberto", guarda_corpo: "vidro", largura: { valor: 8500 } });
    expect(nomeElemento(e)).toBe("Sacada de vidro");
    expect(nomeElemento(novoEnvidracamento("envidracamento-1", parede))).toBe("Envidraçamento");
  });

  it("folhas automáticas de ~70 cm", () => {
    expect(folhasAuto(8500)).toBe(12);
    expect(folhasAuto(300)).toBe(1);
  });

  it("fica depois das escadas na lista", () => {
    const itens = [
      { tipo: "pilar", id: "a" },
      { tipo: "envidracamento", id: "b" },
      { tipo: "escada", id: "c" },
    ];
    expect(ordenar(itens).map((x) => x.tipo)).toEqual(["escada", "envidracamento", "pilar"]);
  });
});
