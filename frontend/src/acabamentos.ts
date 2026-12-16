/** Pisos, paredes revestidas e forro de um cômodo: o que a aba Acabamentos manda para a API. */

import type { Esquemas, ProjetoCompleto } from "./api/cliente";

export type Piso = Esquemas["Revestimento"];
export type DeParede = Esquemas["RevestimentoParede"];
export type Forro = Esquemas["Forro"];
export type Catalogo = Esquemas["Catalogo"];
export type Comodo = ProjetoCompleto["projeto"]["pavimentos"][number]["comodos"] extends (infer C)[] | undefined ? C : never;

/** Tamanho escolhido na lista é uma decisão ("Quero assim"). */
export const quero = (valor: number) => ({ valor, origem: "projeto" as const });

/** Piso (ou cerâmica) novo, com o tamanho padrão do tipo; ao trocar só o tipo de piso, a
 * altura na parede fica. */
export function novoRevestimento<T extends Piso>(cat: Catalogo, tipo: string, antes?: T | null): T {
  const padrao = cat.revestimentos[tipo];
  const [comprimento, largura] = padrao.tamanhos?.[0] ?? [];
  const { parede, de, ate } = (antes ?? {}) as Partial<DeParede>;
  return {
    tipo,
    ...(comprimento && largura ? { comprimento: quero(comprimento), largura: quero(largura) } : {}),
    ...(parede ? { parede } : {}),
    ...(de ? { de } : {}),
    ...(ate ? { ate } : {}),
  } as unknown as T;
}

/** Forro novo. O rebaixo ninguém mediu nem decidiu: entra como chute, para ajustar. */
export function novoForro(cat: Catalogo, tipo: string): Forro {
  const mm = cat.forros[tipo].rebaixo;
  return {
    tipo: tipo as Forro["tipo"],
    rebaixo: { valor: mm, origem: "estimada", obs: "estimada: rebaixo comum deste forro" },
  };
}

/** O revestimento que vale em cada parede (o próprio ou o das "demais"). */
export function daParede(lista: DeParede[] | null | undefined, parede: string): DeParede | null {
  return lista?.find((r) => r.parede === parede) ?? lista?.find((r) => !r.parede) ?? null;
}

/** Lista com ``mudar`` aplicado às paredes escolhidas; as outras ficam como estavam. Cada
 * parede sai com a entrada dela: tirar a cerâmica de uma não mexe nas outras. */
export function aplicarNasParedes(
  lista: DeParede[] | null | undefined,
  todas: string[],
  escolhidas: string[],
  mudar: (antes: DeParede | null) => DeParede | null,
): DeParede[] | null {
  const nova = todas.flatMap((parede) => {
    const antes = daParede(lista, parede);
    const r = escolhidas.includes(parede) ? mudar(antes) : antes;
    return r ? [{ ...r, parede }] : [];
  });
  return nova.length ? nova : null;
}

export type Faixa = "toda" | "meia" | "faixa" | "outra";

/** Qual das alturas prontas o revestimento usa. */
export function faixaDe(r: DeParede): Faixa {
  if (!r.de && !r.ate) return "toda";
  if (!r.de && r.ate?.valor === 1500) return "meia";
  if (r.de?.valor === 900 && r.ate?.valor === 1500) return "faixa";
  return "outra";
}

export function comFaixa(r: DeParede, f: Faixa): DeParede {
  const { de: _de, ate: _ate, ...resto } = r;
  if (f === "meia") return { ...resto, ate: quero(1500) };
  if (f === "faixa") return { ...resto, de: quero(900), ate: quero(1500) };
  return resto;
}
