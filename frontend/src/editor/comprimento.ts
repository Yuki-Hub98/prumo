/** Comprimento digitado ao desenhar paredes. O desenho é pelo eixo (meio da parede), mas a
 * trena mede por dentro do cômodo: "por dentro" desconta metade da parede de cada ponta. */
import { IMA, type Pt, QUASE_RETA_GRAUS } from "./geometria";

type ParedeLida = { eixo: readonly (readonly number[])[]; espessura: number };
export type ModoComprimento = { dentro: boolean; espessura: number; paredes: ParedeLida[]; cantos: Pt[] };

/** Meia espessura da parede que cruza nessa ponta; sem nenhuma ainda, a da que se desenha. */
function meia(ponto: Pt, dir: Pt, m: ModoComprimento): number {
  if (!m.dentro) return 0;
  let maior = 0;
  for (const p of m.paredes) {
    const [a, b] = p.eixo;
    if (![a, b].some((q) => q[0] === ponto[0] && q[1] === ponto[1])) continue;
    const tam = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (tam && Math.abs((b[0] - a[0]) * dir[1] - (b[1] - a[1]) * dir[0]) / tam > 0.1) maior = Math.max(maior, p.espessura);
  }
  return (maior || m.espessura) / 2;
}

/** Comprimento (mm) da parede de ``a`` a ``b``, do jeito que a pessoa mede. */
export function medir(a: Pt, b: Pt, m: ModoComprimento): number {
  const tam = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (!tam) return 0;
  const dir: Pt = [(b[0] - a[0]) / tam, (b[1] - a[1]) / tam];
  return Math.max(0, Math.round(tam - meia(a, dir, m) - meia(b, dir, m)));
}

/** Onde a parede termina com ``mm`` digitados, para o lado do mouse. Quase reta vira reta.
 * ``null``: o mouse está no próprio ponto de partida ou o comprimento é zero. */
export function pontaDigitada(de: Pt, mouse: Pt, mm: number, m: ModoComprimento): Pt | null {
  let [dx, dy] = [mouse[0] - de[0], mouse[1] - de[1]];
  if ((!dx && !dy) || mm <= 0) return null;
  const graus = (Math.atan2(Math.min(Math.abs(dx), Math.abs(dy)), Math.max(Math.abs(dx), Math.abs(dy))) * 180) / Math.PI;
  if (graus <= QUASE_RETA_GRAUS) {
    if (Math.abs(dx) >= Math.abs(dy)) dy = 0;
    else dx = 0;
  }
  const tam = Math.hypot(dx, dy);
  const dir: Pt = [dx / tam, dy / tam];
  const em = (t: number): Pt => [Math.round(de[0] + dir[0] * t), Math.round(de[1] + dir[1] * t)];
  const inicio = meia(de, dir, m);
  const ponta = em(mm + inicio + (m.dentro ? m.espessura / 2 : 0));
  // chega numa parede que já existe, de outra espessura: vale a metade dela
  for (const c of m.cantos) {
    if (Math.hypot(c[0] - ponta[0], c[1] - ponta[1]) >= IMA) continue;
    const exata = em(mm + inicio + meia(c, dir, m));
    if (exata[0] === c[0] && exata[1] === c[1]) return exata;
  }
  return ponta;
}
