import { useEffect, useState } from "react";
import { AVISO_SAIU } from "./api/cliente";
import { ContaAtual, useSessao, useTrocarConta } from "./conta";
import { TelaEntrar, TrocarSenha } from "./componentes/Entrar";
import { ListaProjetos } from "./componentes/ListaProjetos";
import { TelaContas } from "./componentes/TelaContas";
import { TelaProjeto } from "./componentes/TelaProjeto";

/**
 * Endereço simples por hash, sem biblioteca de rotas:
 * ``#/p/<codigo>`` ou ``#/p/<codigo>?comodo=<id>&variacao=<nome>`` (abre já com o
 * cômodo e a variação de cor escolhidos — dá para mandar o link de uma opção).
 */
function projetoDoHash(): {
  codigo: string;
  comodo?: string;
  variacao?: string;
  modo?: string;
  sel?: string;
} | null {
  const m = window.location.hash.match(/^#\/p\/([a-z0-9][a-z0-9_-]*)(?:\?(.*))?$/);
  if (!m) return null;
  const q = new URLSearchParams(m[2] ?? "");
  const opcional = (k: string) => q.get(k) ?? undefined;
  return {
    codigo: m[1],
    comodo: opcional("comodo"),
    variacao: opcional("variacao"),
    modo: opcional("modo"),
    sel: opcional("sel"),
  };
}

/** Só passa daqui quem entrou; com senha provisória, só depois de trocar. */
export function App() {
  const sessao = useSessao();
  const trocar = useTrocarConta();
  useEffect(() => {
    const saiu = () => trocar(null);
    window.addEventListener(AVISO_SAIU, saiu);
    return () => window.removeEventListener(AVISO_SAIU, saiu);
  });
  if (!sessao.data)
    return (
      <p className={`p-6 ${sessao.error ? "text-erro" : "text-tinta-suave"}`}>
        {sessao.error ? `Não consegui falar com a API (${sessao.error.message}). Ela está rodando?` : "Carregando…"}
      </p>
    );
  const conta = sessao.data.conta;
  if (!conta) return <TelaEntrar semContas={sessao.data.sem_contas} />;
  return (
    <ContaAtual.Provider value={conta}>{conta.trocar_senha ? <TrocarSenha /> : <Telas admin={conta.nivel === "admin"} />}</ContaAtual.Provider>
  );
}

function Telas({ admin }: { admin: boolean }) {
  const [pagina, setPagina] = useState(window.location.hash);
  const [local, setLocal] = useState(projetoDoHash);
  useEffect(() => {
    const ouvir = () => {
      setLocal(projetoDoHash());
      setPagina(window.location.hash);
    };
    window.addEventListener("hashchange", ouvir);
    return () => window.removeEventListener("hashchange", ouvir);
  }, []);
  const ir = (c: string | null) => (window.location.hash = c ? `/p/${c}` : "");
  if (pagina === "#/senha") return <TrocarSenha aoCancelar={() => ir(null)} />;
  if (pagina === "#/contas" && admin) return <TelaContas aoVoltar={() => ir(null)} />;
  return local ? (
    <TelaProjeto
      key={local.codigo}
      codigo={local.codigo}
      comodoInicial={local.comodo}
      variacaoInicial={local.variacao}
      modoInicial={local.modo === "planta" ? "planta" : "moveis"}
      selInicial={local.sel}
      aoVoltar={() => ir(null)}
    />
  ) : (
    <ListaProjetos aoAbrir={ir} />
  );
}
