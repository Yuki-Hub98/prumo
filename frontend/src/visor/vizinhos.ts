/** Imersão num cômodo: pela porta e pela passagem se vê (e se entra) no cômodo ao lado. */

import type { Cena3D } from "./montarCena";

type Peca = { nome: string; extras?: Record<string, string> };

/** A cena do cômodo, com as cores e paredes dela, mais o que é dos outros cômodos do
 * pavimento. As peças de fora levam ``extras.vizinho``: as cores do painel não são delas. */
export function juntarVizinhos(comodo: string, dele: Cena3D, pavimento: Cena3D): Cena3D {
  const malhas = dele.malhas ?? [];
  const proprias: Peca[] = [...dele.prismas, ...dele.caixas, ...malhas];
  const nomes = new Set(proprias.map((p) => p.nome));
  const paredes = new Set(proprias.map((p) => p.extras?.parede).filter(Boolean));
  const fim = `-${comodo}`; // no pavimento, a peça do cômodo leva o nome dele no fim
  const de = <T extends Peca>(pecas: T[]): T[] =>
    pecas
      .filter(
        (p) =>
          !nomes.has(p.nome) &&
          !(p.nome.endsWith(fim) && nomes.has(p.nome.slice(0, -fim.length))) &&
          // a cerâmica do outro lado da parede dividida é do vizinho
          !(p.extras?.parede && paredes.has(p.extras.parede) && !p.extras.revestimento),
      )
      .map((p) => ({ ...p, extras: { ...p.extras, vizinho: "1" } }));
  const acoes = new Set((dele.acoes ?? []).map((a) => a.id));
  return {
    ...dele,
    prismas: [...dele.prismas, ...de(pavimento.prismas)],
    caixas: [...dele.caixas, ...de(pavimento.caixas)],
    malhas: [...malhas, ...de(pavimento.malhas ?? [])],
    acoes: [...(dele.acoes ?? []), ...(pavimento.acoes ?? []).filter((a) => !acoes.has(a.id))],
    materiais: { ...pavimento.materiais, ...dele.materiais },
  };
}
