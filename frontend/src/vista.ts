/** Enquadramento da planta: [x, y, largura, altura] em mm, no sistema do SVG (y para baixo). */
export type Vista = [number, number, number, number];

/** Espaço (mm) que a planta mostra ao desenhar paredes: cabe uma casa, mesmo com a folha vazia. */
export const ESPACO_DESENHO: [number, number] = [9000, 7000];
const MENOR = 800;
const MAIOR = 60000;

/** Aproxima (``f`` < 1) ou afasta (``f`` > 1) com o ponto ``p`` parado na tela. */
export function zoom(v: Vista, p: [number, number], f: number): Vista {
  const [x, y, w, h] = v;
  const k = Math.min(MAIOR / Math.max(w, h), Math.max(MENOR / Math.min(w, h), f));
  return [p[0] - (p[0] - x) * k, p[1] - (p[1] - y) * k, w * k, h * k];
}

/** A mesma vista, aumentada em volta do centro até mostrar pelo menos ``minimo``. */
export function comEspaco(v: Vista, [mw, mh]: [number, number] = ESPACO_DESENHO): Vista {
  const [x, y, w, h] = v;
  const [nw, nh] = [Math.max(w, mw), Math.max(h, mh)];
  return [x - (nw - w) / 2, y - (nh - h) / 2, nw, nh];
}

/** A vista (y para baixo) em volta de um contorno do pavimento (y para cima). */
export function enquadrar(contorno: (readonly number[])[], folga: number): Vista {
  const xs = contorno.map((p) => p[0]);
  const ys = contorno.map((p) => -p[1]);
  const [x, y] = [Math.min(...xs) - folga, Math.min(...ys) - folga];
  return [x, y, Math.max(...xs) + folga - x, Math.max(...ys) + folga - y];
}

/** A vista aberta o bastante para mostrar ``p`` com ``folga`` (mm) em volta. */
export function incluir(v: Vista, p: [number, number], folga = 1500): Vista {
  const [x, y, w, h] = v;
  const [x0, y0] = [Math.min(x, p[0] - folga), Math.min(y, p[1] - folga)];
  return [x0, y0, Math.max(x + w, p[0] + folga) - x0, Math.max(y + h, p[1] + folga) - y0];
}
