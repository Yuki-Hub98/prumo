import { type FormEvent, type ReactNode, useState } from "react";
import { api, ou } from "../api/cliente";
import { useConta, useTrocarConta } from "../conta";
import { btn } from "../estilo";
import { BotaoTema } from "./BotaoTema";
import { Logo } from "./Logo";

const campo = "h-9 w-full rounded-md border px-2";

/** Cartão no meio da tela (login, senha nova). */
export function Centro({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-6">
      <Logo altura={44} />
      <section className="w-full max-w-sm rounded-lg border border-linha bg-superficie p-6 shadow-sm">
        <h1 className="mb-4 text-lg font-semibold">{titulo}</h1>
        {children}
      </section>
      <BotaoTema />
    </main>
  );
}

export function TelaEntrar({ semContas }: { semContas: boolean }) {
  const trocar = useTrocarConta();
  const [login, setLogin] = useState("");
  const [senha, setSenha] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function entrar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro(null);
    try {
      trocar(await ou(api.POST("/sessao", { body: { login, senha } })));
    } catch (x) {
      setErro((x as Error).message);
      setOcupado(false);
    }
  }

  if (semContas)
    return (
      <Centro titulo="Falta criar o admin">
        <p className="text-sm">No terminal, na pasta do projeto, rode o comando abaixo com o seu login. Ele pede a senha.</p>
        <pre className="my-3 overflow-x-auto rounded-md bg-superficie-2 p-2 text-sm">uv run interiores conta admin seu-login</pre>
        <button className={btn("primario", "md")} onClick={() => window.location.reload()}>
          Já criei
        </button>
      </Centro>
    );
  return (
    <Centro titulo="Entrar">
      <form onSubmit={entrar} className="grid gap-3 text-sm">
        <label className="grid gap-1">
          Login
          <input className={campo} value={login} onChange={(e) => setLogin(e.target.value)} autoComplete="username" autoCapitalize="none" autoFocus />
        </label>
        <label className="grid gap-1">
          Senha
          <input className={campo} type="password" value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="current-password" />
        </label>
        {erro && (
          <p role="alert" className="text-erro">
            {erro}
          </p>
        )}
        <button className={btn("primario", "md")} disabled={ocupado || !login || !senha}>
          {ocupado ? "Entrando…" : "Entrar"}
        </button>
        <p className="text-xs text-tinta-suave">Esqueceu a senha? Quem cuida das contas gera uma nova.</p>
      </form>
    </Centro>
  );
}

/** Troca da própria senha. ``aoCancelar`` ausente: a senha é provisória e a troca, obrigatória. */
export function TrocarSenha({ aoCancelar }: { aoCancelar?: () => void }) {
  const trocar = useTrocarConta();
  const conta = useConta();
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const [repete, setRepete] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function salvar(e: FormEvent) {
    e.preventDefault();
    if (nova !== repete) return setErro("As duas senhas novas não são iguais.");
    setOcupado(true);
    setErro(null);
    try {
      trocar(await ou(api.POST("/sessao/senha", { body: { atual, nova } })));
      aoCancelar?.();
    } catch (x) {
      setErro((x as Error).message);
      setOcupado(false);
    }
  }
  const campos = [
    [aoCancelar ? "Senha atual" : "Senha provisória", atual, setAtual, "current-password"],
    ["Senha nova (pelo menos 8 caracteres)", nova, setNova, "new-password"],
    ["Repita a senha nova", repete, setRepete, "new-password"],
  ] as const;
  return (
    <Centro titulo={aoCancelar ? "Trocar senha" : `Oi, ${conta.nome}! Crie a sua senha`}>
      <form onSubmit={salvar} className="grid gap-3 text-sm">
        <input type="hidden" autoComplete="username" value={conta.login} readOnly />
        {campos.map(([nome, valor, mudar, auto]) => (
          <label key={nome} className="grid gap-1">
            {nome}
            <input className={campo} type="password" value={valor} onChange={(e) => mudar(e.target.value)} autoComplete={auto} />
          </label>
        ))}
        {erro && (
          <p role="alert" className="text-erro">
            {erro}
          </p>
        )}
        <div className="flex gap-2">
          <button className={btn("primario", "md")} disabled={ocupado || !atual || !nova || !repete}>
            Salvar senha
          </button>
          {aoCancelar && (
            <button type="button" className={btn("secundario", "md")} onClick={aoCancelar}>
              Cancelar
            </button>
          )}
        </div>
      </form>
    </Centro>
  );
}
