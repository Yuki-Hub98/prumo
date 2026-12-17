/** Parede vista de frente: o que a tela faz com o desenho que a API manda (em mm). */

import { formatar, type Unidade } from "./unidades";
import type { Vista } from "./vista";

/** Troca os mm escritos no desenho ("h900 (elev. 100)", "forro (pé-direito 2700)") pela
 * unidade da pessoa. Número que faz parte do nome do móvel fica como está. */
export function naUnidade(texto: string, unidade: Unidade): string {
  const n = (mm: string) => formatar(Number(mm), unidade, false);
  return texto
    .replace(/(^|\s)h(\d+)(?=$| \()/g, (_, antes: string, mm: string) => `${antes}h${n(mm)}`)
    .replace(/(\(elev\. |\(pé-direito )(\d+)(?=\))/g, (_, antes: string, mm: string) => antes + n(mm))
    .replace(/^(forro de .* a )(\d+)$/, (_, antes: string, mm: string) => antes + n(mm));
}

/** Enquadramento do SVG (y para baixo) que mostra o desenho inteiro. */
export function enquadrarDesenho([[x0, y0], [x1, y1]]: number[][]): Vista {
  return [x0, -y1, x1 - x0, y1 - y0];
}

/** A vista escolhida, se o cômodo ainda tem essa parede (trocar de cômodo mantém o lado). */
export function escolher<T extends { titulo: string; lado: string }>(lista: T[], titulo: string | null): T | null {
  if (!titulo) return null;
  return (
    lista.find((e) => e.titulo === titulo) ??
    lista.find((e) => e.lado === titulo.split(" ")[0].toLowerCase()) ??
    null
  );
}
