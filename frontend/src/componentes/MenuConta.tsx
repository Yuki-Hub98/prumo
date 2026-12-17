import { KeyRound, LogOut, UserRound, Users } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api/cliente";
import { NOME_NIVEL, useConta, useTrocarConta } from "../conta";
import { btn } from "../estilo";

/** Botão com o nome da pessoa: contas (admin), trocar senha e sair. */
export function MenuConta({ compacto = false }: { compacto?: boolean }) {
  const conta = useConta();
  const trocar = useTrocarConta();
  const [aberto, setAberto] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: PointerEvent) => !caixa.current?.contains(e.target as Node) && setAberto(false);
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && setAberto(false);
    document.addEventListener("pointerdown", fora);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("pointerdown", fora);
      document.removeEventListener("keydown", tecla);
    };
  }, [aberto]);
  const item = "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left hover:bg-superficie-2";
  const ir = (hash: string) => {
    setAberto(false);
    window.location.hash = hash;
  };
  return (
    <div className="relative" ref={caixa}>
      <button type="button" className={btn("fantasma", "sm")} aria-expanded={aberto} onClick={() => setAberto(!aberto)} title={`Sua conta: ${conta.nome}`}>
        <UserRound size={16} /> <span className={compacto ? "sr-only" : "max-w-32 truncate"}>{conta.nome}</span>
      </button>
      {aberto && (
        <div className="absolute right-0 top-full z-40 mt-1 w-56 rounded-md border border-linha-forte bg-superficie p-1 text-sm whitespace-normal shadow-lg">
          <p className="border-b border-linha px-2 pb-2 pt-1 text-xs text-tinta-suave">
            {conta.login} · {NOME_NIVEL[conta.nivel]} · plano {conta.plano}
          </p>
          {conta.nivel === "admin" && (
            <button className={item} onClick={() => ir("/contas")}>
              <Users size={16} /> Gerenciar contas
            </button>
          )}
          <button className={item} onClick={() => ir("/senha")}>
            <KeyRound size={16} /> Trocar senha
          </button>
          <button
            className={item}
            onClick={async () => {
              await api.DELETE("/sessao");
              trocar(null);
            }}
          >
            <LogOut size={16} /> Sair
          </button>
        </div>
      )}
    </div>
  );
}
