import { describe, expect, it } from "vitest";
import { aplicarNasParedes, type Catalogo, comFaixa, daParede, type DeParede, faixaDe, novoForro, novoRevestimento, quero } from "./acabamentos";

const cat = {
  revestimentos: { ceramica: { tamanhos: [[450, 450], [600, 300]] }, cimento: { tamanhos: [] } },
  forros: { gesso: { rebaixo: 150 } },
} as unknown as Catalogo;
const cer = (extra: Partial<DeParede> = {}) => ({ ...novoRevestimento<DeParede>(cat, "ceramica"), ...extra });

describe("acabamentos", () => {
  it("o tipo novo vem com o tamanho da lista; trocar o tipo mantém a altura na parede", () => {
    expect(novoRevestimento(cat, "ceramica")).toEqual({ tipo: "ceramica", comprimento: quero(450), largura: quero(450) });
    expect(novoRevestimento<DeParede>(cat, "cimento", cer({ parede: "p1", ate: quero(1500), cor: "#112233" }))).toEqual({
      tipo: "cimento", parede: "p1", ate: quero(1500),
    });
  });

  it("rebaixo que ninguém decidiu entra como chute", () => {
    expect(novoForro(cat, "gesso").rebaixo).toMatchObject({ valor: 150, origem: "estimada" });
  });

  it("muda só as paredes escolhidas, mesmo quando havia um geral", () => {
    const geral = [cer()];
    const sem = aplicarNasParedes(geral, ["p1", "p2", "p3"], ["p2"], () => null)!;
    expect(sem.map((r) => r.parede)).toEqual(["p1", "p3"]);
    expect(daParede(sem, "p2")).toBeNull();
    expect(aplicarNasParedes(sem, ["p1", "p2", "p3"], ["p1", "p3"], () => null)).toBeNull();
  });

  it("alturas prontas", () => {
    const r = cer({ de: quero(100), ate: quero(700) });
    expect(faixaDe(r)).toBe("outra");
    for (const f of ["toda", "meia", "faixa"] as const) expect(faixaDe(comFaixa(r, f))).toBe(f);
  });
});
