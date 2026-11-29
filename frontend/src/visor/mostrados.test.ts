import { describe, expect, it } from "vitest";
import { BoxGeometry, Group, Mesh, Raycaster, Vector3 } from "three";
import { acimaDoMostrado, caixasMostradas, mostrar } from "./mostrados";

/** Dois andares de 1 × 1 m: o térreo de 0 a 3 m, o de cima de 3 a 6 m. */
function casa() {
  const g = new Group();
  const peca = (nome: string, pav: string, y: number) => {
    const m = new Mesh(new BoxGeometry(1, 3, 1));
    m.name = nome;
    m.position.set(0, y, 0);
    m.userData.pavimento = pav;
    g.add(m);
    return m;
  };
  const r = { g, terreo: peca("piso-terreo", "terreo", 1.5), cima: peca("piso-cima", "cima", 4.5) };
  g.updateMatrixWorld(true);
  return r;
}

describe("andares mostrados no 3D", () => {
  const andares = ["terreo", "cima"];

  it("só esconde o que é de andar acima do escolhido", () => {
    const { terreo, cima } = casa();
    expect(acimaDoMostrado(cima, andares, "terreo")).toBe(true);
    expect(acimaDoMostrado(terreo, andares, "terreo")).toBe(false);
    expect(acimaDoMostrado(cima, andares, null)).toBe(false);
  });

  it("enquadra só os andares mostrados", () => {
    const { g } = casa();
    expect(caixasMostradas(g, andares, null)[0].max[1]).toBeCloseTo(6);
    const [todo, piso] = caixasMostradas(g, andares, "terreo");
    expect(todo.max[1]).toBeCloseTo(3);
    expect(piso.max[1]).toBeCloseTo(3);
  });

  it("andar escondido não pega o clique", () => {
    const { g, terreo, cima } = casa();
    const raio = new Raycaster(new Vector3(0, 10, 0), new Vector3(0, -1, 0));
    expect(raio.intersectObject(g, true)[0].object).toBe(cima);
    mostrar(cima, false);
    expect(raio.intersectObject(g, true)[0].object).toBe(terreo);
    mostrar(cima, true);
    expect(raio.intersectObject(g, true)[0].object).toBe(cima);
  });
});
