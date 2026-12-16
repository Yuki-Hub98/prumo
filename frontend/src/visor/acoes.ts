/** O que se mexe e liga no 3D: portas, gavetas, sofá-cama, ventilador, luzes, telas.
 *
 * A cena traz as ações (``cena.acoes``): onde fica a dobradiça, para onde a gaveta corre. Cada
 * peça marcada com ``extras.acao`` e ``extras.mov`` é levada daqui, sem tocar nas outras. O
 * desenho parado é o ponto de partida: numa porta de cômodo ele já é a porta aberta.
 */

import { Color, Mesh, MeshStandardMaterial, type Object3D, Quaternion, Vector3 } from "three";
import type { Esquemas } from "../api/cliente";
import { paraThree } from "./montarCena";

export type Acao = Esquemas["Acao3D"];
/** Ação → aberta/ligada. Fora do mapa, vale como veio no desenho (``acao.aberta``). */
export type Estados = Readonly<Record<string, boolean>>;

/** O modo do visor: interagir (por fora) e imersão (dentro do cômodo; nela também se clica em
 * tudo). Noite e o que está aberto valem para os dois. */
export type Modo = { interagir: boolean; imersao: boolean; noite: boolean; estados: Estados };
export const MODO_PARADO: Modo = { interagir: false, imersao: false, noite: false, estados: {} };

/** Sai da imersão: volta a ser como antes dela; sem o Interagir, tudo como no desenho. */
export const sairDaImersao = (m: Modo): Modo => (m.interagir ? { ...m, imersao: false } : MODO_PARADO);

/** Segundos para abrir ou fechar. */
export const DURACAO = 0.7;
/** Voltas por segundo do ventilador ligado. */
const VOLTAS = 1.6;

export const ligada = (a: Acao, e: Estados): boolean => e[a.id] ?? a.aberta ?? false;

export const alternar = (a: Acao, e: Estados): Estados => ({ ...e, [a.id]: !ligada(a, e) });

/** Abre (ou fecha) tudo o que abre; ``luz``: só as luzes. */
export function todas(acoes: Acao[], e: Estados, tipo: "abrir" | "luz", valor: boolean): Estados {
  return { ...e, ...Object.fromEntries(acoes.filter((a) => a.tipo === tipo).map((a) => [a.id, valor])) };
}

const VERBOS: Record<Acao["tipo"], [string, string]> = {
  abrir: ["abrir", "fechar"],
  luz: ["acender", "apagar"],
  fogo: ["acender", "apagar"],
  tela: ["ligar", "desligar"],
  agua: ["abrir a água", "fechar a água"],
  girar: ["ligar", "desligar"],
};

/** "Porta da geladeira: clique para abrir". */
export function convite(a: Acao, e: Estados): string {
  return `${a.rotulo}: clique para ${VERBOS[a.tipo][ligada(a, e) ? 1 : 0]}`;
}

/** Arranque e parada suaves. */
export const suave = (t: number): number => t * t * (3 - 2 * t);

/** Posição e giro da peça com ``q`` do movimento feito (0 = como no desenho, 1 = do outro lado). */
export function mover(
  m: Acao["movimentos"] extends (infer T)[] | undefined ? T : never,
  q: number,
  base: { p: Vector3; r: Quaternion },
): { p: Vector3; r: Quaternion } {
  // a troca de eixos (planta → three) é uma rotação: o sentido do giro se mantém
  const giro = new Quaternion().setFromAxisAngle(
    new Vector3(...paraThree(...(m.eixo as [number, number, number]))).normalize(),
    (m.angulo * q * Math.PI) / 180,
  );
  const pivo = new Vector3(...paraThree(...(m.pivo as [number, number, number])));
  const passo = new Vector3(...paraThree(...(m.vetor as [number, number, number]))).multiplyScalar(q);
  return {
    p: base.p.clone().sub(pivo).applyQuaternion(giro).add(pivo).add(passo),
    r: giro.multiply(base.r),
  };
}

type Peca = { o: Mesh; p: Vector3; r: Quaternion; mov: number };
type Brilho = { cor: Color; forca: number };

/** Leva as peças de cada ação até o estado pedido, quadro a quadro. */
export class Animador {
  private readonly pecas = new Map<string, Peca[]>();
  /** Quanto do movimento já foi feito (0 = desenho parado). */
  private readonly feito = new Map<string, number>();

  constructor(
    scene: Object3D,
    private readonly acoes: Acao[],
  ) {
    scene.traverse((o) => {
      const id = o.userData.acao as string | undefined;
      if (!(o instanceof Mesh) || !id) return;
      const lista = this.pecas.get(id) ?? [];
      lista.push({ o, p: o.position.clone(), r: o.quaternion.clone(), mov: Number(o.userData.mov ?? 0) });
      this.pecas.set(id, lista);
    });
  }

  /** Anda ``dt`` segundos na direção de ``e``. ``ja``: vai direto (a cena foi remontada). */
  andar(e: Estados, dt: number, ja = false): void {
    for (const a of this.acoes) {
      const pecas = this.pecas.get(a.id);
      if (!pecas) continue;
      const on = ligada(a, e);
      if (a.tipo === "abrir") {
        const alvo = on === (a.aberta ?? false) ? 0 : 1;
        const antes = this.feito.get(a.id) ?? 0;
        if (antes === alvo) continue;
        const passo = ja ? 1 : dt / DURACAO;
        const t = antes < alvo ? Math.min(alvo, antes + passo) : Math.max(alvo, antes - passo);
        this.feito.set(a.id, t);
        this.por(a, pecas, suave(t));
      } else if (a.tipo === "girar") {
        if (!on) continue;
        const t = ((this.feito.get(a.id) ?? 0) + dt * VOLTAS) % 1;
        this.feito.set(a.id, t);
        this.por(a, pecas, t, 360);
      } else if (a.tipo !== "agua") {
        for (const { o } of pecas) brilhar(o, a, on);
      }
    }
  }

  private por(a: Acao, pecas: Peca[], q: number, angulo?: number): void {
    for (const x of pecas) {
      const m = a.movimentos?.[x.mov];
      if (!m) continue;
      const { p, r } = mover(angulo === undefined ? m : { ...m, angulo }, q, x);
      x.o.position.copy(p);
      x.o.quaternion.copy(r);
    }
  }

  /** Tudo como no desenho (ao sair do modo interagir). */
  desfazer(): void {
    for (const a of this.acoes)
      for (const x of this.pecas.get(a.id) ?? []) {
        x.o.position.copy(x.p);
        x.o.quaternion.copy(x.r);
        if (a.tipo !== "abrir" && a.tipo !== "girar" && a.tipo !== "agua") brilhar(x.o, a, a.aberta ?? false);
      }
    this.feito.clear();
  }
}

const FORCA: Partial<Record<Acao["tipo"], number>> = { fogo: 1.6, tela: 0.9 };
const COR_TELA = "#5b8fc9";

/** Acende ou apaga o material da peça, guardando como ele veio. */
function brilhar(o: Mesh, a: Acao, on: boolean): void {
  const mat = o.material;
  if (!(mat instanceof MeshStandardMaterial)) return;
  const veio: Brilho = (o.userData.brilho ??= { cor: mat.emissive.clone(), forca: mat.emissiveIntensity });
  if (on === (a.aberta ?? false)) {
    mat.emissive.copy(veio.cor);
    mat.emissiveIntensity = veio.forca;
  } else if (on) {
    mat.emissive.set(a.cor ?? COR_TELA);
    mat.emissiveIntensity = FORCA[a.tipo] ?? 1;
  } else mat.emissiveIntensity = 0.02;
}
