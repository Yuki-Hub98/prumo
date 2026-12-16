import { createContext, useContext } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Esquemas, ou } from "./api/cliente";

/** Quem está logado e o que a conta dele pode usar. A API é quem barra de verdade; a tela só
 * esconde ou explica o que não vai funcionar. */

export type MinhaConta = Esquemas["MinhaConta"];
export type Nivel = MinhaConta["nivel"];
/** Códigos de ``interiores_core.contas.FUNCOES``. */
export type Funcao =
  | "planta"
  | "moveis"
  | "cores"
  | "visor3d"
  | "pisos"
  | "tinta"
  | "estruturas"
  | "planejados"
  | "modelos"
  | "imersao"
  | "fotos"
  | "referencias"
  | "ia"
  | "exportar";

export const NOME_NIVEL: Record<Nivel, string> = { admin: "Admin", editor: "Editor", leitor: "Leitor" };
export const DICA_NIVEL: Record<Nivel, string> = {
  admin: "Faz tudo e gerencia as contas",
  editor: "Cria e edita os próprios projetos",
  leitor: "Só vê os projetos que dividirem com ele",
};

const CHAVE = ["sessao"] as const;

export function useSessao() {
  return useQuery({ queryKey: CHAVE, queryFn: () => ou(api.GET("/sessao")), staleTime: 60_000 });
}

/** Troca de pessoa: nada do que a outra viu fica guardado na tela. */
export function useTrocarConta() {
  const qc = useQueryClient();
  return (conta: MinhaConta | null) => {
    qc.removeQueries({ predicate: (q) => q.queryKey[0] !== CHAVE[0] });
    qc.setQueryData(CHAVE, { conta, sem_contas: false });
  };
}

export const ContaAtual = createContext<MinhaConta | null>(null);

export function useConta(): MinhaConta {
  const conta = useContext(ContaAtual);
  if (!conta) throw new Error("tela aberta sem login");
  return conta;
}

/** ``pode("exportar")``: a função está liberada no plano da pessoa? */
export function usePode(): (f: Funcao) => boolean {
  const { funcoes } = useConta();
  return (f) => funcoes.includes(f);
}

export type Pacote = Esquemas["PacoteResumo"];

/** Módulos que a conta tem no fim das contas: os do plano + liberados − bloqueados. */
export function modulosDaConta(c: { plano: string; liberados: string[]; bloqueados: string[] }, planos: Pacote[]): string[] {
  const doPlano = planos.find((p) => p.codigo === c.plano)?.itens ?? [];
  return [...new Set([...doPlano, ...c.liberados])].filter((m) => !c.bloqueados.includes(m));
}

/** Liga ou desliga um módulo só nesta conta, guardando apenas o que foge do plano. */
export function ajustarModulo(
  c: { plano: string; liberados: string[]; bloqueados: string[] },
  planos: Pacote[],
  modulo: string,
  ligar: boolean,
): { liberados: string[]; bloqueados: string[] } {
  const noPlano = planos.find((p) => p.codigo === c.plano)?.itens.includes(modulo) ?? false;
  const liberados = c.liberados.filter((m) => m !== modulo);
  const bloqueados = c.bloqueados.filter((m) => m !== modulo);
  if (ligar && !noPlano) liberados.push(modulo);
  if (!ligar && noPlano) bloqueados.push(modulo);
  return { liberados, bloqueados };
}

/** "Plano Obra 2" → "plano-obra-2". */
export function codigoDoNome(nome: string): string {
  return nome
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
}
