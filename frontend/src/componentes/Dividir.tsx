import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, ou } from "../api/cliente";
import { btn } from "../estilo";

/** Quem mais entra no projeto (só o dono vê): para olhar ou para editar. */
export function Dividir({ codigo, aoFechar }: { codigo: string; aoFechar: () => void }) {
  const qc = useQueryClient();
  const chave = ["pessoas", codigo];
  const pessoas = useQuery({ queryKey: chave, queryFn: () => ou(api.GET("/projetos/{codigo}/pessoas", { params: { path: { codigo } } })) });
  const [login, setLogin] = useState("");
  const [editar, setEditar] = useState(false);
  const por = useMutation({
    mutationFn: (p: { login: string; pode_editar: boolean }) =>
      ou(
        api.PUT("/projetos/{codigo}/pessoas/{login}", {
          params: { path: { codigo, login: p.login } },
          body: { pode_editar: p.pode_editar },
        }),
      ),
    onSuccess: (d) => qc.setQueryData(chave, d),
  });
  const tirar = useMutation({
    mutationFn: (l: string) => ou(api.DELETE("/projetos/{codigo}/pessoas/{login}", { params: { path: { codigo, login: l } } })),
    onSuccess: (d) => qc.setQueryData(chave, d),
  });
  const erro = pessoas.error ?? por.error ?? tirar.error;
  const modo = (valor: boolean, mudar: (v: boolean) => void, nome: string) => (
    <select className="rounded-md border" aria-label={nome} value={valor ? "editar" : "ver"} onChange={(e) => mudar(e.target.value === "editar")}>
      <option value="ver">Só ver</option>
      <option value="editar">Ver e editar</option>
    </select>
  );
  return (
    <div className="grid gap-2 border-t border-linha p-4 text-sm">
      <ul className="grid gap-1">
        {pessoas.data?.length === 0 && <li className="text-tinta-suave">Só você entra neste projeto.</li>}
        {pessoas.data?.map((p) => (
          <li key={p.login} className="flex items-center gap-2">
            <span className="min-w-0 flex-1 truncate">
              {p.nome} <span className="text-tinta-suave">{p.login}</span>
            </span>
            {modo(p.pode_editar, (v) => por.mutate({ login: p.login, pode_editar: v }), `O que ${p.nome} pode`)}
            <button className={`${btn("fantasma", "xs")} text-erro`} onClick={() => tirar.mutate(p.login)}>
              Tirar
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          por.mutate({ login: login.trim(), pode_editar: editar }, { onSuccess: () => setLogin("") });
        }}
      >
        <input className="min-w-0 flex-1 rounded-md border px-1" placeholder="Login da pessoa" autoCapitalize="none" value={login} onChange={(e) => setLogin(e.target.value)} />
        {modo(editar, setEditar, "O que a pessoa pode")}
        <button className={btn("primario", "xs")} disabled={!login.trim() || por.isPending}>
          Dividir
        </button>
      </form>
      {erro && <p className="text-erro">{erro.message}</p>}
      <button className={`${btn("secundario", "xs")} justify-self-start`} onClick={aoFechar}>
        Fechar
      </button>
    </div>
  );
}
