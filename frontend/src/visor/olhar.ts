/** Para onde a pessoa olha na imersão: giro (em volta) e altura (para cima e para baixo). */

import { dentro, type Mapa, type Ponto } from "./andar";

/** Radianos. ``giro`` 0 olha para +y da planta; cresce para a esquerda. */
export type Olhar = { giro: number; altura: number };

/** Quase a pino: passar daí viraria a imagem de cabeça para baixo. */
const LIMITE = (88 * Math.PI) / 180;

/** Arrastar (em radianos na tela): para a direita olha para a esquerda, como no Street View. */
export function girarOlhar(o: Olhar, dx: number, dy: number): Olhar {
  return { giro: o.giro + dx, altura: Math.max(-LIMITE, Math.min(LIMITE, o.altura + dy)) };
}

/** Direção da frente na planta. */
export const rumo = (giro: number): Ponto => [-Math.sin(giro), Math.cos(giro)];

/** Começa olhando para o lado mais comprido do cômodo, um pouco para baixo. */
export function comecarOlhando(m: Mapa, comodo: string | null, de: Ponto): Olhar {
  const piso = m.pisos.get(comodo ?? "") ?? [...m.pisos.values()][0];
  let melhor = { giro: 0, d: 0 };
  for (let k = 0; k < 16; k++) {
    const giro = (k * Math.PI) / 8;
    const [x, y] = rumo(giro);
    let d = 0;
    while (d < 30_000 && dentro([de[0] + x * d, de[1] + y * d], piso)) d += 100;
    if (d > melhor.d) melhor = { giro, d };
  }
  return { giro: melhor.giro, altura: -0.12 };
}
