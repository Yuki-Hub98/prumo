import { BoxGeometry, Group, Mesh, MeshStandardMaterial, Quaternion, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { type Acao, alternar, Animador, convite, ligada, mover, todas } from "./acoes";

const acao = (x: Partial<Acao>): Acao => ({ id: "a", rotulo: "Porta", tipo: "abrir", aberta: false, ...x }) as Acao;
const porta = acao({ movimentos: [{ pivo: [0, 0, 0], eixo: [0, 0, 1], angulo: 90, vetor: [0, 0, 0] }] });

function cena(a: Acao): { scene: Group; peca: Mesh } {
  const peca = new Mesh(new BoxGeometry(), new MeshStandardMaterial());
  peca.position.set(1, 0, 0);
  peca.userData = { acao: a.id, mov: "0" };
  const scene = new Group();
  scene.add(peca);
  return { scene, peca };
}

describe("ações do 3D", () => {
  it("gira anti-horário na planta: +x vai para +y (−z no three)", () => {
    const base = { p: new Vector3(1, 0, 0), r: new Quaternion() };
    const { p } = mover(porta.movimentos![0], 1, base);
    expect(p.x).toBeCloseTo(0);
    expect(p.z).toBeCloseTo(-1);
  });

  it("abre aos poucos, para no fim e fecha de volta no lugar", () => {
    const { scene, peca } = cena(porta);
    const an = new Animador(scene, [porta]);
    an.andar({ a: true }, 0.2);
    expect(peca.position.x).toBeGreaterThan(0);
    expect(peca.position.x).toBeLessThan(1);
    an.andar({ a: true }, 5);
    expect(peca.position.z).toBeCloseTo(-1);
    an.andar({ a: false }, 5);
    expect(peca.position.x).toBeCloseTo(1);
    expect(peca.position.z).toBeCloseTo(0);
  });

  it("porta desenhada aberta: fechar é que mexe; desfazer volta ao desenho", () => {
    const a = { ...porta, aberta: true };
    const { scene, peca } = cena(a);
    const an = new Animador(scene, [a]);
    an.andar({}, 5);
    expect(peca.position.x).toBeCloseTo(1);
    an.andar({ a: false }, 5, true);
    expect(peca.position.z).toBeCloseTo(-1);
    an.desfazer();
    expect(peca.position.x).toBeCloseTo(1);
  });

  it("luz apaga e volta como era", () => {
    const luz = acao({ tipo: "luz", aberta: true, cor: "#ffffff" });
    const { scene, peca } = cena(luz);
    const mat = peca.material as MeshStandardMaterial;
    mat.emissiveIntensity = 0.8;
    const an = new Animador(scene, [luz]);
    an.andar({ a: false }, 0.1);
    expect(mat.emissiveIntensity).toBeLessThan(0.1);
    an.andar({ a: true }, 0.1);
    expect(mat.emissiveIntensity).toBeCloseTo(0.8);
  });

  it("estado, convite e abrir tudo", () => {
    expect(convite(porta, {})).toBe("Porta: clique para abrir");
    expect(convite(porta, alternar(porta, {}))).toBe("Porta: clique para fechar");
    const luz = acao({ id: "l", tipo: "luz", aberta: true });
    const e = todas([porta, luz], {}, "abrir", true);
    expect(e).toEqual({ a: true });
    expect(ligada(luz, e)).toBe(true);
  });
});
