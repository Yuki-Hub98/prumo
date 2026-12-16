import { describe, expect, it } from "vitest";
import { Euler, Vector3 } from "three";
import type { Mapa } from "./andar";
import { comecarOlhando, girarOlhar, rumo } from "./olhar";

describe("olhar em volta", () => {
  it("a frente na planta é a mesma da câmera", () => {
    for (const giro of [0, 0.7, 2, -1.3]) {
      const v = new Vector3(0, 0, -1).applyEuler(new Euler(0, giro, 0, "YXZ"));
      const [x, y] = rumo(giro);
      expect(v.x).toBeCloseTo(x);
      expect(-v.z).toBeCloseTo(y); // z do three = −y da planta
    }
  });
  it("dá a volta inteira, mas não vira de cabeça para baixo", () => {
    expect(girarOlhar({ giro: 6, altura: 0 }, 3, 0).giro).toBe(9);
    expect(girarOlhar({ giro: 0, altura: 0 }, 0, 9).altura).toBeLessThan(Math.PI / 2);
    expect(girarOlhar({ giro: 0, altura: 0 }, 0, -9).altura).toBeGreaterThan(-Math.PI / 2);
  });
  it("começa olhando para o lado comprido", () => {
    const piso: [number, number][] = [[0, 0], [6000, 0], [6000, 2000], [0, 2000]];
    const m = { pisos: new Map([["", piso]]) } as unknown as Mapa;
    expect(Math.abs(rumo(comecarOlhando(m, null, [2000, 1000]).giro)[0])).toBeGreaterThan(0.9);
  });
});
