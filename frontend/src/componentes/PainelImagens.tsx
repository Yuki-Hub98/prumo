import { maiuscula } from "../texto";
import { useEffect, useState } from "react";
import { URL_API, type InfoRender } from "../api/cliente";
import { ultimasImagens } from "../comparar";
import { btn } from "../estilo";
import { useApagarRender, useApagarRendersComodo, useCancelarRender, useEstimativas, usePedirRender, useRenders, useVariacoes, useVistas } from "../dados";
import { Comparador } from "./Comparador";
import { formatarTempo } from "../tempo";
import { alternar, guardar, lembrar, vistaDaImagem, vistasValidas } from "../vistas";

const ROTULO: Record<string, string> = {
  na_fila: "Na fila",
  rodando: "Renderizando",
  pronto: "Pronto",
  erro: "Erro",
  cancelado: "Cancelado",
};

function Item({ r, titulos, codigo }: { r: InfoRender; titulos: Record<string, string>; codigo: string }) {
  const pct = Math.round(r.progresso * 100);
  const apagar = useApagarRender(codigo);
  const cancelar = useCancelarRender(codigo);
  const [confirmando, setConfirmando] = useState(false);
  const [cancelando, setCancelando] = useState(false);
  const podeApagar = r.status === "pronto" || r.status === "erro" || r.status === "cancelado";
  const podeCancelar = r.status === "na_fila" || r.status === "rodando";
  return (
    <li className="rounded-md border border-linha bg-superficie p-2 text-sm">
      <div className="flex justify-between">
        <span>
          <b>{maiuscula(r.variacao)}</b> · {r.qualidade} · {r.vistas.length} {r.vistas.length === 1 ? "vista" : "vistas"}
          {!r.decorar && " · sem decoração"}
        </span>
        <span className={r.status === "erro" ? "text-erro" : "text-tinta-suave"}>{ROTULO[r.status]}</span>
      </div>
      {r.status === "na_fila" && (
        <p className="text-xs text-tinta-suave">Estimativa: ~{formatarTempo(r.estimativa_s)}</p>
      )}
      {r.status === "rodando" && (
        <>
          <div className="mt-1 h-2 overflow-hidden rounded-md bg-superficie-2">
            <div className="h-full bg-trena transition-all" style={{ width: `${pct}%` }} />
          </div>
          <p className="mt-0.5 text-xs text-tinta-suave">
            Imagem {r.imagem_atual ?? 1} de {r.imagens} · {pct}% · faltam ~{formatarTempo(r.restante_s)}
          </p>
        </>
      )}
      {r.status === "pronto" && (
        <>
          <div className="mt-1 grid grid-cols-2 gap-1">
            {r.imagens_url.map((u) => {
              const v = vistaDaImagem(u);
              return (
                <a key={u} href={URL_API + u} target="_blank" rel="noreferrer" className="block">
                  <img src={URL_API + u} alt={titulos[v] ?? v} className="rounded-md border" />
                  <span className="block truncate text-xs text-tinta-suave">{titulos[v] ?? v}</span>
                </a>
              );
            })}
          </div>
          <p className="mt-0.5 text-xs text-tinta-suave">
            {r.em_cache ? "Já estava pronto (nada mudou)" : `Levou ${formatarTempo(r.duracao_s)}`} · versão{" "}
            {r.versao_projeto}
          </p>
        </>
      )}
      {r.status === "erro" && <p className="text-xs text-erro">{r.erro?.split("\n")[0]}</p>}
      {podeCancelar && (
        <div className="mt-1 flex items-center justify-end gap-1 text-xs">
          {cancelando ? (
            <>
              <span className="mr-auto text-tinta-suave">
                {r.status === "rodando" ? "Parar o render no meio?" : "Tirar da fila?"}
              </span>
              <button className={btn("perigo", "xs")} disabled={cancelar.isPending} onClick={() => cancelar.mutate(r.id)}>
                Parar
              </button>
              <button className={btn("secundario", "xs")} disabled={cancelar.isPending} onClick={() => setCancelando(false)}>
                Continuar
              </button>
            </>
          ) : (
            <button className={btn("secundario", "xs")} onClick={() => setCancelando(true)}>
              Cancelar render
            </button>
          )}
        </div>
      )}
      {cancelar.error && <p className="text-xs text-erro">{cancelar.error.message}</p>}
      {podeApagar && (
        <div className="mt-1 flex items-center justify-end gap-1 text-xs">
          {confirmando ? (
            <>
              <span className="mr-auto text-tinta-suave">
                {r.status === "pronto" ? "Apagar estas imagens?" : "Tirar da lista?"}
              </span>
              <button className={btn("perigo", "xs")} disabled={apagar.isPending} onClick={() => apagar.mutate(r.id)}>
                Apagar
              </button>
              <button className={btn("secundario", "xs")} disabled={apagar.isPending} onClick={() => setConfirmando(false)}>
                Cancelar
              </button>
            </>
          ) : (
            <button className={btn("fantasma", "xs")} onClick={() => setConfirmando(true)}>
              Apagar
            </button>
          )}
        </div>
      )}
      {apagar.error && <p className="text-xs text-erro">{apagar.error.message}</p>}
    </li>
  );
}

const CHAVE_DECORAR = "prumo:render-decorar";

/** Preferência do "Decorar a foto" (só desta pessoa, neste navegador). */
function lerDecorar(): boolean {
  try {
    return localStorage.getItem(CHAVE_DECORAR) !== "0";
  } catch {
    return true;
  }
}

function guardarDecorar(v: boolean) {
  try {
    localStorage.setItem(CHAVE_DECORAR, v ? "1" : "0");
  } catch {
    /* sem armazenamento: vale só nesta tela */
  }
}

/** Pedir imagens do cômodo (na variação de cor ativa) e acompanhar a fila. */
export function PainelImagens({ codigo, comodo, variacao }: { codigo: string; comodo: string; variacao: string }) {
  const lista = useRenders(codigo, comodo).data ?? [];
  const disponiveis = useVistas(codigo, comodo).data ?? [];
  const nomes = disponiveis.map((v) => v.nome);
  const titulos = Object.fromEntries(disponiveis.map((v) => [v.nome, v.titulo]));
  const [escolha, setEscolha] = useState<string[] | null>(() => lembrar(codigo, comodo));
  const vistas = vistasValidas(escolha, nomes);
  useEffect(() => {
    if (escolha !== null) guardar(codigo, comodo, escolha);
  }, [codigo, comodo, escolha]);
  const est = useEstimativas(Math.max(vistas.length, 1)).data;
  const [decorar, setDecorar] = useState<boolean>(() => lerDecorar());
  useEffect(() => guardarDecorar(decorar), [decorar]);
  const pedir = usePedirRender(codigo, comodo);
  const semVista = vistas.length === 0;
  const variacoes = useVariacoes(codigo, comodo).data ?? {};
  const nomesVariacoes = Object.fromEntries([
    ["base", "Base (cores padrão)"],
    ...Object.entries(variacoes).map(([k, v]) => [k, v.nome ?? k]),
  ]);
  const comImagem = Object.keys(ultimasImagens(lista)).length;
  const [comparando, setComparando] = useState(false);
  const apagarTodas = useApagarRendersComodo(codigo, comodo);
  const [confirmandoTodas, setConfirmandoTodas] = useState(false);
  const apagaveis = lista.filter((r) => r.status === "pronto" || r.status === "erro" || r.status === "cancelado").length;
  const botao = "flex-1 rounded-md border border-linha-forte bg-superficie px-2 py-1 text-sm hover:bg-superficie-2 disabled:cursor-not-allowed disabled:opacity-45";
  return (
    <section className="border-b border-linha p-3">
      <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-tinta-suave">
        Imagens 3D · variação {variacao}
      </h2>
      <p className="mb-1 text-xs text-tinta-suave">Vistas (cada uma é uma imagem):</p>
      <div className="mb-2 flex flex-wrap gap-1">
        {disponiveis.map((v) => {
          const ligada = vistas.includes(v.nome);
          return (
            <button
              key={v.nome}
              aria-pressed={ligada}
              className={`rounded-full border px-2 py-0.5 text-xs ${
                ligada ? "border-tinta bg-tinta text-papel" : "border-linha-forte bg-superficie hover:bg-superficie-2"
              }`}
              onClick={() => setEscolha(alternar(vistas, v.nome, nomes))}
            >
              {v.titulo}
            </button>
          );
        })}
        {disponiveis.length === 0 && <span className="text-xs text-tinta-suave">Carregando vistas…</span>}
      </div>
      <label
        className="mb-2 flex items-start gap-2 text-sm"
        title="Peças só da foto: não entram no projeto, nas plantas nem nas checagens"
      >
        <input type="checkbox" className="mt-0.5" checked={decorar} onChange={(e) => setDecorar(e.target.checked)} />
        <span>
          Decorar a foto
          <span className="block text-xs text-tinta-suave">
            Cortina, tapete, quadros, planta e abajur só na imagem (não entram no projeto)
          </span>
        </span>
      </label>
      <div className="mb-2 flex gap-2">
        <button className={botao} disabled={pedir.isPending || semVista} onClick={() => pedir.mutate({ variacao, qualidade: "rascunho", vistas, decorar })}>
          Rascunho
          <span className="block text-xs text-tinta-suave">~{formatarTempo(est?.rascunho)}</span>
        </button>
        <button className={botao} disabled={pedir.isPending || semVista} onClick={() => pedir.mutate({ variacao, qualidade: "final", vistas, decorar })}>
          Final
          <span className="block text-xs text-tinta-suave">~{formatarTempo(est?.final)}</span>
        </button>
      </div>
      {pedir.error && <p className="mb-2 text-sm text-erro">{pedir.error.message}</p>}
      <button
        className="mb-2 w-full rounded-md border border-linha-forte px-2 py-1 text-sm hover:bg-superficie-2 disabled:opacity-45"
        disabled={comImagem < 2}
        title={comImagem < 2 ? "Precisa de imagens prontas de pelo menos duas variações" : undefined}
        onClick={() => setComparando(true)}
      >
        Comparar variações lado a lado
        {comImagem < 2 && <span className="block text-xs text-tinta-suave">Peça imagens de duas variações ou mais</span>}
      </button>
      {comparando && (
        <Comparador renders={lista} nomes={nomesVariacoes} titulos={titulos} aoFechar={() => setComparando(false)} />
      )}
      {apagaveis > 0 && (
        <div className="mb-2 flex items-center justify-end gap-1 text-xs">
          {confirmandoTodas ? (
            <>
              <span className="mr-auto text-tinta-suave">Apagar todas as imagens deste cômodo (todas as variações)?</span>
              <button
                className={btn("perigo", "xs")}
                disabled={apagarTodas.isPending}
                onClick={() => apagarTodas.mutate(undefined, { onSuccess: () => setConfirmandoTodas(false) })}
              >
                Apagar todas
              </button>
              <button
                className={btn("secundario", "xs")}
                disabled={apagarTodas.isPending}
                onClick={() => setConfirmandoTodas(false)}
              >
                Cancelar
              </button>
            </>
          ) : (
            <button className={btn("fantasma", "xs")} onClick={() => setConfirmandoTodas(true)}>
              Apagar todas
            </button>
          )}
        </div>
      )}
      {apagarTodas.error && <p className="mb-2 text-xs text-erro">{apagarTodas.error.message}</p>}
      {apagarTodas.data && apagarTodas.data.em_andamento > 0 && (
        <p className="mb-2 text-xs text-tinta-suave">
          {apagarTodas.data.em_andamento === 1
            ? "1 pedido ainda está na fila ou rodando e ficou"
            : `${apagarTodas.data.em_andamento} pedidos ainda estão na fila ou rodando e ficaram`}{" "}
          (espere terminar para apagar).
        </p>
      )}
      <ul className="space-y-2">
        {lista.slice(0, 6).map((r) => (
          <Item key={r.id} r={r} titulos={titulos} codigo={codigo} />
        ))}
      </ul>
      {lista.length === 0 && <p className="text-sm text-tinta-suave">Nenhuma imagem ainda.</p>}
    </section>
  );
}
