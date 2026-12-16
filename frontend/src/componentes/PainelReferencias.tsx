import { usePode } from "../conta";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Sparkles, Trash2 } from "lucide-react";
import { useRef } from "react";
import { api, enviarFoto, type Esquemas, ou, type Referencia, urlFoto } from "../api/cliente";
import { chaves, useEditar, useEstadoIa, useReferencias } from "../dados";
import { btn } from "../estilo";

type Sugestao = Esquemas["Sugestao"];

const titulo = "mb-2 text-xs font-semibold uppercase tracking-wide text-tinta-suave";

/** Id da variação criada a partir da foto (um por foto: criar de novo atualiza a mesma). */
export const variacaoDaFoto = (id: number) => `foto-${id}`;

function Paleta({ cores }: { cores: Referencia["paleta"] }) {
  return (
    <div className="flex h-4 overflow-hidden rounded-md border border-linha" title="Paleta da foto (largura = quanto aparece)">
      {cores.map((c) => (
        <span key={c.cor} style={{ background: c.cor, flexGrow: Math.max(c.fracao, 0.04) }} title={`${c.cor} · ${Math.round(c.fracao * 100)}%`} />
      ))}
    </div>
  );
}

/** Amostras das cores que a variação vai usar (parede, piso, teto). */
function CoresDaVariacao({ v }: { v: Referencia["variacao"] }) {
  const itens = [
    ["Parede", v.cores?.parede],
    ["Piso", v.cores?.piso],
    ["Teto", v.cores?.teto],
  ].filter(([, c]) => c) as [string, string][];
  return (
    <div className="flex flex-wrap gap-2 text-xs text-tinta-suave">
      {itens.map(([nome, c]) => (
        <span key={nome} className="flex items-center gap-1">
          <span className="inline-block h-3 w-3 rounded-sm border border-linha" style={{ background: c }} />
          {nome}
        </span>
      ))}
      {Object.keys(v.cores?.moveis ?? {}).length > 0 && <span>+ cor de {Object.keys(v.cores!.moveis!).length} tipo(s) de móvel</span>}
    </div>
  );
}

function Foto({
  r,
  codigo,
  ia,
  aoAtivarVariacao,
}: {
  r: Referencia;
  codigo: string;
  ia: { visao: boolean; modelo: string } | undefined;
  aoAtivarVariacao: (nome: string) => void;
}) {
  const qc = useQueryClient();
  const editar = useEditar(codigo);
  const recarregar = () => qc.invalidateQueries({ queryKey: [...chaves.projeto(codigo), "referencias"] });
  const pode = usePode();
  const analisar = useMutation({
    mutationFn: () => ou(api.POST("/projetos/{codigo}/referencias/{id_}/analisar", { params: { path: { codigo, id_: r.id } } })),
    onSuccess: recarregar,
  });
  const apagar = useMutation({
    mutationFn: () => ou(api.DELETE("/projetos/{codigo}/referencias/{id_}", { params: { path: { codigo, id_: r.id } } })),
    onSuccess: recarregar,
  });
  const nome = variacaoDaFoto(r.id);
  const criarVariacao = () =>
    editar.mutate(
      (versao) =>
        ou(
          api.PUT("/projetos/{codigo}/comodos/{comodo}/variacoes/{nome}", {
            params: { path: { codigo, comodo: r.comodo, nome }, query: { versao } },
            body: { nome: r.variacao.nome, descricao: r.variacao.descricao, cores: r.variacao.cores },
          }),
        ),
      { onSuccess: () => aoAtivarVariacao(nome) },
    );
  const aplicar = (s: Sugestao) =>
    editar.mutate((versao) =>
      ou(
        api.PATCH("/projetos/{codigo}/comodos/{comodo}/moveis/{id_}", {
          params: { path: { codigo, comodo: r.comodo, id_: s.movel }, query: { versao } },
          body: { [s.campo]: s.valor },
        }),
      ),
    );
  const a = r.analise;
  const sugestoes = r.sugestoes ?? [];
  return (
    <li className="rounded-md border border-linha bg-superficie p-2 text-sm">
      <div className="flex gap-2">
        <a href={urlFoto(codigo, r.id)} target="_blank" rel="noreferrer" className="shrink-0" title="Abrir a foto">
          <img src={urlFoto(codigo, r.id)} alt={r.nome} className="h-20 w-28 rounded-md border object-cover" />
        </a>
        <div className="min-w-0 flex-1 space-y-1">
          <p className="truncate text-xs text-tinta-suave" title={r.nome}>
            {r.nome}
          </p>
          <Paleta cores={r.paleta} />
          <CoresDaVariacao v={r.variacao} />
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-1">
        <button className={btn("secundario", "xs")} disabled={editar.isPending} onClick={criarVariacao} title="Grava uma variação de cores do cômodo com estas cores e passa a usá-la (no 3D e nas imagens)">
          Criar variação parecida
        </button>
        <button
          className={btn("secundario", "xs")}
          disabled={!ia?.visao || !pode("ia") || analisar.isPending}
          onClick={() => analisar.mutate()}
          title={
            ia?.visao
              ? `Manda a foto para a IA (${ia.modelo}, API da Claude: serviço externo, custa por foto)`
              : "IA desligada: falta ANTHROPIC_API_KEY no .env da API"
          }
        >
          <Sparkles size={14} /> {analisar.isPending ? "Analisando…" : a ? "Analisar de novo" : "Analisar com IA"}
        </button>
        <button className={`${btn("fantasma", "xs")} text-erro`} disabled={apagar.isPending} onClick={() => apagar.mutate()} title="Tira a foto do projeto (a variação já criada fica)">
          <Trash2 size={14} />
        </button>
      </div>
      {!ia?.visao && !a && <p className="mt-1 text-xs text-tinta-suave">Análise por IA desligada: falta a chave da API no servidor.</p>}
      {analisar.isPending && <p className="mt-1 text-xs text-tinta-suave">A IA está olhando a foto (até 1 minuto)…</p>}
      {analisar.error && <p className="mt-1 text-xs text-erro">{analisar.error.message}</p>}
      {editar.error && <p className="mt-1 text-xs text-erro">{editar.error.message}</p>}
      {a && (
        <div className="mt-2 space-y-1 rounded-md bg-papel p-2 text-xs">
          <p>
            <b>{a.estilo}</b> — {a.descricao}
          </p>
          {a.materiais.length > 0 && <p className="text-tinta-suave">Materiais: {a.materiais.join(", ")}</p>}
          {a.moveis.length > 0 && (
            <ul className="list-disc pl-4 text-tinta-suave">
              {a.moveis.map((m, i) => (
                <li key={i}>{m.descricao}</li>
              ))}
            </ul>
          )}
          {sugestoes.length > 0 ? (
            <>
              <p className="pt-1 font-medium">Para ficar como a foto:</p>
              <ul className="space-y-1">
                {sugestoes.map((s) => (
                  <li key={`${s.movel}-${s.campo}`} className="flex items-center justify-between gap-2">
                    <span>
                      {s.nome_movel}: {s.campo === "pes" ? "pés" : s.campo} <b>{s.nome_valor}</b>
                    </span>
                    <button className={btn("secundario", "xs")} disabled={editar.isPending} onClick={() => aplicar(s)}>
                      Aplicar
                    </button>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="text-tinta-suave">Os móveis do cômodo já estão como os da foto (ou a foto não tem o mesmo tipo de móvel).</p>
          )}
        </div>
      )}
    </li>
  );
}

/**
 * Fotos de referência do cômodo (Pinterest, um quarto parecido): subir, ver a paleta, criar
 * uma variação de cores parecida (que passa a valer no 3D e nas imagens, para comparar) e, com
 * a IA ligada, ler estilo, materiais e móveis e aplicar as sugestões.
 */
export function PainelReferencias({ codigo, comodo, aoAtivarVariacao }: { codigo: string; comodo: string; aoAtivarVariacao: (nome: string) => void }) {
  const fotos = useReferencias(codigo, comodo);
  const ia = useEstadoIa().data;
  const qc = useQueryClient();
  const entrada = useRef<HTMLInputElement>(null);
  const subir = useMutation({
    mutationFn: async (arquivos: File[]) => {
      for (const f of arquivos) await enviarFoto(codigo, comodo, f);
    },
    onSettled: () => qc.invalidateQueries({ queryKey: [...chaves.projeto(codigo), "referencias"] }),
  });
  return (
    <section className="border-b border-linha p-3">
      <h2 className={titulo}>Fotos de referência</h2>
      <input
        ref={entrada}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        className="hidden"
        onChange={(e) => {
          const arquivos = [...(e.target.files ?? [])];
          e.target.value = "";
          if (arquivos.length) subir.mutate(arquivos);
        }}
      />
      <button className={`${btn("secundario", "sm")} mb-2 w-full`} disabled={subir.isPending} onClick={() => entrada.current?.click()}>
        <ImagePlus size={16} /> {subir.isPending ? "Subindo…" : "Subir foto (JPEG, PNG ou WebP)"}
      </button>
      {subir.error && <p className="mb-2 text-xs text-erro">{subir.error.message}</p>}
      {fotos.error && <p className="mb-2 text-xs text-erro">{fotos.error.message}</p>}
      <ul className="space-y-2">
        {(fotos.data ?? []).map((r) => (
          <Foto key={r.id} r={r} codigo={codigo} ia={ia} aoAtivarVariacao={aoAtivarVariacao} />
        ))}
      </ul>
      {fotos.data?.length === 0 && (
        <p className="text-xs text-tinta-suave">
          Nenhuma foto ainda. Suba uma foto de um ambiente que você gosta: o sistema tira as cores dela e cria uma variação parecida para comparar com o render.
        </p>
      )}
    </section>
  );
}
