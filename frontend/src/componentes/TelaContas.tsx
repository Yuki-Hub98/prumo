import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { api, type Esquemas, ou } from "../api/cliente";
import { ajustarModulo, codigoDoNome, DICA_NIVEL, modulosDaConta, type Nivel, NOME_NIVEL, type Pacote, useConta } from "../conta";
import { alternar, btn } from "../estilo";
import { BotaoTema } from "./BotaoTema";
import { MenuConta } from "./MenuConta";
import { Marca } from "./Logo";

type Conta = Esquemas["Conta"];
type Planos = Esquemas["PlanosEModulos"];
const CONTAS = ["contas"] as const;
const PLANOS = ["planos"] as const;
const NIVEIS: Nivel[] = ["admin", "editor", "leitor"];
const cartao = "rounded-lg border border-linha bg-superficie";
const campo = "h-8 rounded-md border px-2";

/** Gerenciamento (só admin): contas, planos e o que cada módulo libera. */
export function TelaContas({ aoVoltar }: { aoVoltar: () => void }) {
  const [aba, setAba] = useState<"contas" | "planos" | "modulos">("contas");
  const contas = useQuery({ queryKey: CONTAS, queryFn: () => ou(api.GET("/contas")) });
  const planos = useQuery({ queryKey: PLANOS, queryFn: () => ou(api.GET("/contas/planos")) });
  const erro = contas.error ?? planos.error;
  return (
    <div className="mx-auto max-w-4xl p-6">
      <header className="mb-6 flex flex-wrap items-center gap-4">
        <button className="flex items-center gap-1.5 text-sm text-tinta-suave hover:text-tinta" onClick={aoVoltar}>
          <Marca altura={22} /> ← Projetos
        </button>
        <h1 className="text-2xl font-semibold">Contas e planos</h1>
        <span className="ml-auto flex items-center">
          <BotaoTema />
          <MenuConta />
        </span>
      </header>
      <div className="mb-4 inline-flex overflow-hidden rounded-md border border-linha-forte text-sm">
        {(
          [
            ["contas", "Contas"],
            ["planos", "Planos"],
            ["modulos", "Módulos"],
          ] as const
        ).map(([id, nome]) => (
          <button key={id} className={`px-4 py-1 ${alternar(aba === id)}`} aria-pressed={aba === id} onClick={() => setAba(id)}>
            {nome}
          </button>
        ))}
      </div>
      {erro && <p className="text-erro">{erro.message}</p>}
      {planos.data && contas.data && aba === "contas" && <Contas contas={contas.data} planos={planos.data} />}
      {planos.data && aba === "planos" && (
        <Pacotes
          key="planos"
          tipo="planos"
          explica="Cada plano junta módulos. O que você mudar vale na hora para quem tem o plano."
          pacotes={planos.data.planos}
          opcoes={planos.data.modulos}
        />
      )}
      {planos.data && aba === "modulos" && (
        <Pacotes
          key="modulos"
          tipo="modulos"
          explica="Cada módulo junta páginas e funções do sistema. Ver o projeto, o histórico e os problemas é sempre liberado."
          pacotes={planos.data.modulos}
          opcoes={planos.data.funcoes}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- contas

function Contas({ contas, planos }: { contas: Conta[]; planos: Planos }) {
  const [aberta, setAberta] = useState<string | null>(null);
  const [senha, setSenha] = useState<Esquemas["SenhaProvisoria"] | null>(null);
  return (
    <div className="grid gap-4">
      <NovaConta planos={planos.planos} aoCriada={setSenha} />
      {senha && <SenhaGerada {...senha} aoFechar={() => setSenha(null)} />}
      <ul className={`${cartao} divide-y divide-linha`}>
        {contas.map((c) => (
          <li key={c.login}>
            <button
              className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left hover:bg-superficie-2"
              aria-expanded={aberta === c.login}
              onClick={() => setAberta(aberta === c.login ? null : c.login)}
            >
              <span className={`min-w-0 flex-1 ${c.ativo ? "" : "text-tinta-suave line-through"}`}>
                <b className="font-semibold">{c.nome}</b> <span className="text-sm text-tinta-suave">{c.login}</span>
              </span>
              {!c.ativo && <span className="rounded-md bg-superficie-2 px-2 text-xs">Desativada</span>}
              {c.ativo && c.trocar_senha && <span className="rounded-md bg-aviso-fundo px-2 text-xs text-aviso">Ainda não criou a senha</span>}
              <span className="w-16 text-sm">{NOME_NIVEL[c.nivel]}</span>
              <span className="w-20 text-sm">{planos.planos.find((p) => p.codigo === c.plano)?.nome ?? c.plano}</span>
              <span className="w-40 text-right text-xs text-tinta-suave">
                {c.projetos} projeto{c.projetos === 1 ? "" : "s"} · {c.ultimo_acesso ? dia(c.ultimo_acesso) : "nunca entrou"}
              </span>
            </button>
            {aberta === c.login && <EditarConta conta={c} planos={planos} aoSenha={setSenha} />}
          </li>
        ))}
      </ul>
    </div>
  );
}

const dia = (iso: string) => new Date(iso).toLocaleDateString("pt-BR");

function NovaConta({ planos, aoCriada }: { planos: Pacote[]; aoCriada: (s: Esquemas["SenhaProvisoria"]) => void }) {
  const qc = useQueryClient();
  const [nome, setNome] = useState("");
  const [login, setLogin] = useState("");
  const [nivel, setNivel] = useState<Nivel>("editor");
  const [plano, setPlano] = useState(planos[0]?.codigo ?? "");
  const criar = useMutation({
    mutationFn: () => ou(api.POST("/contas", { body: { login, nome, nivel, plano } })),
    onSuccess: (s) => {
      setNome("");
      setLogin("");
      aoCriada(s);
      void qc.invalidateQueries({ queryKey: CONTAS });
    },
  });
  return (
    <form
      className={`${cartao} flex flex-wrap items-end gap-3 p-4 text-sm`}
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        criar.mutate();
      }}
    >
      <label className="grid gap-1">
        Nome
        <input className={campo} value={nome} onChange={(e) => setNome(e.target.value)} />
      </label>
      <label className="grid gap-1">
        Login
        <input className={campo} value={login} autoCapitalize="none" autoComplete="off" onChange={(e) => setLogin(e.target.value.toLowerCase())} />
      </label>
      <label className="grid gap-1">
        Nível
        <SeletorNivel valor={nivel} aoMudar={setNivel} />
      </label>
      <label className="grid gap-1">
        Plano
        <SeletorPlano valor={plano} planos={planos} aoMudar={setPlano} />
      </label>
      <button className={btn("primario", "sm")} disabled={!login || criar.isPending}>
        Criar conta
      </button>
      <p className="w-full text-xs text-tinta-suave">
        {NOME_NIVEL[nivel]}: {DICA_NIVEL[nivel].toLowerCase()}.
      </p>
      {criar.error && <p className="w-full text-erro">{criar.error.message}</p>}
    </form>
  );
}

function SeletorNivel({ valor, aoMudar, travado }: { valor: Nivel; aoMudar: (n: Nivel) => void; travado?: boolean }) {
  return (
    <select className={campo} value={valor} disabled={travado} onChange={(e) => aoMudar(e.target.value as Nivel)}>
      {NIVEIS.map((n) => (
        <option key={n} value={n}>
          {NOME_NIVEL[n]}
        </option>
      ))}
    </select>
  );
}

function SeletorPlano({ valor, planos, aoMudar }: { valor: string; planos: Pacote[]; aoMudar: (p: string) => void }) {
  return (
    <select className={campo} value={valor} onChange={(e) => aoMudar(e.target.value)}>
      {planos.map((p) => (
        <option key={p.codigo} value={p.codigo}>
          {p.nome}
        </option>
      ))}
    </select>
  );
}

function SenhaGerada({ login, senha, aoFechar }: Esquemas["SenhaProvisoria"] & { aoFechar: () => void }) {
  const [copiada, setCopiada] = useState(false);
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 rounded-lg border border-linha-forte bg-aviso-fundo p-4 text-sm text-aviso">
      <span>
        Senha provisória de <b>{login}</b>: <code className="num select-all text-base font-semibold text-tinta">{senha}</code>
        <span className="block text-xs">Anote agora: ela não aparece de novo. A pessoa cria a própria senha ao entrar.</span>
      </span>
      <span className="ml-auto flex gap-2">
        <button
          className={btn("secundario", "sm")}
          onClick={() => void navigator.clipboard.writeText(senha).then(() => setCopiada(true))}
        >
          {copiada ? "Copiada" : "Copiar"}
        </button>
        <button className={btn("fantasma", "sm")} onClick={aoFechar}>
          Fechar
        </button>
      </span>
    </div>
  );
}

function EditarConta({ conta: c, planos, aoSenha }: { conta: Conta; planos: Planos; aoSenha: (s: Esquemas["SenhaProvisoria"]) => void }) {
  const qc = useQueryClient();
  const eu = useConta().login === c.login;
  const [nome, setNome] = useState(c.nome);
  const [apagando, setApagando] = useState(false);
  const caminho = { params: { path: { login: c.login } } };
  const depois = () => {
    void qc.invalidateQueries({ queryKey: CONTAS });
    if (eu) void qc.invalidateQueries({ queryKey: ["sessao"] });
  };
  const mudar = useMutation({
    mutationFn: (body: Esquemas["AlterarConta"]) => ou(api.PATCH("/contas/{login}", { ...caminho, body })),
    onSuccess: depois,
  });
  const senha = useMutation({
    mutationFn: () => ou(api.POST("/contas/{login}/senha", caminho)),
    onSuccess: (s) => {
      aoSenha(s);
      depois();
    },
  });
  const apagar = useMutation({
    mutationFn: async () => {
      const r = await api.DELETE("/contas/{login}", { params: { path: { login: c.login }, query: { confirmar: c.login } } });
      if (r.error) throw new Error((r.error as { mensagem?: string }).mensagem ?? "não deu para apagar");
    },
    onSuccess: depois,
  });
  const ativos = modulosDaConta(c, planos.planos);
  const erro = mudar.error ?? senha.error ?? apagar.error;
  return (
    <div className="grid gap-4 border-t border-linha bg-papel px-4 py-4 text-sm">
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1">
          Nome
          <input
            className={campo}
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            onBlur={() => nome.trim() && nome !== c.nome && mudar.mutate({ nome })}
          />
        </label>
        <label className="grid gap-1">
          Nível
          <SeletorNivel valor={c.nivel} travado={eu} aoMudar={(nivel) => mudar.mutate({ nivel })} />
        </label>
        <label className="grid gap-1">
          Plano
          <SeletorPlano valor={c.plano} planos={planos.planos} aoMudar={(plano) => mudar.mutate({ plano })} />
        </label>
        <span className="pb-1.5 text-xs text-tinta-suave">{eu ? "É você: o próprio nível não muda." : DICA_NIVEL[c.nivel]}</span>
      </div>
      {c.nivel === "admin" ? (
        <p className="text-tinta-suave">Admin usa todos os módulos, seja qual for o plano.</p>
      ) : (
        <fieldset disabled={mudar.isPending}>
          <legend className="mb-1 font-semibold">Módulos desta conta</legend>
          <div className="grid gap-x-4 gap-y-1 sm:grid-cols-2">
            {planos.modulos.map((m) => (
              <label key={m.codigo} className="flex items-baseline gap-2">
                <input
                  type="checkbox"
                  checked={ativos.includes(m.codigo)}
                  onChange={(e) => mudar.mutate(ajustarModulo(c, planos.planos, m.codigo, e.target.checked))}
                />
                <span>
                  {m.nome}
                  {c.liberados.includes(m.codigo) && <span className="text-xs text-medido"> · liberado além do plano</span>}
                  {c.bloqueados.includes(m.codigo) && <span className="text-xs text-erro"> · bloqueado</span>}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {!eu && (
        <div className="flex flex-wrap items-center gap-2">
          <button className={btn("secundario", "sm")} disabled={senha.isPending} onClick={() => senha.mutate()}>
            Gerar senha nova
          </button>
          <button className={btn("secundario", "sm")} disabled={mudar.isPending} onClick={() => mudar.mutate({ ativo: !c.ativo })}>
            {c.ativo ? "Desativar" : "Ativar"}
          </button>
          {c.projetos === 0 &&
            (apagando ? (
              <>
                <span>Apagar a conta de {c.nome}?</span>
                <button className={btn("perigo", "sm")} disabled={apagar.isPending} onClick={() => apagar.mutate()}>
                  Sim, apagar
                </button>
                <button className={btn("fantasma", "sm")} onClick={() => setApagando(false)}>
                  Não
                </button>
              </>
            ) : (
              <button className={`${btn("fantasma", "sm")} text-erro`} onClick={() => setApagando(true)}>
                Apagar…
              </button>
            ))}
          <span className="text-xs text-tinta-suave">
            Gerar senha ou desativar tira a pessoa de todos os aparelhos{c.projetos > 0 ? "; com projetos, a conta não pode ser apagada" : ""}.
          </span>
        </div>
      )}
      {erro && <p className="text-erro">{erro.message}</p>}
    </div>
  );
}

// ---------------------------------------------------------------- planos e módulos

function Pacotes({
  tipo,
  explica,
  pacotes,
  opcoes,
}: {
  tipo: "planos" | "modulos";
  explica: string;
  pacotes: Pacote[];
  opcoes: { codigo: string; nome: string; descricao: string }[];
}) {
  const [nome, setNome] = useState("");
  const salvar = useSalvar(tipo);
  const soltos = opcoes.filter((o) => !pacotes.some((p) => p.itens.includes(o.codigo)));
  const codigo = codigoDoNome(nome);
  const repetido = pacotes.some((p) => p.codigo === codigo);
  return (
    <div className="grid gap-4 text-sm">
      <p className="text-tinta-suave">{explica}</p>
      {soltos.length > 0 && (
        <p className="rounded-md bg-aviso-fundo p-2 text-aviso">
          Em nenhum {tipo === "planos" ? "plano" : "módulo"} (só o admin usa): {soltos.map((o) => o.nome).join(", ")}.
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {pacotes.map((p) => (
          <CartaoPacote key={p.codigo} tipo={tipo} pacote={p} opcoes={opcoes} />
        ))}
      </div>
      <form
        className={`${cartao} flex flex-wrap items-end gap-3 p-4`}
        onSubmit={(e) => {
          e.preventDefault();
          salvar.mutate({ codigo, nome: nome.trim(), descricao: "", itens: [] }, { onSuccess: () => setNome("") });
        }}
      >
        <label className="grid gap-1">
          {tipo === "planos" ? "Novo plano" : "Novo módulo"}
          <input className={campo} value={nome} maxLength={60} onChange={(e) => setNome(e.target.value)} placeholder="Nome" />
        </label>
        <button className={btn("secundario", "sm")} disabled={!codigo || repetido || salvar.isPending}>
          Criar
        </button>
        {repetido && <span className="text-aviso">Já existe um com esse nome.</span>}
        {salvar.error && <span className="text-erro">{salvar.error.message}</span>}
      </form>
    </div>
  );
}

/** Grava e já mostra o resultado; contas e a própria sessão dependem disso. */
function useSalvar(tipo: "planos" | "modulos") {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ codigo, ...body }: Pacote) =>
      tipo === "planos"
        ? ou(api.PUT("/contas/planos/{codigo_plano}", { params: { path: { codigo_plano: codigo } }, body }))
        : ou(api.PUT("/contas/modulos/{codigo_modulo}", { params: { path: { codigo_modulo: codigo } }, body })),
    onSuccess: (d) => qc.setQueryData(PLANOS, d),
  });
}

function CartaoPacote({
  tipo,
  pacote: p,
  opcoes,
}: {
  tipo: "planos" | "modulos";
  pacote: Pacote;
  opcoes: { codigo: string; nome: string; descricao: string }[];
}) {
  const qc = useQueryClient();
  const salvar = useSalvar(tipo);
  const [nome, setNome] = useState(p.nome);
  const [apagando, setApagando] = useState(false);
  const apagar = useMutation({
    mutationFn: () =>
      tipo === "planos"
        ? ou(api.DELETE("/contas/planos/{codigo_plano}", { params: { path: { codigo_plano: p.codigo } } }))
        : ou(api.DELETE("/contas/modulos/{codigo_modulo}", { params: { path: { codigo_modulo: p.codigo } } })),
    onSuccess: (d) => {
      qc.setQueryData(PLANOS, d);
      void qc.invalidateQueries({ queryKey: CONTAS });
    },
  });
  const erro = salvar.error ?? apagar.error;
  return (
    <section className={`${cartao} flex flex-col gap-3 p-4`}>
      <input
        className="rounded-md border border-transparent px-1 text-base font-semibold hover:border-linha"
        aria-label="Nome"
        maxLength={60}
        value={nome}
        onChange={(e) => setNome(e.target.value)}
        onBlur={() => nome.trim() && nome !== p.nome && salvar.mutate({ ...p, nome: nome.trim() })}
      />
      <fieldset disabled={salvar.isPending} className="grid gap-1.5">
        {opcoes.map((o) => (
          <label key={o.codigo} className="flex items-baseline gap-2">
            <input
              type="checkbox"
              checked={p.itens.includes(o.codigo)}
              onChange={(e) =>
                salvar.mutate({ ...p, itens: e.target.checked ? [...p.itens, o.codigo] : p.itens.filter((x) => x !== o.codigo) })
              }
            />
            <span>
              {o.nome} <span className="block text-xs text-tinta-suave">{o.descricao}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <div className="mt-auto flex items-center gap-2">
        {apagando ? (
          <>
            <button className={btn("perigo", "xs")} disabled={apagar.isPending} onClick={() => apagar.mutate()}>
              Sim, apagar
            </button>
            <button className={btn("fantasma", "xs")} onClick={() => setApagando(false)}>
              Não
            </button>
          </>
        ) : (
          <button className={`${btn("fantasma", "xs")} text-erro`} onClick={() => setApagando(true)}>
            Apagar…
          </button>
        )}
        {erro && <span className="text-erro">{erro.message}</span>}
      </div>
    </section>
  );
}
