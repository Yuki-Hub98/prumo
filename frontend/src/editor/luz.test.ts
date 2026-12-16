import { describe, expect, it } from "vitest";
import { encaixarLuz, lugarLivre, meio } from "./luz";

const sala = [[75, 75], [4075, 75], [4075, 3075], [75, 3075]]; // prettier-ignore
const emL = [[0, 0], [4000, 0], [4000, 1000], [1000, 1000], [1000, 4000], [0, 4000]]; // prettier-ignore

describe("luz no teto", () => {
  it("entra no meio do cômodo; em L, no ponto do rótulo", () => {
    expect(meio(sala, [0, 0])).toEqual([2075, 1575]);
    expect(meio(emL, [500, 500])).toEqual([500, 500]);
  });

  it("a segunda não cai em cima da primeira", () => {
    expect(lugarLivre(sala, [0, 0], [[2075, 1575]])).toEqual([2675, 1575]);
    expect(lugarLivre(sala, [0, 0], [[2075, 1575], [2675, 1575]])).toEqual([1475, 1575]); // prettier-ignore
  });

  it("arrastando anda de 1 em 1 cm a partir da parede, gruda no meio e não sai do cômodo", () => {
    expect(encaixarLuz([1003, 998], sala)).toEqual([1005, 995]);
    expect(encaixarLuz([2100, 998], sala)).toEqual([2075, 995]);
    expect(encaixarLuz([5000, 998], sala)).toBeNull();
  });
});
