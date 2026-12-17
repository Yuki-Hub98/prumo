import { BotaoTema } from "./BotaoTema";
import { Logo } from "./Logo";
import { MenuConta } from "./MenuConta";
import { Dividir } from "./Dividir";
import { useConta } from "../conta";
import { btn } from "../estilo";
import { Laterais } from "../login3d/Laterais";
import { useState } from "react";
import { api, ou } from "../api/cliente";
import { useProjetos, useSalvarUnidade, useUnidade } from "../dados";
import { paraMm, type Unidade } from "../unidades";
import { useQueryClient } from "@tanstack/react-query";

export function ListaProjetos({ aoAbrir }: { aoAbrir: (codigo: string) => void }) {
  const cria = useConta().nivel !== "leitor";
  const projetos = useProjetos();
  const unidade = useUnidade();
  const salvarUnidade = useSalvarUnidade();
  const qc = useQueryClient();
  const [codigo, setCodigo] = useState("");
  const [imovel, setImovel] = useState<"casa" | "apartamento">("casa");
  const [peDireito, setPeDireito] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  async function criar(e: React.FormEvent) {
    e.preventDefault();
    const mm = paraMm(peDireito, unidade);
    if (mm === null) return setErro("pé-direito inválido");
    try {
      await ou(
        api.POST("/projetos", {
          body: { codigo, imovel, pavimento: { pe_direito: { valor: mm, origem: "estimada" } } },
        }),
      );
      await qc.invalidateQueries({ queryKey: ["projetos"] });
      aoAbrir(codigo);
    } catch (x) {
      setErro((x as Error).message);
    }
  }

  return (
    <main className="relative h-dvh overflow-x-hidden overflow-y-auto">
      <Laterais />
      {/* a lista cresce e empurra o "Novo projeto"; quando ele chega na base da tela, só ela rola */}
      <div className="relative mx-auto flex h-full max-w-3xl flex-col p-6">
      <div className="mb-6 flex shrink-0 flex-wrap items-center justify-between gap-3">
        <div className="logo-balanca flex items-center gap-4">
          <Logo altura={36} />
          <h1 className="text-2xl font-semibold">Projetos</h1>
        </div>
        <div className="flex items-center gap-2">
        <BotaoTema />
        <label className="text-sm text-tinta-suave">
          Unidade{" "}
          <select
            className="rounded-md border"
            value={unidade}
            onChange={(e) => salvarUnidade.mutate(e.target.value as Unidade)}
          >
            <option value="mm">mm</option>
            <option value="cm">cm</option>
            <option value="m">m</option>
          </select>
        </label>
        <MenuConta />
        </div>
      </div>
      {projetos.error && (
        <p className="mb-4 shrink-0 rounded-md bg-erro-fundo p-3 text-erro">
          Não consegui falar com a API ({projetos.error.message}). Ela está rodando? <code>make api</code>
        </p>
      )}
      <ul className="rolagem-fina -mx-2 mb-6 grid min-h-20 shrink grid-cols-1 content-start items-start gap-3 overflow-y-auto overscroll-contain px-2 pb-1 sm:grid-cols-2">
        {projetos.data?.map((p) => (
          <li key={p.codigo}>
            <CartaoProjeto projeto={p} aoAbrir={aoAbrir} />
          </li>
        ))}
      </ul>
      {projetos.data?.length === 0 && !cria && (
        <p className="mb-8 text-tinta-suave">Nenhum projeto ainda. Eles aparecem aqui quando alguém dividir um com você.</p>
      )}
      {cria && <form onSubmit={criar} className="shrink-0 rounded-lg border border-linha bg-superficie p-4">
        <h2 className="mb-3 font-medium">Novo projeto</h2>
        <div className="flex flex-wrap items-end gap-3 text-sm">
          <label className="flex flex-col">
            Código
            <input
              className="rounded-md border px-1"
              placeholder="Ex.: ape-centro"
              value={codigo}
              onChange={(e) => setCodigo(e.target.value.toLowerCase())}
            />
          </label>
          <label className="flex flex-col">
            Imóvel
            <select className="rounded-md border" value={imovel} onChange={(e) => setImovel(e.target.value as "casa")}>
              <option value="casa">Casa</option>
              <option value="apartamento">Apartamento</option>
            </select>
          </label>
          <label className="flex flex-col">
            Pé-direito ({unidade}, chute)
            <input className="w-24 rounded-md border px-1" value={peDireito} onChange={(e) => setPeDireito(e.target.value)} />
          </label>
          <button className={btn("primario", "sm")} disabled={!codigo || !peDireito}>
            Criar
          </button>
        </div>
        {erro && <p className="mt-2 text-sm text-erro">{erro}</p>}
      </form>}
      </div>
    </main>
  );
}

type Resumo = { codigo: string; versao: number; imovel: string; apelido?: string | null; rascunho?: boolean; acesso: "dono" | "edicao" | "leitura"; dono?: string | null };

const CODIGO_VALIDO = /^[a-z0-9][a-z0-9_-]*$/;

/** Cartão de um projeto na lista: abrir, editar (nome e código) e excluir. */
function CartaoProjeto({ projeto: p, aoAbrir }: { projeto: Resumo; aoAbrir: (codigo: string) => void }) {
  const cria = useConta().nivel !== "leitor";
  const qc = useQueryClient();
  const [modo, setModo] = useState<"ver" | "editar" | "excluir" | "dividir">("ver");
  const [apelido, setApelido] = useState(p.apelido ?? "");
  const [codigo, setCodigo] = useState(p.codigo);
  const [confirmar, setConfirmar] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  function abrirModo(m: typeof modo) {
    setApelido(p.apelido ?? "");
    setCodigo(p.codigo);
    setConfirmar("");
    setErro(null);
    setModo(m);
  }

  async function executar(acao: () => Promise<void>) {
    setOcupado(true);
    setErro(null);
    try {
      await acao();
      await qc.invalidateQueries({ queryKey: ["projetos"] });
      setModo("ver");
    } catch (x) {
      setErro((x as Error).message);
      await qc.invalidateQueries({ queryKey: ["projetos"] });
    } finally {
      setOcupado(false);
    }
  }

  const novoApelido = apelido.trim();
  const mudouApelido = novoApelido !== (p.apelido ?? "");
  const mudouCodigo = codigo !== p.codigo;
  const codigoOk = CODIGO_VALIDO.test(codigo) && codigo.length <= 64;
  /** Com rascunho aberto, salvar aqui levaria junto as mudanças do editor: não deixa. */
  const bloqueado = !!p.rascunho;

  function salvar(e: React.FormEvent) {
    e.preventDefault();
    void executar(async () => {
      let versao = p.versao;
      if (mudouApelido) {
        // pela API toda edição vira rascunho; aqui não há rascunho aberto (ver ``bloqueado``),
        // então salvar grava só a troca do nome
        const r = await ou(
          api.PATCH("/projetos/{codigo}/imovel", {
            params: { path: { codigo: p.codigo }, query: { versao } },
            body: { endereco_apelido: novoApelido || null },
          }),
        );
        const s = await ou(
          api.POST("/projetos/{codigo}/rascunho/salvar", {
            params: { path: { codigo: p.codigo }, query: { versao: r.versao } },
          }),
        );
        versao = s.versao;
      }
      if (mudouCodigo) {
        await ou(
          api.POST("/projetos/{codigo}/renomear", {
            params: { path: { codigo: p.codigo }, query: { versao } },
            body: { codigo },
          }),
        );
      }
    });
  }

  function excluir(e: React.FormEvent) {
    e.preventDefault();
    void executar(async () => {
      await ou(
        api.DELETE("/projetos/{codigo}", {
          params: { path: { codigo: p.codigo }, query: { versao: p.versao, confirmar } },
        }),
      );
    });
  }

  return (
    <div className="rounded-lg border border-linha bg-superficie shadow-sm hover:border-linha-forte">
      <div className="flex items-start gap-2 p-4">
        <button className="min-w-0 flex-1 text-left" onClick={() => aoAbrir(p.codigo)}>
          <div className="truncate font-medium">{p.apelido ?? p.codigo}</div>
          <div className="text-xs text-tinta-suave">
            {p.codigo} · {p.imovel} · versão {p.versao}
            {p.rascunho && <span className="ml-1 font-semibold text-aviso">· mudanças não salvas</span>}
          </div>
          {p.dono && (
            <div className="text-xs text-tinta-suave">
              De {p.dono} · {p.acesso === "leitura" ? "só ver" : "ver e editar"}
            </div>
          )}
        </button>
        {modo === "ver" && p.acesso === "dono" && cria && (
          <>
            <button className={btn("fantasma", "xs")} onClick={() => abrirModo("dividir")} title="Deixar outra pessoa ver ou editar">
              Dividir
            </button>
            <button className={btn("fantasma", "xs")} onClick={() => abrirModo("editar")} title="Editar nome e código">
              Editar
            </button>
          </>
        )}
      </div>

      {modo === "dividir" && <Dividir codigo={p.codigo} aoFechar={() => setModo("ver")} />}

      {modo === "editar" && (
        <form onSubmit={salvar} className="flex flex-col gap-2 border-t border-linha p-4 text-sm">
          {bloqueado && (
            <p className="rounded-md bg-aviso-fundo p-2 text-aviso">
              Este projeto tem mudanças não salvas. Abra o projeto e salve ou descarte antes de trocar o nome ou o
              código.
            </p>
          )}
          <label className="flex flex-col">
            Nome
            <input
              className="rounded-md border px-1"
              placeholder={p.codigo}
              value={apelido}
              onChange={(e) => setApelido(e.target.value)}
              disabled={bloqueado}
              autoFocus
            />
          </label>
          <label className="flex flex-col">
            Código
            <input
              className="rounded-md border px-1 font-mono"
              value={codigo}
              onChange={(e) => setCodigo(e.target.value.toLowerCase())}
              disabled={bloqueado}
            />
            <span className="text-xs text-tinta-suave">
              {codigoOk
                ? "Letras minúsculas, números, - e _. Trocar o código renomeia a pasta do projeto."
                : "Use só letras minúsculas, números, - e _ (começando por letra ou número)."}
            </span>
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <button className={btn("primario", "sm")} disabled={ocupado || bloqueado || !codigoOk || (!mudouApelido && !mudouCodigo)}>
              Salvar
            </button>
            <button type="button" className={btn("secundario", "sm")} onClick={() => setModo("ver")} disabled={ocupado}>
              Cancelar
            </button>
            <button
              type="button"
              className={`${btn("fantasma", "sm")} ml-auto text-erro`}
              onClick={() => abrirModo("excluir")}
              disabled={ocupado}
            >
              Excluir projeto…
            </button>
          </div>
          {erro && <p className="text-erro">{erro}</p>}
        </form>
      )}

      {modo === "excluir" && (
        <form onSubmit={excluir} className="flex flex-col gap-2 border-t border-linha bg-erro-fundo p-4 text-sm">
          <p>
            Isso apaga o projeto <strong>{p.apelido ?? p.codigo}</strong> do banco, com todo o histórico. A pasta com fotos e
            croquis não é apagada: vai para <code>projetos/_apagados/</code>.
          </p>
          <label className="flex flex-col">
            <span>
              Para confirmar, digite <code className="font-semibold">{p.codigo}</code>
            </span>
            <input
              className="rounded-md border px-1 font-mono"
              value={confirmar}
              onChange={(e) => setConfirmar(e.target.value)}
              autoFocus
            />
          </label>
          <div className="flex items-center gap-2">
            <button className={btn("perigo", "sm")} disabled={ocupado || confirmar !== p.codigo}>
              Excluir
            </button>
            <button type="button" className={btn("secundario", "sm")} onClick={() => setModo("ver")} disabled={ocupado}>
              Cancelar
            </button>
          </div>
          {erro && <p className="text-erro">{erro}</p>}
        </form>
      )}
    </div>
  );
}
