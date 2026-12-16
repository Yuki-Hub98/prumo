import { describe, expect, it } from "vitest";
import { medir, type ModoComprimento, pontaDigitada } from "./comprimento";

const vazio: ModoComprimento = { dentro: true, espessura: 150, paredes: [], cantos: [] };

describe("comprimento digitado", () => {
  it("por dentro soma meia parede de cada ponta", () => {
    expect(pontaDigitada([0, 0], [900, 0], 3500, vazio)).toEqual([3650, 0]);
    expect(medir([0, 0], [3650, 0], vazio)).toBe(3500);
  });

  it("de meio a meio não soma nada", () => {
    expect(pontaDigitada([0, 0], [0, -50], 3500, { ...vazio, dentro: false })).toEqual([0, -3500]);
  });

  it("mouse quase reto sai reto; diagonal de propósito fica", () => {
    expect(pontaDigitada([0, 0], [1000, 200], 1000, { ...vazio, dentro: false })).toEqual([1000, 0]);
    expect(pontaDigitada([0, 0], [300, 400], 1000, { ...vazio, dentro: false })).toEqual([600, 800]);
  });

  it("divisória fina entre paredes grossas desconta as grossas", () => {
    const paredes = [
      { eixo: [[0, 0], [2000, 0]], espessura: 200 },
      { eixo: [[0, 3000], [2000, 3000]], espessura: 200 },
    ]; // prettier-ignore
    const m: ModoComprimento = { dentro: true, espessura: 100, paredes, cantos: [[0, 0], [0, 3000]] };
    expect(medir([0, 0], [0, 3000], m)).toBe(2800);
    expect(pontaDigitada([0, 0], [0, 500], 2800, m)).toEqual([0, 3000]);
  });

  it("sem direção ou sem tamanho não há ponta", () => {
    expect(pontaDigitada([5, 5], [5, 5], 1000, vazio)).toBeNull();
    expect(pontaDigitada([0, 0], [10, 0], 0, vazio)).toBeNull();
  });
});
