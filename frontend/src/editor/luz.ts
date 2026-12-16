/** Luz no teto: onde ela entra no cômodo e a que distância fica das paredes (por dentro). */
import type { Pt } from "./geometria";

type Contorno = readonly (readonly number[])[];
const PASSO = 10; // arrastar anda de 1 em 1 cm
const IMA_CENTRO = 100; // gruda no meio do cômodo
const ENTRE_LUZES = 600;

export function caixa(poligono: Contorno): [number, number, number, number] {
  const xs = poligono.map((p) => p[0]);
  const ys = poligono.map((p) => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

export function dentro([x, y]: readonly number[], poligono: Contorno): boolean {
  let sim = false;
  for (let i = 0, j = poligono.length - 1; i < poligono.length; j = i++) {
    const [[ax, ay], [bx, by]] = [poligono[i], poligono[j]];
    if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) sim = !sim;
  }
  return sim;
}

/** Meio do cômodo; em cômodo em L, cujo meio cai fora, o ponto do rótulo. */
export function meio(poligono: Contorno, reserva: readonly number[]): Pt {
  const [x0, y0, x1, y1] = caixa(poligono);
  const c: Pt = [Math.round((x0 + x1) / 2), Math.round((y0 + y1) / 2)];
  return dentro(c, poligono) ? c : [Math.round(reserva[0]), Math.round(reserva[1])];
}

/** Lugar da luz nova: o meio ou, com ele ocupado, o lugar livre mais perto no lado comprido. */
export function lugarLivre(poligono: Contorno, reserva: readonly number[], outras: Contorno): Pt {
  const c = meio(poligono, reserva);
  const [x0, y0, x1, y1] = caixa(poligono);
  const deitado = x1 - x0 >= y1 - y0;
  for (let k = 0; k < 40; k++) {
    const d = Math.ceil(k / 2) * ENTRE_LUZES * (k % 2 ? 1 : -1);
    const p: Pt = deitado ? [c[0] + d, c[1]] : [c[0], c[1] + d];
    if (dentro(p, poligono) && outras.every((o) => Math.hypot(o[0] - p[0], o[1] - p[1]) >= ENTRE_LUZES / 2)) return p;
  }
  return c;
}

/** Arrastando: de 1 em 1 cm, grudando no meio do cômodo. ``null`` fora dele. */
export function encaixarLuz(p: Pt, poligono: Contorno): Pt | null {
  if (!dentro(p, poligono)) return null;
  const [x0, y0, x1, y1] = caixa(poligono);
  const eixo = (v: number, a: number, b: number) => {
    const m = Math.round((a + b) / 2);
    return Math.abs(v - m) < IMA_CENTRO ? m : a + Math.round((v - a) / PASSO) * PASSO;
  };
  const q: Pt = [Math.round(eixo(p[0], x0, x1)), Math.round(eixo(p[1], y0, y1))];
  return dentro(q, poligono) ? q : null;
}
