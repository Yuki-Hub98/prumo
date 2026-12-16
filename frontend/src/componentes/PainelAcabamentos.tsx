import { useEffect, useRef, useState } from "react";
import {
  aplicarNasParedes,
  type Catalogo,
  comFaixa,
  type Comodo,
  daParede,
  type DeParede,
  type Faixa,
  faixaDe,
  type Forro,
  novoForro,
  novoRevestimento,
  type Piso,
  quero,
} from "../acabamentos";
import { api, type Medida, ou, type PavimentoTela } from "../api/cliente";
import { useAcabamentos, useCatalogoAcabamentos, useEditar, useProjeto } from "../dados";
import { opcao } from "../estilo";
import { formatar, type Unidade } from "../unidades";
import { CampoMedida } from "./CampoMedida";
import { SeletorCor } from "./SeletorCor";

const titulo = "mb-2 text-xs font-semibold uppercase tracking-wide text-tinta-suave";
const nota = "text-xs text-tinta-suave";

type Campos = { revestimento_piso?: Piso | null; revestimentos?: DeParede[] | null; forro?: Forro | null };

/** Espera depois da última mudança antes de mandar (arrastar a cor vira um passo só). */
const ESPERA_MS = 500;

/** Cômodo com as mudanças que ainda vão para a API já valendo na tela. */
function useCampos(codigo: string, pavimento: string, comodo: string) {
  const projeto = useProjeto(codigo).data?.projeto;
  const salvo = projeto?.pavimentos?.find((p) => p.id === pavimento)?.comodos?.find((c) => c.id === comodo) as Comodo | undefined;
  const editar = useEditar(codigo);
  const [local, setLocal] = useState<Campos>({});
  const espera = useRef<{ campos: Campos; timer: ReturnType<typeof setTimeout> } | null>(null);
  const enviar = useRef(() => {});
  enviar.current = () => {
    const campos = espera.current?.campos;
    if (!campos) return;
    clearTimeout(espera.current!.timer);
    espera.current = null;
    editar.mutate(
      (versao) =>
        ou(
          api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/comodos/{id_}", {
            params: { path: { codigo, pavimento, id_: comodo }, query: { versao } },
            body: { campos: campos as Record<string, unknown> },
          }),
        ),
      // deu erro: volta ao que está salvo, a não ser que já haja outra mudança esperando
      { onError: () => !espera.current && setLocal({}) },
    );
  };
  // o projeto salvo chegou e nada mais espera: a tela passa a mostrar o dele
  useEffect(() => {
    if (!espera.current && !editar.isPending) setLocal({});
  }, [salvo, editar.isPending]);
  useEffect(() => () => enviar.current(), []); // saiu da aba com mudança esperando: manda já

  const mudar = (campos: Campos) => {
    setLocal((l) => ({ ...l, ...campos }));
    if (espera.current) clearTimeout(espera.current.timer);
    espera.current = {
      campos: { ...espera.current?.campos, ...campos },
      timer: setTimeout(() => enviar.current(), ESPERA_MS),
    };
  };
  return { c: salvo ? { ...salvo, ...local } : undefined, mudar, erro: editar.error };
}

function Opcoes<T extends string>({ itens, valor, aoMudar, rotulo }: { itens: [T, string][]; valor: T | null; aoMudar: (v: T) => void; rotulo: string }) {
  return (
    <div className="flex flex-wrap gap-1 py-1" role="group" aria-label={rotulo}>
      {itens.map(([id, nome]) => (
        <button key={id} type="button" aria-pressed={id === valor} className={`px-2 py-0.5 text-xs ${opcao(id === valor)}`} onClick={() => aoMudar(id)}>
          {nome}
        </button>
      ))}
    </div>
  );
}

function Cores({ rotulo, cor, cores, aoMudar, limpar }: { rotulo: string; cor: string; cores: string[]; aoMudar: (c: string | null) => void; limpar?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2 py-1 text-sm">
      <span className="text-tinta-suave">{rotulo}</span>
      <span className="flex items-center gap-1">
        {cores.map((x) => (
          <button
            key={x}
            type="button"
            title={x}
            aria-label={`${rotulo} ${x}`}
            className={`h-5 w-5 rounded-sm border ${x.toLowerCase() === cor.toLowerCase() ? "border-tinta ring-1 ring-tinta" : "border-linha-forte"}`}
            style={{ background: x }}
            onClick={() => aoMudar(x)}
          />
        ))}
        {limpar && (
          <button type="button" className={`${nota} hover:underline`} onClick={() => aoMudar(null)}>
            Padrão
          </button>
        )}
        <SeletorCor valor={cor} rotulo={rotulo} usadas={cores} aoMudar={aoMudar} />
      </span>
    </div>
  );
}

function Escolha({ rotulo, valor, vazio, itens, aoMudar }: { rotulo: string; valor: string; vazio: string; itens: [string, string][]; aoMudar: (v: string) => void }) {
  return (
    <label className="flex items-center justify-between gap-2 py-1 text-sm">
      <span className="text-tinta-suave">{rotulo}</span>
      <select className="min-w-0 rounded-md border text-sm" value={valor} onChange={(e) => aoMudar(e.target.value)}>
        <option value="">{vazio}</option>
        {itens.map(([id, nome]) => (
          <option key={id} value={id}>
            {nome}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Tamanho, cor, rejunte, acabamento e jeito de assentar de um piso ou cerâmica. */
function Peca<T extends Piso>({ r, cat, unidade, aoMudar }: { r: T; cat: Catalogo; unidade: Unidade; aoMudar: (r: T) => void }) {
  const tipo = cat.revestimentos[r.tipo];
  const [outro, setOutro] = useState(false);
  const por = (campos: Partial<Piso>) => {
    const novo: Record<string, unknown> = { ...r, ...campos };
    for (const k of Object.keys(novo)) if (novo[k] === null || novo[k] === undefined) delete novo[k];
    aoMudar(novo as T);
  };
  const cor = r.cor ?? tipo.cor;
  const chave = r.comprimento && r.largura ? `${r.comprimento.valor}x${r.largura.valor}` : null;
  const tamanhos = (tipo.tamanhos ?? []).map(([c, l]) => [`${c}x${l}`, `${formatar(l, unidade, false)} × ${formatar(c, unidade, false)}`] as [string, string]);
  const naLista = tamanhos.some(([id]) => id === chave);
  return (
    <>
      {tamanhos.length > 0 && (
        <>
          <p className={nota}>Tamanho da peça ({unidade})</p>
          <Opcoes
            rotulo="Tamanho da peça"
            itens={[...tamanhos, ["outro", "Outro"]]}
            valor={outro || !naLista ? "outro" : chave}
            aoMudar={(v) => {
              setOutro(v === "outro");
              if (v === "outro") return;
              const [c, l] = v.split("x").map(Number);
              por({ comprimento: quero(c), largura: quero(l) });
            }}
          />
          {(outro || !naLista) && (
            <>
              <CampoMedida rotulo="Comprimento da peça" medida={r.comprimento} unidade={unidade} aoSalvar={(m: Medida) => por({ comprimento: m })} />
              <CampoMedida rotulo="Largura da peça" medida={r.largura} unidade={unidade} aoSalvar={(m: Medida) => por({ largura: m })} />
            </>
          )}
        </>
      )}
      <Cores rotulo="Cor" cor={cor} cores={tipo.cores} aoMudar={(x) => por({ cor: x })} />
      {tipo.desenho === "placa" && (
        <Cores rotulo="Rejunte" cor={r.rejunte ?? "#A8A49C"} cores={["#FFFFFF", "#BDB7AC", "#6E6A66", "#2E2B29"]} limpar={!!r.rejunte} aoMudar={(x) => por({ rejunte: x })} />
      )}
      <p className={nota}>Brilho</p>
      <Opcoes
        rotulo="Brilho"
        itens={[["polido", "Polido"], ["acetinado", "Acetinado"], ["fosco", "Fosco"]]}
        valor={r.acabamento ?? tipo.acabamento ?? null}
        aoMudar={(acabamento) => por({ acabamento })}
      />
      {tipo.desenho !== "liso" && (
        <>
          <p className={nota}>Assentamento</p>
          <Opcoes
            rotulo="Assentamento"
            itens={[["reto", "Reto"], ["amarrado", "Amarrado"], ["diagonal", "Diagonal"]]}
            valor={r.assentamento ?? tipo.assentamento ?? null}
            aoMudar={(assentamento) => por({ assentamento })}
          />
          <label className="flex items-center gap-2 py-1 text-sm">
            <input type="checkbox" className="accent-tinta" checked={!!r.girar} onChange={(e) => por({ girar: e.target.checked || undefined })} />
            Virar as peças 90°
          </label>
          <label className="flex items-center justify-between gap-2 py-1 text-sm" title="Está no rótulo da caixa; sem ele, a conta usa uma estimativa">
            <span className="text-tinta-suave">m² por caixa (do rótulo)</span>
            <input
              key={r.caixa_m2 ?? ""}
              inputMode="decimal"
              aria-label="m² por caixa"
              className="w-16 rounded-md border px-1 text-right"
              placeholder="auto"
              defaultValue={r.caixa_m2 ? String(r.caixa_m2).replace(".", ",") : ""}
              onBlur={(e) => {
                const n = Number(e.target.value.trim().replace(",", "."));
                const novo = n > 0 && n <= 20 ? n : undefined;
                if (novo !== (r.caixa_m2 ?? undefined)) por({ caixa_m2: novo });
              }}
            />
          </label>
        </>
      )}
    </>
  );
}

const tiposDe = (cat: Catalogo, onde: "piso" | "parede"): [string, string][] =>
  Object.entries(cat.revestimentos)
    .filter(([, t]) => !t.onde || t.onde.includes(onde))
    .map(([id, t]) => [id, t.nome]);

const BORDAS: [NonNullable<Forro["borda"]>, string][] = [
  ["simples", "Reto na parede"],
  ["tabica", "Tabica (vão de sombra)"],
  ["sanca", "Sanca com luz"],
];

function SecaoParedes({ lista, paredes, cat, unidade, aoMudar }: { lista: DeParede[] | null | undefined; paredes: string[]; cat: Catalogo; unidade: Unidade; aoMudar: (l: DeParede[] | null) => void }) {
  const [marcadas, setMarcadas] = useState<string[]>(paredes);
  const escolhidas = marcadas.filter((p) => paredes.includes(p));
  const atual = escolhidas.map((p) => daParede(lista, p)).find((r) => r) ?? null;
  // sem contar de qual parede é cada um
  const iguais = new Set(escolhidas.map((p) => JSON.stringify({ ...daParede(lista, p), parede: null })));
  const [outra, setOutra] = useState(false);
  const aplicar = (mudar: (antes: DeParede | null) => DeParede | null) => aoMudar(aplicarNasParedes(lista, paredes, escolhidas, mudar));
  const todas = escolhidas.length === paredes.length;
  return (
    <section className="border-b border-linha p-3">
      <h2 className={titulo}>Paredes</h2>
      <p className={nota}>Escolha em quais paredes mexer (as com ● já têm revestimento):</p>
      <div className="flex flex-wrap gap-1 py-1">
        <button type="button" aria-pressed={todas} className={`px-2 py-0.5 text-xs ${opcao(todas)}`} onClick={() => setMarcadas(todas ? [] : paredes)}>
          Todas
        </button>
        {paredes.map((p) => {
          const sim = escolhidas.includes(p) && !todas;
          return (
            <button
              key={p}
              type="button"
              aria-pressed={escolhidas.includes(p)}
              className={`px-2 py-0.5 text-xs ${opcao(sim)}`}
              // saindo de "Todas", o clique fica só com aquela parede
              onClick={() => setMarcadas(todas ? [p] : sim ? escolhidas.filter((x) => x !== p) : [...escolhidas, p])}
            >
              {daParede(lista, p) && "● "}
              {p}
            </button>
          );
        })}
      </div>
      {iguais.size > 1 && (
        <p className="rounded-md bg-aviso-fundo px-2 py-1 text-xs text-aviso">
          Estas paredes não estão iguais: o que mudar aqui vale para todas. Para mexer em uma só, clique no nome dela.
        </p>
      )}
      {escolhidas.length > 0 && (
        <Escolha
          rotulo="Revestimento"
          valor={atual?.tipo ?? ""}
          vazio="Só pintura"
          itens={tiposDe(cat, "parede")}
          aoMudar={(v) => aplicar((antes) => (v ? novoRevestimento<DeParede>(cat, v, antes) : null))}
        />
      )}
      {atual && (
        <>
          <p className={nota}>Altura</p>
          <Opcoes<Faixa>
            rotulo="Altura do revestimento"
            itens={[
              ["toda", "Até o teto"],
              ["meia", `Até ${formatar(1500, unidade)}`],
              ["faixa", `Faixa de ${formatar(900, unidade, false)} a ${formatar(1500, unidade)}`],
              ["outra", "Outra"],
            ]}
            valor={outra ? "outra" : faixaDe(atual)}
            aoMudar={(f) => {
              setOutra(f === "outra");
              if (f !== "outra") aplicar((antes) => comFaixa(antes ?? atual, f));
            }}
          />
          {(outra || faixaDe(atual) === "outra") && (
            <>
              <CampoMedida rotulo="Começa a (do piso)" medida={atual.de} unidade={unidade} aoSalvar={(de: Medida) => aplicar((a) => ({ ...(a ?? atual), de }))} />
              <CampoMedida rotulo="Termina a (do piso)" medida={atual.ate} unidade={unidade} aoSalvar={(ate: Medida) => aplicar((a) => ({ ...(a ?? atual), ate }))} />
            </>
          )}
          <Peca
            key={atual.tipo}
            r={atual}
            cat={cat}
            unidade={unidade}
            // cada parede guarda a altura dela; a peça é a mesma em todas as escolhidas
            aoMudar={(r) =>
              aplicar((antes) => {
                const { de: _d, ate: _a, ...peca } = r;
                const { de, ate } = antes ?? r;
                return { ...peca, ...(de ? { de } : {}), ...(ate ? { ate } : {}) };
              })
            }
          />
        </>
      )}
    </section>
  );
}

const num = (v: number, casas = 1) => v.toLocaleString("pt-BR", { maximumFractionDigits: casas, minimumFractionDigits: casas });

/** Piso, paredes revestidas e forro do cômodo. Vale para o projeto (entra no rascunho, com
 * Desfazer); a cor pintada numa variação da aba Cores aparece por cima. */
export function PainelAcabamentos({ codigo, pavimento, comodo, geometria, unidade, pintados }: {
  codigo: string;
  pavimento: string;
  comodo: string;
  geometria: PavimentoTela;
  unidade: Unidade;
  /** A variação ativa pinta o piso ou o teto por cima. */
  pintados: { piso: boolean; teto: boolean };
}) {
  const cat = useCatalogoAcabamentos().data;
  const { c, mudar, erro } = useCampos(codigo, pavimento, comodo);
  if (!cat || !c) return null;
  const nome = geometria.comodos.find((x) => x.id === comodo)?.nome ?? comodo;
  const piso = c.revestimento_piso;
  const forro = c.forro;
  const tipoForro = forro ? cat.forros[forro.tipo] : null;
  const porForro = (campos: Partial<Forro>) => {
    const novo = { ...forro!, ...campos };
    if (!novo.cor) delete novo.cor;
    mudar({ forro: novo });
  };
  const porCima = (o: string) => (
    <p className="rounded-md bg-aviso-fundo px-2 py-1 text-xs text-aviso">
      A variação ativa pinta {o}: a cor dela aparece por cima. Para ver a cor daqui, limpe {o} na aba Cores.
    </p>
  );
  return (
    <>
      <section className="border-b border-linha p-3">
        <h2 className={titulo}>Piso · {nome}</h2>
        <Escolha
          rotulo="Tipo"
          valor={piso?.tipo ?? ""}
          vazio={c.piso ? `Como no texto: ${c.piso}` : "Padrão do cômodo"}
          itens={tiposDe(cat, "piso")}
          aoMudar={(v) => mudar({ revestimento_piso: v ? novoRevestimento<Piso>(cat, v) : null })}
        />
        {piso && pintados.piso && porCima("o piso")}
        {piso && <Peca key={piso.tipo} r={piso} cat={cat} unidade={unidade} aoMudar={(r) => mudar({ revestimento_piso: r })} />}
      </section>
      <SecaoParedes key={comodo} lista={c.revestimentos} paredes={c.paredes} cat={cat} unidade={unidade} aoMudar={(revestimentos) => mudar({ revestimentos })} />
      <section className="border-b border-linha p-3">
        <h2 className={titulo}>Forro</h2>
        <Escolha
          rotulo="Tipo"
          valor={forro?.tipo ?? ""}
          vazio="Normal (laje pintada)"
          itens={Object.entries(cat.forros).map(([id, f]) => [id, f.nome])}
          aoMudar={(v) => mudar({ forro: v ? novoForro(cat, v) : null })}
        />
        {forro && tipoForro && (
          <>
            {pintados.teto && porCima("o teto")}
            {forro.tipo === "gesso" && (
              <Opcoes rotulo="Borda do gesso" itens={BORDAS} valor={forro.borda ?? "simples"} aoMudar={(borda) => porForro({ borda })} />
            )}
            <CampoMedida rotulo="Desce do teto" medida={forro.rebaixo} unidade={unidade} aoSalvar={(rebaixo: Medida) => porForro({ rebaixo })} />
            <Cores rotulo="Cor" cor={forro.cor ?? tipoForro.cor} cores={tipoForro.cores} aoMudar={(x) => porForro({ cor: x })} />
            {(tipoForro.reguas?.length ?? 0) > 0 && (
              <>
                <p className={nota}>
                  Largura da {forro.tipo === "ripado" ? "ripa" : "régua"} ({unidade})
                </p>
                <Opcoes
                  rotulo="Largura da régua"
                  itens={tipoForro.reguas!.map((r) => [String(r), formatar(r, unidade, false)])}
                  valor={String(forro.regua?.valor ?? tipoForro.regua)}
                  aoMudar={(v) => porForro({ regua: quero(Number(v)) })}
                />
                <label className="flex items-center gap-2 py-1 text-sm">
                  <input type="checkbox" className="accent-tinta" checked={!!forro.girar} onChange={(e) => porForro({ girar: e.target.checked })} />
                  Réguas no outro sentido
                </label>
              </>
            )}
            <p className={nota}>No 3D, ligue o botão Teto (ou entre na Imersão) para ver o forro.</p>
          </>
        )}
      </section>
      {erro && <p className="p-3 text-sm text-erro">{erro.message}</p>}
      <Compras codigo={codigo} pavimento={pavimento} />
    </>
  );
}

/** O que comprar de piso, revestimento e forro no andar, com a sobra dos cortes. */
export function Compras({ codigo, pavimento }: { codigo: string; pavimento: string }) {
  const q = useAcabamentos(codigo, pavimento).data;
  return (
    <section className="p-3">
      <h2 className={titulo}>O que comprar no andar</h2>
      {q && q.compras.length === 0 && <p className={nota}>Escolha um piso, cerâmica ou forro e a conta aparece aqui.</p>}
      {q && q.compras.length > 0 && (
        <>
          {q.preliminar && <p className="mb-2 rounded-md bg-aviso-fundo px-2 py-1 text-xs text-aviso">Há medidas "chute": confira antes de comprar.</p>}
          <table className="w-full text-sm">
            <tbody>
              {q.compras.map((x, i) => (
                <tr key={i} className="border-t border-linha align-top">
                  <td className="py-1 pr-2">
                    <span className="inline-block h-4 w-6 rounded-md border border-linha-forte align-middle" style={{ background: x.cor }} title={x.cor} />
                  </td>
                  <td className="py-1">
                    <b>{x.produto}</b>
                    <div className={nota}>
                      {(x.onde ?? []).join(", ")} · {num(x.area_m2 ?? 0)} m² no lugar
                    </div>
                  </td>
                  <td className="py-1 text-right text-xs whitespace-nowrap">
                    <div className="font-medium">{num(x.comprar_m2 ?? 0)} m²</div>
                    {x.caixas != null && (
                      <div title={`${x.pecas} peças; ${num(x.caixa_m2 ?? 0, 2)} m² por caixa${x.caixa_estimada ? " (estimativa: confira no rótulo)" : ""}`}>
                        {x.caixa_estimada ? "~" : ""}
                        {x.caixas} {x.caixas === 1 ? "caixa" : "caixas"}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={`mt-2 ${nota}`}>
            À direita, já com a sobra dos cortes. "~" = caixa estimada: ponha o m² do rótulo para a conta certa. Sai também na planilha de medidas (Exportar).
          </p>
        </>
      )}
    </section>
  );
}
