/** Aba Estruturas: pilares, vigas, lajes, escadas e envidraçamentos do andar (o que se manda
 * para a API).
 *
 * Tamanho que ninguém mediu entra como chute ("estimada") com a obs dizendo de onde veio;
 * a pessoa ajusta depois (Medi / Quero assim / Chute).
 */

import type { Esquemas } from "./api/cliente";

export type Pilar = Esquemas["Pilar"];
export type Viga = Esquemas["Viga"];
export type Laje = Esquemas["Laje"];
export type Escada = Esquemas["Escada"];
export type Envidracamento = Esquemas["Envidracamento"];
export type Elemento = Pilar | Viga | Laje | Escada | Envidracamento;
type Pt = [number, number];

const chute = (valor: number, obs: string) => ({ valor, origem: "estimada" as const, obs: `estimada: ${obs}` });

export const NOMES: Record<Elemento["tipo"], string> = {
  laje: "Laje",
  escada: "Escada",
  envidracamento: "Envidraçamento",
  viga: "Viga",
  pilar: "Pilar",
};
export const GUARDAS: Record<NonNullable<Envidracamento["guarda_corpo"]>, string> = {
  vidro: "De vidro, com corrimão",
  alvenaria: "Mureta de alvenaria",
  nenhum: "Nenhum (vidro desde o piso)",
};
export const EM_CIMA: Record<NonNullable<Envidracamento["em_cima"]>, string> = {
  retratil: "Vidro retrátil até o teto",
  aberto: "Aberto (só o guarda-corpo)",
};
export const RECOLHE: Record<NonNullable<Envidracamento["recolhe"]>, string> = {
  inicio: "No início da parede",
  fim: "No fim da parede",
  ambos: "Metade para cada lado",
};
/** Largura de folha que o automático procura (igual ao core). */
export const FOLHA_AUTO = 700;
export const folhasAuto = (largura: number) => Math.max(1, Math.round(largura / FOLHA_AUTO));
export const FORMAS: Record<NonNullable<Escada["forma"]>, string> = {
  reta: "Reta",
  L: "Em L (com patamar)",
  U: "Em U (com patamar)",
  caracol: "Caracol / leque",
};
export const SISTEMAS: Record<NonNullable<Laje["sistema"]>, string> = {
  pre_moldada: "Pré-moldada (vigotas e lajotas/EPS)",
  macica: "Maciça (concreto no local)",
};

export function novoPilar(id: string, centro: Pt): Pilar {
  return {
    id,
    tipo: "pilar",
    centro: [Math.round(centro[0]), Math.round(centro[1])],
    largura: chute(200, "pilar comum de 20 × 20 cm"),
    profundidade: chute(200, "pilar comum de 20 × 20 cm"),
  };
}

/** Viga em cima de uma parede: o eixo dela, da largura da parede. */
export function novaViga(id: string, parede: { eixo: Pt[] | [Pt, Pt]; espessura: number }): Viga {
  const [a, b] = parede.eixo;
  return {
    id,
    tipo: "viga",
    inicio: [a[0], a[1]],
    fim: [b[0], b[1]],
    largura: chute(parede.espessura, "da largura da parede"),
    altura: chute(300, "viga comum desce 30 cm da laje"),
  };
}

export function novaLaje(id: string): Laje {
  return { id, tipo: "laje", espessura: chute(120, "laje pré-moldada H8 + capa de 4 cm"), sistema: "pre_moldada" };
}

/** Escada nova com o pé em ``inicio`` (no caracol, o centro), subindo para +x. */
export function novaEscada(id: string, inicio: Pt, forma: NonNullable<Escada["forma"]>): Escada {
  return {
    id,
    tipo: "escada",
    forma,
    inicio: [Math.round(inicio[0] / 10) * 10, Math.round(inicio[1] / 10) * 10],
    direcao: 0,
    largura: chute(900, "largura comum de escada de casa"),
  };
}

/** Trecho da parede inteira, de face a face (meia espessura em cada ponta, como chute). */
export function paredeToda(parede: { eixo: readonly (readonly number[])[]; espessura: number }) {
  const [a, b] = parede.eixo;
  const tam = Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]));
  const borda = Math.round(parede.espessura / 2);
  return {
    distancia_inicio: chute(borda, "da face da parede do canto (meia espessura)"),
    largura: chute(Math.max(tam - 2 * borda, 100), "a parede inteira, de face a face"),
  };
}

/** Varanda de vidro na parede inteira, com guarda-corpo de vidro de 1,10 m: ``retratil`` com as
 * folhas até o teto, ``aberto`` só com o guarda-corpo (sacada aberta). */
export function novoEnvidracamento(
  id: string,
  parede: { id: string; eixo: readonly (readonly number[])[]; espessura: number },
  emCima: NonNullable<Envidracamento["em_cima"]> = "retratil",
): Envidracamento {
  return { id, tipo: "envidracamento", parede: parede.id, ...paredeToda(parede), guarda_corpo: "vidro", recolhe: "inicio", em_cima: emCima };
}

/** Nome do elemento na lista: a sacada aberta não é "envidraçamento". */
export const nomeElemento = (e: Elemento) => (e.tipo === "envidracamento" && e.em_cima === "aberto" ? "Sacada de vidro" : NOMES[e.tipo]);

/** Gira a subida 90° no sentido anti-horário. */
export const girar90 = (direcao: number | undefined) => ((direcao ?? 0) + 90) % 360;

/** O que o painel mostra da conta da escada (vem da API, em ``EstruturaTela.escada``). */
export type ContaEscada = {
  espelhos: number;
  espelho: number;
  piso: number;
  blondel: number;
  desnivel: number;
  lances: number[];
  giro?: number | null;
};

/** Resumo da conta da escada para o painel ("16 espelhos de 17,6 cm..."). */
export function resumoEscada(c: ContaEscada, cm: (mm: number) => string): string[] {
  const linhas = [
    `${c.espelhos} espelhos de ${cm(c.espelho)} para vencer ${cm(c.desnivel)}`,
    `piso de ${cm(c.piso)} · 2 × espelho + piso = ${cm(c.blondel)}`,
  ];
  if (c.lances.length === 2) linhas.push(`${c.lances[0]} degraus + patamar + ${c.lances[1]} degraus`);
  if (c.giro != null) linhas.push(`gira ${c.giro}° subindo`);
  return linhas;
}

/** Retângulo (canto de baixo à esquerda, largura em x, comprimento em y) ↔ contorno do furo. */
export type Retangulo = { x: number; y: number; largura: number; comprimento: number };

export function furoParaRetangulo(pts: number[][]): Retangulo {
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const x = Math.min(...xs);
  const y = Math.min(...ys);
  return { x, y, largura: Math.max(...xs) - x, comprimento: Math.max(...ys) - y };
}

export function retanguloParaFuro(r: Retangulo): Pt[] {
  const { x, y, largura: l, comprimento: c } = r;
  return [
    [x, y],
    [x + l, y],
    [x + l, y + c],
    [x, y + c],
  ];
}

/** Furo novo de ``largura`` × ``comprimento`` centrado em ``centro`` (na grade de 1 cm). */
export function furoNoCentro(centro: Pt, largura = 1000, comprimento = 2500): Pt[] {
  const r = (v: number) => Math.round(v / 10) * 10;
  return retanguloParaFuro({ x: r(centro[0] - largura / 2), y: r(centro[1] - comprimento / 2), largura, comprimento });
}

/** Lista na ordem da aba: lajes, escadas, envidraçamentos, vigas e pilares. */
export function ordenar<T extends { tipo: string; id: string }>(itens: T[]): T[] {
  const ordem = { laje: 0, escada: 1, envidracamento: 2, viga: 3, pilar: 4 } as Record<string, number>;
  return [...itens].sort((a, b) => (ordem[a.tipo] ?? 9) - (ordem[b.tipo] ?? 9) || a.id.localeCompare(b.id));
}

// ------------------------------------------------------------- desenho pela planta

type Eixo = { eixo: readonly (readonly number[])[]; espessura: number };

/** Distância de ``p`` ao segmento ``a``–``b`` e o ponto mais perto dele. */
function noSegmento(p: Pt, a: readonly number[], b: readonly number[]): { d: number; q: Pt } {
  const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
  const l2 = dx * dx + dy * dy;
  const t = l2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2)) : 0;
  const q: Pt = [a[0] + t * dx, a[1] + t * dy];
  return { d: Math.hypot(p[0] - q[0], p[1] - q[1]), q };
}

/**
 * Ponto da viga/laje grudado no eixo de uma parede quando passa perto (``ima`` mm), na
 * grade de 1 cm. ``ponto`` já vem encaixado nos cantos/grade; só escorrega para o eixo.
 */
export function grudarNoEixo(ponto: Pt, paredes: Eixo[], ima = 150): Pt {
  let melhor: { d: number; q: Pt } | null = null;
  for (const p of paredes) {
    const r = noSegmento(ponto, p.eixo[0], p.eixo[1]);
    if (r.d < ima && (!melhor || r.d < melhor.d)) melhor = r;
  }
  if (!melhor) return ponto;
  return [Math.round(melhor.q[0] / 10) * 10, Math.round(melhor.q[1] / 10) * 10];
}

/** Viga desenhada de ``a`` a ``b``: em cima de uma parede, fica da largura dela; solta, 15 cm. */
export function vigaEntre(id: string, a: Pt, b: Pt, paredes: Eixo[]): Viga {
  const sobre = paredes.find((p) => noSegmento(a, p.eixo[0], p.eixo[1]).d < 1 && noSegmento(b, p.eixo[0], p.eixo[1]).d < 1);
  return {
    id,
    tipo: "viga",
    inicio: [Math.round(a[0]), Math.round(a[1])],
    fim: [Math.round(b[0]), Math.round(b[1])],
    largura: sobre ? chute(sobre.espessura, "da largura da parede") : chute(150, "viga comum de 15 cm"),
    altura: chute(300, "viga comum desce 30 cm da laje"),
  };
}

/** Laje com contorno próprio (desenhado canto a canto). */
export function lajeComContorno(id: string, contorno: Pt[]): Laje {
  return { ...novaLaje(id), contorno: contorno.map(([x, y]) => [Math.round(x), Math.round(y)]) };
}

/** O contorno fecha quando o clique cai a menos de ``ima`` mm do 1º ponto (com 3 ou mais). */
export const fechaContorno = (pts: Pt[], p: Pt, ima = 150) =>
  pts.length >= 3 && Math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) < ima;

/**
 * Onde nasce o pilar novo: no canto de parede (eixo) mais perto de um canto do cômodo que
 * ainda não tem pilar — pilar mora no encontro das paredes, e o centro do cômodo é onde
 * fica o ponto de luz. Sem canto livre, um pouco para o lado do centro.
 */
export function lugarDoPilar(poligono: readonly (readonly number[])[] | null | undefined, cantos: Pt[], pilares: Pt[], centro: Pt): Pt {
  const ocupado = (c: Pt) => pilares.some((p) => Math.hypot(p[0] - c[0], p[1] - c[1]) < 300);
  for (const v of poligono ?? []) {
    let melhor: Pt | null = null;
    let dist = 400; // da face de dentro ao eixo: meia parede + folga
    for (const c of cantos) {
      const d = Math.hypot(c[0] - v[0], c[1] - v[1]);
      if (d < dist) [melhor, dist] = [c, d];
    }
    if (melhor && !ocupado(melhor)) return melhor;
  }
  let p: Pt = [centro[0] + 600, centro[1]];
  while (ocupado(p)) p = [p[0] + 400, p[1]];
  return p;
}
