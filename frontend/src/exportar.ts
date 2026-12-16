/** Exportar: o que dá para baixar e o endereço de cada arquivo. */

import { URL_API } from "./api/cliente";
import type { Unidade } from "./unidades";

export type Formato = "medidas" | "pdf" | "dxf" | "json" | "tudo";

export const FORMATOS: { formato: Formato; nome: string; dica: string; demora?: boolean }[] = [
  { formato: "medidas", nome: "Planilha de medidas", dica: "Todas as medidas, uma aba por cômodo, e a lista do que falta medir (.xlsx)" },
  { formato: "pdf", nome: "Desenhos com cotas", dica: "Plantas, cortes, paredes e planejados num PDF só", demora: true },
  { formato: "dxf", nome: "Desenhos para CAD", dica: "Os mesmos desenhos em DXF (.zip)" },
  { formato: "json", nome: "Projeto em um arquivo", dica: "Paredes, móveis e cores para outro programa ler (.json)" },
  { formato: "tudo", nome: "Baixar tudo", dica: "Tudo acima e as listas de corte; na casa toda, também a tinta (.zip)", demora: true },
];

/** ``comodo`` nulo: a casa toda. */
export function urlExportar(codigo: string, formato: Formato, comodo: string | null, unidade: Unidade): string {
  const q = new URLSearchParams({ unidade });
  if (comodo) q.set("comodo", comodo);
  return `${URL_API}/projetos/${encodeURIComponent(codigo)}/exportar/${formato}?${q}`;
}

/** ``attachment; filename="casa-v3.json"`` → ``casa-v3.json``. */
export function nomeDoArquivo(cabecalho: string | null, padrao: string): string {
  return cabecalho?.match(/filename="([^"]+)"/)?.[1] ?? padrao;
}
