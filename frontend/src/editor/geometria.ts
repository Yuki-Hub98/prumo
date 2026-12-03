/** Ajudas de desenho do editor (só tela: a regra de verdade fica no core). */
export type Pt = [number, number];

export const GRADE = 10; // mm
export const IMA = 150; // mm: distância para "grudar" num canto existente

/** Cantos (pontas de parede) únicos do pavimento. */
export function vertices(eixos: (readonly (readonly number[])[])[]): Pt[] {
  const vistos = new Map<string, Pt>();
  for (const eixo of eixos)
    for (const p of eixo) {
      const v: Pt = [p[0], p[1]];
      vistos.set(`${v[0]},${v[1]}`, v);
    }
  return [...vistos.values()];
}

/**
 * Ponto "encaixado": gruda num canto a menos de ``IMA``; senão arredonda na grade e,
 * se houver ponto de partida, alinha na horizontal/vertical quando está quase reto.
 */
export function encaixar(p: Pt, cantos: Pt[], partida?: Pt | null, ignorar?: Pt | null): Pt {
  let melhor: Pt | null = null;
  let dist = IMA;
  for (const c of cantos) {
    if (ignorar && c[0] === ignorar[0] && c[1] === ignorar[1]) continue;
    const d = Math.hypot(c[0] - p[0], c[1] - p[1]);
    if (d < dist) [melhor, dist] = [c, d];
  }
  if (melhor) return [melhor[0], melhor[1]];
  let [x, y] = [Math.round(p[0] / GRADE) * GRADE, Math.round(p[1] / GRADE) * GRADE];
  if (partida) {
    const [dx, dy] = [x - partida[0], y - partida[1]];
    if (Math.abs(dy) < Math.abs(dx) * 0.08) y = partida[1];
    else if (Math.abs(dx) < Math.abs(dy) * 0.08) x = partida[0];
  }
  return [x, y];
}

/** Primeiro ``<prefixo><n>`` livre (p1, p2...; porta-1...). */
export function proximoId(prefixo: string, usados: Iterable<string>): string {
  const s = new Set(usados);
  let n = 1;
  while (s.has(`${prefixo}${n}`)) n++;
  return `${prefixo}${n}`;
}

/** Texto → id válido (minúsculas, números, - e _). */
export function paraId(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/** Até quantos graus fora do esquadro a parede conta como "quase reta" (aí vale alinhar). */
export const QUASE_RETA_GRAUS = 20;

type ComEixo = { id: string; eixo: readonly (readonly number[])[] };
/** ``canto``: a ponta que foi movida (a parede vai dele até ``para``, se ajustar). */
export type Alinhamento = { parede: string; canto: Pt; de: Pt; para: Pt; graus: number };

const mesmoPonto = (a: readonly number[], b: readonly number[]) => a[0] === b[0] && a[1] === b[1];

/** Depois de mover o canto ``de`` para ``para``: as paredes que ele deixou levemente tortas
 * e, para cada uma, onde a **outra ponta** precisa ir para ela ficar reta de novo (na mesma
 * linha do canto movido, horizontal ou vertical). Parede já torta antes, ou torta demais
 * (diagonal de propósito), fica de fora. */
export function alinharOutraPonta(paredes: ComEixo[], de: Pt, para: Pt): Alinhamento[] {
  const saida: Alinhamento[] = [];
  for (const p of paredes) {
    const [a, b] = p.eixo;
    const outra = mesmoPonto(a, de) ? b : mesmoPonto(b, de) ? a : null;
    if (!outra) continue;
    const reta = (q: readonly number[]) => q[0] === outra[0] || q[1] === outra[1];
    if (!reta(de) || reta(para)) continue; // já era torta, ou continua reta
    const dx = Math.abs(para[0] - outra[0]);
    const dy = Math.abs(para[1] - outra[1]);
    const graus = (Math.atan2(Math.min(dx, dy), Math.max(dx, dy)) * 180) / Math.PI;
    if (graus > QUASE_RETA_GRAUS) continue;
    const alvo: Pt = dx >= dy ? [outra[0], para[1]] : [para[0], outra[1]];
    saida.push({ parede: p.id, canto: [para[0], para[1]], de: [outra[0], outra[1]], para: alvo, graus });
  }
  return saida;
}

/** As paredes como ficam depois de mover o canto ``de`` (toda ponta nele vai junto), igual
 * ao que o servidor faz: para perguntar de novo sem esperar a planta recarregar. */
export function moverCantoNasParedes<T extends ComEixo>(paredes: T[], de: Pt, para: Pt): T[] {
  return paredes.map((p) => {
    if (!p.eixo.some((q) => mesmoPonto(q, de))) return p;
    return { ...p, eixo: p.eixo.map((q) => (mesmoPonto(q, de) ? [para[0], para[1]] : q)) };
  });
}

/** Passo das setas do teclado (mm): 1 cm; com Shift, 10 cm; com Alt, 1 mm. */
export function passoTeclado(ev: { shiftKey: boolean; altKey: boolean }): number {
  return ev.altKey ? 1 : ev.shiftKey ? 100 : GRADE;
}

/** Direção de uma seta no sistema do pavimento (y para cima); ``null`` se não for seta. */
export function direcaoSeta(tecla: string): Pt | null {
  return ({ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] } as Record<string, Pt>)[tecla] ?? null;
}

/** A tecla veio de um campo de texto (aí as setas são do campo, não da planta)? */
export function digitando(alvo: EventTarget | null): boolean {
  const el = alvo as HTMLElement | null;
  if (!el || !el.tagName) return false;
  return ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) || el.isContentEditable;
}
