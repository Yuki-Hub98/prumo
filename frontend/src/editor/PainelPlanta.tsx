import { usePode } from "../conta";
import { EscolhaOrigem } from "../componentes/Origem";
import { btn } from "../estilo";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, ou, type Medida, type PavimentoTela } from "../api/cliente";
import { BookmarkPlus, Box } from "lucide-react";
import { CampoMedida } from "../componentes/CampoMedida";
import { type AberturaDetalhe, EditarDetalheAbertura, type ParedeDetalhe } from "../componentes/EditarDetalheAbertura";
import { useCatalogoAberturas, useEditar, useModelosAberturas, useProjeto } from "../dados";
import { formatar, paraMm, type Origem, type Unidade } from "../unidades";
import type { Item } from "../componentes/Planta";
import { paraId, proximoId, type Pt } from "./geometria";
import { caixa, dentro, lugarLivre, meio } from "./luz";

const botao = btn("secundario", "xs");
const perigo = "rounded-md border border-erro px-2 py-0.5 text-sm text-erro hover:bg-erro-fundo disabled:opacity-45";

const TIPOS_COMODO = [
  "quarto", "sala", "cozinha", "banheiro", "lavabo", "area_servico", "escritorio", "corredor",
  "varanda", "garagem", "outro",
] as const; // prettier-ignore
const TIPOS_INSTALACAO = {
  tomada: "Tomada",
  interruptor: "Interruptor",
  ponto_luz: "Ponto de luz",
  agua_fria: "Água fria",
  agua_quente: "Água quente",
  esgoto: "Esgoto",
  ralo: "Ralo",
  gas: "Gás",
} as const;
type TipoInstalacao = keyof typeof TIPOS_INSTALACAO;

function Caixa({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section className="border-b border-linha p-3">
      <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-tinta-suave">{titulo}</h2>
      {children}
    </section>
  );
}

/** Medida nova (valor + origem obrigatória). Devolve ``null`` enquanto incompleta. */
function NovaMedida({
  rotulo,
  unidade,
  aoMudar,
  inicial = "",
}: {
  rotulo: string;
  unidade: Unidade;
  aoMudar: (m: Medida | null) => void;
  inicial?: string;
}) {
  const [texto, setTexto] = useState(inicial);
  const [origem, setOrigem] = useState<Origem | null>(null);
  const avisar = (t: string, o: Origem | null) => {
    const mm = paraMm(t, unidade);
    aoMudar(mm !== null && o !== null ? { valor: mm, origem: o } : null);
  };
  return (
    <div className="py-1 text-sm">
      <label className="flex items-center gap-2">
        <span className="w-28 text-tinta-suave">{rotulo}</span>
        <input
          className="w-20 rounded-md border px-1"
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value);
            avisar(e.target.value, origem);
          }}
        />
        <span className="text-tinta-suave">{unidade}</span>
      </label>
      <div className="mt-1 ml-28 pl-2">
        <EscolhaOrigem
          rotulo={null}
          valor={origem}
          aoEscolher={(o) => {
            setOrigem(o);
            avisar(texto, o);
          }}
        />
      </div>
    </div>
  );
}

type Props = {
  codigo: string;
  pavimento: string;
  geometria: PavimentoTela;
  unidade: Unidade;
  item: Item | null;
  aoItem: (i: Item | null) => void;
  desenhando: boolean;
  aoDesenhar: (sim: boolean, espessura?: Medida) => void;
  escolhendo: string[] | null;
  aoEscolher: (paredes: string[] | null) => void;
};

/** Painel lateral do editor de planta: muda conforme o que está selecionado. */
export function PainelPlanta(props: Props) {
  const { codigo, pavimento, item } = props;
  const projeto = useProjeto(codigo).data;
  const pav = projeto?.projeto.pavimentos.find((p) => p.id === pavimento);
  const editar = useEditar(codigo);
  if (!pav) return null;
  const base = { codigo, pavimento };
  const fazer = (f: (versao: number) => Promise<unknown>, depois?: () => void) =>
    editar.mutate((v) => f(v) as never, { onSuccess: depois });
  const unicoAndar = (projeto?.projeto.pavimentos.length ?? 1) <= 1;
  const ctx = { ...props, pav, base, fazer, ocupado: editar.isPending, unicoAndar };

  return (
    <>
      {editar.error && <p className="border-b border-erro bg-erro-fundo p-2 text-sm text-erro">{editar.error.message}</p>}
      {!item && <Ferramentas {...ctx} />}
      {item?.tipo === "parede" && <PainelParede key={item.id} {...ctx} id={item.id} />}
      {item?.tipo === "abertura" && <PainelAbertura key={item.id} {...ctx} id={item.id} />}
      {item?.tipo === "instalacao" && <PainelInstalacao key={item.id} {...ctx} id={item.id} />}
      {item?.tipo === "comodo" && <PainelComodo key={item.id} {...ctx} id={item.id} />}
    </>
  );
}

type Pav = NonNullable<ReturnType<typeof useProjeto>["data"]>["projeto"]["pavimentos"][number];
type Ctx = Props & {
  pav: Pav;
  base: { codigo: string; pavimento: string };
  fazer: (f: (versao: number) => Promise<unknown>, depois?: () => void) => void;
  ocupado: boolean;
  /** O projeto só tem este andar (não dá para remover). */
  unicoAndar: boolean;
};

// ------------------------------------------------------------------ sem seleção

function Ferramentas({ pav, unidade, base, fazer, ocupado, desenhando, aoDesenhar, escolhendo, aoEscolher, unicoAndar }: Ctx) {
  const [espessura, setEspessura] = useState<Medida | null>(null);
  const [nome, setNome] = useState("");
  const [tipo, setTipo] = useState<(typeof TIPOS_COMODO)[number]>("quarto");

  return (
    <>
      <Caixa titulo="Desenhar paredes">
        {desenhando ? (
          <>
            <p className="mb-2 text-sm text-tinta-suave">
              Clique no primeiro canto, aponte o lado com o mouse, digite o comprimento e dê Enter (ou
              clique no outro canto). Gruda nos cantos existentes e alinha reto. Botão direito termina a
              sequência.
            </p>
            <button className={botao} onClick={() => aoDesenhar(false)}>
              Parar de desenhar
            </button>
          </>
        ) : (
          <>
            <NovaMedida rotulo="Espessura" unidade={unidade} inicial={unidade === "cm" ? "15" : ""} aoMudar={setEspessura} />
            <button className={`${botao} mt-1`} disabled={!espessura} onClick={() => aoDesenhar(true, espessura!)}>
              Começar a desenhar
            </button>
          </>
        )}
      </Caixa>

      <Caixa titulo="Novo cômodo">
        {escolhendo === null ? (
          <button className={botao} onClick={() => aoEscolher([])}>
            Escolher as paredes…
          </button>
        ) : (
          <div className="flex flex-col gap-1 text-sm">
            <p className="text-tinta-suave">
              Clique nas paredes que fecham o cômodo, em volta dele ({escolhendo.length} escolhidas
              {escolhendo.length ? `: ${escolhendo.join(", ")}` : ""}).
            </p>
            <input className="rounded-md border px-1" placeholder="Nome (ex.: Cozinha)" value={nome} onChange={(e) => setNome(e.target.value)} />
            <select className="rounded-md border" value={tipo} onChange={(e) => setTipo(e.target.value as typeof tipo)}>
              {TIPOS_COMODO.map((t) => (
                <option key={t} value={t}>
                  {t.replace("_", " ")}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <button
                className={botao}
                disabled={!nome.trim() || escolhendo.length < 3 || ocupado}
                onClick={() =>
                  fazer(
                    (versao) =>
                      ou(
                        api.POST("/projetos/{codigo}/pavimentos/{pavimento}/comodos", {
                          params: { path: base, query: { versao } },
                          body: { comodo: { id: paraId(nome) || proximoId("comodo-", []), nome: nome.trim(), tipo, paredes: escolhendo } },
                        }),
                      ),
                    () => {
                      aoEscolher(null);
                      setNome("");
                    },
                  )
                }
              >
                Criar cômodo
              </button>
              <button className={botao} onClick={() => aoEscolher(null)}>
                Cancelar
              </button>
            </div>
          </div>
        )}
      </Caixa>

      <Caixa titulo={`Pavimento ${pav.nome ?? pav.id}`}>
        {(["pe_direito", "rodape"] as const).map((campo) => (
          <CampoMedida
            key={campo}
            rotulo={campo === "pe_direito" ? "Pé-direito" : "Rodapé"}
            medida={pav[campo]}
            unidade={unidade}
            ocupado={ocupado}
            aoSalvar={(m) =>
              fazer((versao) =>
                ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}", { params: { path: base, query: { versao } }, body: { [campo]: m } })),
              )
            }
          />
        ))}
        <p className="mt-2 text-xs text-tinta-suave">
          Clique numa parede, porta, janela, tomada ou cômodo para editar; a luz do teto fica no cômodo. Arraste os cantos (quadradinhos)
          para mover paredes, ou clique num canto e use as setas: 1 cm por toque, Shift 10 cm, Alt 1 mm
          (grava quando você para; Esc desiste). Se uma parede ficar torta, a planta pergunta se alinha a outra ponta.
        </p>
        <RemoverAndar pav={pav} sozinho={unicoAndar} base={base} fazer={fazer} ocupado={ocupado} />
      </Caixa>
    </>
  );
}

/** Remover o andar aberto, com confirmação na tela; com paredes ou cômodos, vai tudo junto
 * (inclusive os móveis). O único andar do projeto não sai. Entra no rascunho: dá para desfazer. */
function RemoverAndar({
  pav,
  sozinho,
  base,
  fazer,
  ocupado,
}: Pick<Ctx, "pav" | "base" | "fazer" | "ocupado"> & { sozinho: boolean }) {
  const [confirmar, setConfirmar] = useState(false);
  if (sozinho) return null;
  const cheio = (pav.paredes?.length ?? 0) + (pav.comodos?.length ?? 0) > 0;
  return confirmar ? (
    <div className="mt-2 rounded-md border border-erro bg-erro-fundo p-2 text-xs text-erro">
      Remover o andar "{pav.nome ?? pav.id}"
      {cheio && `, com ${pav.comodos?.length ?? 0} cômodo(s) e ${pav.paredes?.length ?? 0} parede(s) (e os móveis)`}?
      <div className="mt-1 flex gap-2">
        <button
          className={btn("perigo", "xs")}
          disabled={ocupado}
          onClick={() =>
            fazer((versao) =>
              ou(
                api.DELETE("/projetos/{codigo}/pavimentos/{pavimento}", {
                  params: { path: base, query: { versao, cascata: cheio } },
                }),
              ),
            )
          }
        >
          Remover
        </button>
        <button className="rounded-md border border-erro bg-superficie px-2 py-0.5" onClick={() => setConfirmar(false)}>
          Cancelar
        </button>
      </div>
    </div>
  ) : (
    <button className="mt-2 text-xs text-erro hover:underline" onClick={() => setConfirmar(true)}>
      Remover este andar
    </button>
  );
}

// ------------------------------------------------------------------ parede

function PainelParede({ id, pav, unidade, base, fazer, ocupado, aoItem }: Ctx & { id: string }) {
  const p = pav.paredes?.find((x) => x.id === id);
  const [corte, setCorte] = useState("");
  const [cascata, setCascata] = useState(false);
  const [novo, setNovo] = useState<"porta" | "janela" | "instalacao" | null>(null);
  if (!p) return null;
  const comp = Math.round(Math.hypot(p.fim[0] - p.inicio[0], p.fim[1] - p.inicio[1]));
  const caminho = { ...base, id_: id };
  const aberturas = (pav.aberturas ?? []).filter((a) => a.parede === id);

  return (
    <Caixa titulo={`Parede ${id}`}>
      <p className="mb-1 text-sm text-tinta-suave">
        Comprimento {formatar(comp, unidade)} · lados: {p.lado_a} | {p.lado_b}
      </p>
      <CampoMedida
        rotulo="Espessura"
        medida={p.espessura}
        unidade={unidade}
        ocupado={ocupado}
        aoSalvar={(m) =>
          fazer((versao) =>
            ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/paredes/{id_}", { params: { path: caminho, query: { versao } }, body: { campos: { espessura: m } } })),
          )
        }
      />
      {aberturas.length > 0 && (
        <p className="text-xs text-tinta-suave">
          nela:{" "}
          {aberturas.map((a) => (
            <button key={a.id} className="mr-1 link" onClick={() => aoItem({ tipo: "abertura", id: a.id })}>
              {a.id}
            </button>
          ))}
        </p>
      )}
      <div className="mt-2 flex flex-wrap gap-1">
        <button className={botao} onClick={() => setNovo("porta")}>+ Porta</button>
        <button className={botao} onClick={() => setNovo("janela")}>+ Janela</button>
        <button className={botao} onClick={() => setNovo("instalacao")}>+ Tomada/ponto</button>
      </div>
      {novo === "instalacao" && <NovaInstalacao {...{ id, pav, unidade, base, fazer, ocupado, aoItem }} aoFim={() => setNovo(null)} />}
      {(novo === "porta" || novo === "janela") && (
        <NovaAbertura tipo={novo} parede={p} {...{ pav, unidade, base, fazer, ocupado, aoItem }} aoFim={() => setNovo(null)} />
      )}
      <form
        className="mt-3 flex items-center gap-1 text-sm"
        onSubmit={(e) => {
          e.preventDefault();
          const mm = paraMm(corte, unidade);
          if (mm === null) return;
          fazer((versao) =>
            ou(
              api.POST("/projetos/{codigo}/pavimentos/{pavimento}/paredes/{id_}/dividir", {
                params: { path: caminho, query: { versao } },
                body: { distancia: mm, novo_id: proximoId("p", (pav.paredes ?? []).map((w) => w.id)) },
              }),
            ),
          );
        }}
      >
        <span className="text-tinta-suave">Dividir a</span>
        <input className="w-16 rounded-md border px-1" value={corte} onChange={(e) => setCorte(e.target.value)} />
        <span className="text-tinta-suave">{unidade} do início</span>
        <button className={botao} disabled={paraMm(corte, unidade) === null || ocupado}>Ok</button>
      </form>
      <div className="mt-3 flex items-center gap-2 text-sm">
        <button
          className={perigo}
          disabled={ocupado}
          onClick={() =>
            fazer(
              (versao) =>
                ou(api.DELETE("/projetos/{codigo}/pavimentos/{pavimento}/paredes/{id_}", { params: { path: caminho, query: { versao, cascata } } })),
              () => aoItem(null),
            )
          }
        >
          Remover parede
        </button>
        <label className="flex items-center gap-1 text-xs text-tinta-suave">
          <input type="checkbox" checked={cascata} onChange={(e) => setCascata(e.target.checked)} />
          Levar junto portas/janelas e tirar dos cômodos
        </label>
      </div>
    </Caixa>
  );
}

function NovaAbertura({
  tipo,
  parede,
  pav,
  unidade,
  base,
  fazer,
  ocupado,
  aoItem,
  aoFim,
}: Pick<Ctx, "pav" | "unidade" | "base" | "fazer" | "ocupado" | "aoItem"> & {
  tipo: "porta" | "janela";
  parede: Pav["paredes"] extends (infer P)[] | undefined ? P : never;
  aoFim: () => void;
}) {
  const cat = useCatalogoAberturas().data;
  const cliente = useQueryClient();
  const modelos = (tipo === "porta" ? cat?.portas : cat?.janelas) ?? [];
  const meus = (useModelosAberturas().data ?? []).filter((x) => x.tipo === tipo);
  const [modelo, setModelo] = useState("");
  // "meu:<código>": um modelo próprio — tudo vem dele, só a posição é perguntada
  const meu = modelo.startsWith("meu:") ? meus.find((x) => `meu:${x.codigo}` === modelo) : undefined;
  const apagarMeu = useMutation({
    mutationFn: (c: string) => ou(api.DELETE("/modelos-aberturas/{codigo_modelo}", { params: { path: { codigo_modelo: c } } })),
    onSuccess: () => {
      setModelo("");
      cliente.invalidateQueries({ queryKey: ["modelos-aberturas"] });
    },
  });
  const escolhido = modelos.find((x) => x.id === modelo) as
    | {
        nome: string; largura: number; altura: number; peitoril?: number; folha?: Folha; estilo?: Estilo;
        abertura?: TipoJanela; folhas?: number; veneziana?: boolean; pivo?: number | null; guarnicao?: number | null;
      } // prettier-ignore
    | undefined;
  const [m, setM] = useState<Record<string, Medida | null>>({});
  const [folha, setFolha] = useState<Folha>("giro");
  const [estilo, setEstilo] = useState<Estilo>("lisa");
  const [abertura, setAbertura] = useState<TipoJanela>("correr");
  const [folhas, setFolhas] = useState(2);
  const [veneziana, setVeneziana] = useState(false);
  const lados = [parede.lado_a, parede.lado_b];
  const [abrePara, setAbrePara] = useState(lados.find((l) => l !== "externo") ?? lados[0]);
  const campos = tipo === "porta" ? ["distancia_inicio", "largura", "altura"] : ["distancia_inicio", "largura", "altura", "peitoril"];
  const rotulos: Record<string, string> = { distancia_inicio: "Do início", largura: "Largura", altura: "Altura", peitoril: "Peitoril" };
  const padrao: Record<string, number> =
    tipo === "porta" ? { largura: 800, altura: 2100 } : { largura: 1200, altura: 1000, peitoril: 1100 };
  const inicial = (c: string) => {
    const mm = (escolhido as Record<string, number> | undefined)?.[c] ?? padrao[c];
    return mm === undefined ? "" : formatar(mm, unidade, false);
  };
  const escolher = (id: string) => {
    setModelo(id);
    const x = modelos.find((y) => y.id === id) as typeof escolhido;
    if (x?.folha) setFolha(x.folha);
    if (x?.estilo) setEstilo(x.estilo);
    if (x?.abertura) setAbertura(x.abertura);
    if (x?.folhas) setFolhas(x.folhas);
    setVeneziana(!!x?.veneziana);
    setM((v) => ({ distancia_inicio: v.distancia_inicio ?? null })); // tamanhos novos: perguntar a origem de novo
  };
  const pronto = meu ? !!m.distancia_inicio : campos.every((c) => m[c]);
  const giraMeu = !!meu && ["giro", "camarao", "pivotante"].includes(meu.folha ?? "");
  const id = proximoId(`${tipo}-`, (pav.aberturas ?? []).map((a) => a.id));
  return (
    <div className="mt-2 rounded-md border border-linha bg-superficie p-2">
      <p className="mb-1 text-sm font-medium">Nova {tipo} ({id})</p>
      <label className="flex items-center gap-2 py-1 text-sm">
        <span className="w-28 text-tinta-suave">Modelo pronto</span>
        <select className="min-w-0 flex-1 rounded-md border" value={modelo} onChange={(e) => escolher(e.target.value)}>
          <option value="">Sob medida (digitar)</option>
          {meus.length > 0 && (
            <optgroup label="Meus modelos">
              {meus.map((x) => (
                <option key={x.codigo} value={`meu:${x.codigo}`}>
                  {x.nome}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label="Prontos">
            {modelos.map((x) => (
              <option key={x.id} value={x.id}>
                {x.nome}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      {meu && (
        <div className="mb-1 rounded-md bg-papel p-1.5 text-xs">
          <p>
            {formatar(meu.largura, unidade)} × {formatar(meu.altura, unidade)}
            {meu.peitoril != null && <> · peitoril {formatar(meu.peitoril, unidade)}</>} · {meu.descricao}
          </p>
          {meu.estimadas > 0 && <p className="text-chute">{meu.estimadas} medida(s) chutada(s) no modelo: vêm assim.</p>}
          <button className="link text-erro" disabled={apagarMeu.isPending} onClick={() => apagarMeu.mutate(meu.codigo)}>
            Apagar este modelo
          </button>
        </div>
      )}
      {(meu ? ["distancia_inicio"] : campos).map((c) => (
        <NovaMedida
          key={`${c}-${modelo}`}
          rotulo={rotulos[c]}
          unidade={unidade}
          inicial={c === "distancia_inicio" ? "" : inicial(c)}
          aoMudar={(v) => setM((x) => ({ ...x, [c]: v }))}
        />
      ))}
      {meu ? null : tipo === "porta" ? (
        <TipoPorta folha={folha} estilo={estilo} cat={cat} aoMudar={(f, e) => (setFolha(f), setEstilo(e))} />
      ) : (
        <TipoJanelaCampos
          abertura={abertura}
          folhas={folhas}
          veneziana={veneziana}
          cat={cat}
          aoMudar={(a, n, v) => (setAbertura(a), setFolhas(n), setVeneziana(v))}
        />
      )}
      {tipo === "porta" && (meu ? giraMeu : temSentido(folha)) && (
        <label className="flex items-center gap-2 py-1 text-sm">
          <span className="w-28 text-tinta-suave">Abre para</span>
          <select className="rounded-md border" value={abrePara} onChange={(e) => setAbrePara(e.target.value)}>
            {lados.map((l) => (
              <option key={l} value={l}>{l}</option>
            ))}
          </select>
        </label>
      )}
      <div className="mt-1 flex gap-2">
        <button
          className={botao}
          disabled={!pronto || ocupado}
          onClick={() => {
            if (meu) {
              const lugar = { modelo: meu.codigo, id, parede: parede.id, distancia_inicio: m.distancia_inicio!,
                ...(tipo === "porta" ? { de: lados[0], para: lados[1], abre_para: abrePara } : {}) }; // prettier-ignore
              fazer(
                (versao) => ou(api.POST("/projetos/{codigo}/pavimentos/{pavimento}/aberturas/de-modelo", { params: { path: base, query: { versao } }, body: lugar })),
                () => (aoFim(), aoItem({ tipo: "abertura", id })),
              );
              return;
            }
            // guarnição e pivô vêm do modelo escolhido: valor decidido ("quero assim")
            const doModelo = (mm: number | null | undefined) =>
              mm && escolhido ? { valor: mm, origem: "projeto" as const, obs: `do modelo pronto ${escolhido.nome}` } : undefined;
            const extras = {
              ...(doModelo(escolhido?.guarnicao) ? { guarnicao: doModelo(escolhido?.guarnicao) } : {}),
              ...(folha === "pivotante" && doModelo(escolhido?.pivo) ? { pivo: doModelo(escolhido?.pivo) } : {}),
            };
            const comum = { id, parede: parede.id, distancia_inicio: m.distancia_inicio!, largura: m.largura!, altura: m.altura!, ...(modelo ? { modelo } : {}) };
            const corpo =
              tipo === "porta"
                ? { ...comum, ...extras, tipo, de: lados[0], para: lados[1], folha, ...(estilo !== "lisa" ? { estilo } : {}),
                    ...(temSentido(folha) ? { abre_para: abrePara } : {}),
                    ...(!deCorrer(folha) ? { dobradica: "inicio" as const } : {}) } // prettier-ignore
                : { ...comum, guarnicao: extras.guarnicao, tipo, peitoril: m.peitoril!, abertura, folhas, veneziana };
            fazer(
              (versao) => ou(api.POST("/projetos/{codigo}/pavimentos/{pavimento}/aberturas", { params: { path: base, query: { versao } }, body: corpo })),
              () => {
                aoFim();
                aoItem({ tipo: "abertura", id });
              },
            );
          }}
        >
          Criar
        </button>
        <button className={botao} onClick={aoFim}>Cancelar</button>
      </div>
    </div>
  );
}

/** "Salvar como modelo": guarda a porta/janela (como está agora) em Meus modelos. */
function SalvarModeloAbertura({ codigo, pavimento, abertura, tipo }: { codigo: string; pavimento: string; abertura: string; tipo: string }) {
  const cliente = useQueryClient();
  const [nome, setNome] = useState<string | null>(null);
  const [salvo, setSalvo] = useState<string | null>(null);
  const salvar = useMutation({
    mutationFn: (n: string) => ou(api.POST("/modelos-aberturas", { body: { projeto: codigo, pavimento, abertura, nome: n } })),
    onSuccess: (x) => {
      setSalvo(x.nome);
      setNome(null);
      cliente.invalidateQueries({ queryKey: ["modelos-aberturas"] });
    },
  });
  if (nome === null)
    return (
      <p className="mb-1 flex flex-wrap items-center gap-2 text-xs">
        <button className={btn("fantasma", "xs")} onClick={() => (setNome(""), setSalvo(null))}>
          <BookmarkPlus size={14} /> Salvar como modelo
        </button>
        {salvo && <span className="text-medido">“{salvo}” está em Meus modelos (+ {tipo === "porta" ? "Porta" : "Janela"}).</span>}
      </p>
    );
  return (
    <form
      className="mb-2 flex flex-wrap items-center gap-1 text-sm"
      onSubmit={(e) => {
        e.preventDefault();
        if (nome.trim()) salvar.mutate(nome.trim());
      }}
    >
      <input autoFocus className="min-w-0 flex-1 rounded-md border px-1" value={nome} placeholder="Nome do modelo" onChange={(e) => setNome(e.target.value)} />
      <button className={btn("primario", "xs")} disabled={!nome.trim() || salvar.isPending}>
        Salvar
      </button>
      <button type="button" className={btn("fantasma", "xs")} onClick={() => setNome(null)}>
        Cancelar
      </button>
      {salvar.error && <p className="w-full text-xs text-erro">{salvar.error.message}</p>}
      <p className="w-full text-xs text-tinta-suave">
        Guarda medidas, folha, estilo, guarnição e o resto (sem a posição na parede), com a origem de cada medida; vale para todos os projetos.
      </p>
    </form>
  );
}

type CatAberturas = ReturnType<typeof useCatalogoAberturas>["data"];
type Folha = "giro" | "correr" | "correr_central" | "camarao" | "embutida" | "pivotante";
/** De correr (para um lado ou abrindo no meio): sem dobradiça nem sentido. */
const deCorrer = (f: string | null | undefined) => f === "correr" || f === "correr_central";

/** Folhas que giram para um dos cômodos (precisam de "abre para"); correr e embutida não. */
const temSentido = (f: Folha) => f === "giro" || f === "camarao" || f === "pivotante";
type Estilo = "lisa" | "almofadada" | "vidro" | "veneziana" | "temperado";
type TipoJanela = "correr" | "basculante" | "maxim_ar" | "abrir" | "fixa";

/** Folha (giro / correr / camarão / embutida / pivotante) e estilo da porta. */
function TipoPorta({ folha, estilo, cat, aoMudar }: { folha: Folha; estilo: Estilo; cat: CatAberturas; aoMudar: (f: Folha, e: Estilo) => void }) {
  return (
    <>
      <label className="flex items-center gap-2 py-1 text-sm">
        <span className="w-28 text-tinta-suave">Folha</span>
        <select className="rounded-md border" value={folha} onChange={(e) => aoMudar(e.target.value as Folha, estilo)}>
          {Object.entries(cat?.folhas_porta ?? { giro: "De abrir (giro)" }).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
      </label>
      <label className="flex items-center gap-2 py-1 text-sm">
        <span className="w-28 text-tinta-suave">Estilo</span>
        <select className="rounded-md border" value={estilo} onChange={(e) => aoMudar(folha, e.target.value as Estilo)}>
          {Object.entries(cat?.estilos_porta ?? { lisa: "Lisa" }).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
      </label>
    </>
  );
}

/** Como a janela abre, quantas folhas tem e se leva veneziana por fora. */
function TipoJanelaCampos({
  abertura,
  folhas,
  veneziana,
  cat,
  aoMudar,
}: {
  abertura: TipoJanela;
  folhas: number;
  veneziana: boolean;
  cat: CatAberturas;
  aoMudar: (a: TipoJanela, n: number, v: boolean) => void;
}) {
  return (
    <>
      <label className="flex items-center gap-2 py-1 text-sm">
        <span className="w-28 text-tinta-suave">Abertura</span>
        <select className="rounded-md border" value={abertura} onChange={(e) => aoMudar(e.target.value as TipoJanela, folhas, veneziana)}>
          {Object.entries(cat?.aberturas_janela ?? { correr: "De correr" }).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
      </label>
      {(abertura === "correr" || abertura === "abrir") && (
        <label className="flex items-center gap-2 py-1 text-sm">
          <span className="w-28 text-tinta-suave">Folhas</span>
          <select className="rounded-md border" value={folhas} onChange={(e) => aoMudar(abertura, Number(e.target.value), veneziana)}>
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </label>
      )}
      {(abertura === "correr" || abertura === "abrir") && (
        <label className="flex items-center gap-2 py-1 text-sm">
          <span className="w-28 text-tinta-suave">Veneziana</span>
          <input type="checkbox" checked={veneziana} onChange={(e) => aoMudar(abertura, folhas, e.target.checked)} />
          <span className="text-xs text-tinta-suave">folhas de veneziana por fora</span>
        </label>
      )}
    </>
  );
}

function NovaInstalacao({
  id: parede,
  pav,
  unidade,
  base,
  fazer,
  ocupado,
  aoItem,
  aoFim,
}: Pick<Ctx, "pav" | "unidade" | "base" | "fazer" | "ocupado" | "aoItem"> & { id: string; aoFim: () => void }) {
  const [tipo, setTipo] = useState<TipoInstalacao>("tomada");
  const [dist, setDist] = useState<Medida | null>(null);
  const [altura, setAltura] = useState<Medida | null>(null);
  const w = pav.paredes?.find((x) => x.id === parede);
  const lados = w ? [w.lado_a, w.lado_b].filter((l) => l !== "externo") : [];
  const [comodo, setComodo] = useState(lados[0] ?? "");
  const id = proximoId(`${tipo.replace("_", "-")}-`, (pav.instalacoes ?? []).map((i) => i.id));
  return (
    <div className="mt-2 rounded-md border border-linha bg-superficie p-2">
      <select className="mb-1 rounded-md border text-sm" value={tipo} onChange={(e) => setTipo(e.target.value as TipoInstalacao)}>
        {Object.entries(TIPOS_INSTALACAO).map(([k, v]) => (
          <option key={k} value={k}>{v}</option>
        ))}
      </select>
      <NovaMedida rotulo="Do início" unidade={unidade} aoMudar={setDist} />
      <NovaMedida rotulo="Altura do piso" unidade={unidade} inicial={unidade === "cm" ? (tipo === "interruptor" ? "110" : "30") : ""} aoMudar={setAltura} />
      {lados.length === 2 && (
        <label className="flex items-center gap-2 py-1 text-sm">
          <span className="w-28 text-tinta-suave">Lado (cômodo)</span>
          <select className="rounded-md border" value={comodo} onChange={(e) => setComodo(e.target.value)}>
            {lados.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </label>
      )}
      <div className="mt-1 flex gap-2">
        <button
          className={botao}
          disabled={!dist || !altura || ocupado}
          onClick={() =>
            fazer(
              (versao) =>
                ou(
                  api.POST("/projetos/{codigo}/pavimentos/{pavimento}/instalacoes", {
                    params: { path: base, query: { versao } },
                    body: {
                      instalacao: { id, forma: "ponto", tipo, parede, altura: altura!, ...(lados.length === 2 ? { comodo } : {}) },
                      distancia: dist!.valor,
                    },
                  }),
                ),
              () => {
                aoFim();
                aoItem({ tipo: "instalacao", id });
              },
            )
          }
        >
          Criar
        </button>
        <button className={botao} onClick={aoFim}>Cancelar</button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ abertura

function PainelAbertura({ id, pav, unidade, base, fazer, ocupado, aoItem }: Ctx & { id: string }) {
  const pode = usePode();
  const cat = useCatalogoAberturas().data;
  const [detalhe, setDetalhe] = useState(false);
  const a = pav.aberturas?.find((x) => x.id === id);
  if (!a) return null;
  const parede = pav.paredes?.find((p) => p.id === a.parede);
  const caminho = { ...base, id_: id };
  const alterar = (campos: Record<string, unknown>) =>
    fazer((versao) =>
      ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/aberturas/{id_}", { params: { path: caminho, query: { versao } }, body: campos })),
    );
  const medidas = a.tipo === "janela" ? (["distancia_inicio", "largura", "altura", "peitoril"] as const) : (["distancia_inicio", "largura", "altura"] as const);
  const rotulos = { distancia_inicio: "Do início", largura: "Largura", altura: "Altura", peitoril: "Peitoril" };
  return (
    <Caixa titulo={`${a.tipo === "porta" ? "Porta" : "Janela"} ${id}`}>
      <p className="mb-1 text-sm text-tinta-suave">
        Na parede{" "}
        <button className="link" onClick={() => aoItem({ tipo: "parede", id: a.parede })}>
          {a.parede}
        </button>
      </p>
      {parede && (
        <button className={`${botao} mb-1`} onClick={() => setDetalhe(true)} title="Só esta abertura em 3D, com alças para puxar">
          <Box size={14} /> Editar em detalhe
        </button>
      )}
      {pode("modelos") && <SalvarModeloAbertura codigo={base.codigo} pavimento={base.pavimento} abertura={id} tipo={a.tipo} />}
      {detalhe && parede && (
        <EditarDetalheAbertura
          codigo={base.codigo}
          pavimento={base.pavimento}
          abertura={a as AberturaDetalhe}
          parede={parede as ParedeDetalhe}
          unidade={unidade}
          aoFechar={() => setDetalhe(false)}
        />
      )}
      {medidas.map((c) => (
        <CampoMedida key={c} rotulo={rotulos[c]} medida={(a as Record<string, unknown>)[c] as Medida} unidade={unidade} ocupado={ocupado} aoSalvar={(m) => alterar({ [c]: m })} />
      ))}
      {a.tipo === "porta" ? (
        <TipoPorta
          folha={(a.folha ?? "giro") as Folha}
          estilo={(a.estilo ?? "lisa") as Estilo}
          cat={cat}
          aoMudar={(f, e) => {
            const mudou: Record<string, unknown> = {};
            if (f !== (a.folha ?? "giro")) {
              mudou.folha = f;
              // giro/camarão/pivotante precisam de sentido; embutida só do lado; correr de nenhum
              if (temSentido(f) && !a.abre_para) mudou.abre_para = a.para;
              if (!temSentido(f) && a.abre_para) mudou.abre_para = null;
              if (!deCorrer(f) && !a.dobradica) mudou.dobradica = "inicio";
            }
            if (e !== (a.estilo ?? "lisa")) mudou.estilo = e === "lisa" ? null : e;
            if (Object.keys(mudou).length) alterar({ ...mudou, modelo: null });
          }}
        />
      ) : (
        <TipoJanelaCampos
          abertura={(a.abertura ?? "correr") as TipoJanela}
          folhas={a.folhas ?? 2}
          veneziana={!!a.veneziana}
          cat={cat}
          aoMudar={(ab, n, v) => alterar({ abertura: ab, folhas: n, veneziana: v, modelo: null })}
        />
      )}
      {a.tipo === "porta" && a.folha === "pivotante" && (
        <CampoMedida rotulo="Pivô (do lado)" medida={a.pivo} unidade={unidade} ocupado={ocupado} aoSalvar={(m) => alterar({ pivo: m })} />
      )}
      <CampoMedida rotulo="Guarnição" medida={a.guarnicao} unidade={unidade} ocupado={ocupado} aoSalvar={(m) => alterar({ guarnicao: m.valor ? m : null })} />
      {a.modelo && <p className="text-xs text-tinta-suave">Modelo: {[...(cat?.portas ?? []), ...(cat?.janelas ?? [])].find((x) => x.id === a.modelo)?.nome ?? a.modelo}</p>}
      {a.tipo === "porta" && !deCorrer(a.folha) && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          {temSentido((a.folha ?? "giro") as Folha) && (
            <>
              <span className="text-tinta-suave">Abre para</span>
              <select className="rounded-md border" value={a.abre_para ?? ""} onChange={(e) => alterar({ abre_para: e.target.value })}>
                {[a.de, a.para].map((l) => <option key={l} value={l}>{l}</option>)}
              </select>
            </>
          )}
          <button className={botao} disabled={ocupado} onClick={() => alterar({ dobradica: a.dobradica === "fim" ? "inicio" : "fim" })}>
            {a.folha === "embutida" ? "Trocar lado onde a folha entra" : a.folha === "pivotante" ? "Trocar lado do pivô" : "Trocar lado da dobradiça"}
          </button>
        </div>
      )}
      <button
        className={`${perigo} mt-3`}
        disabled={ocupado}
        onClick={() =>
          fazer(
            (versao) => ou(api.DELETE("/projetos/{codigo}/pavimentos/{pavimento}/aberturas/{id_}", { params: { path: caminho, query: { versao } } })),
            () => aoItem(null),
          )
        }
      >
        Remover
      </button>
    </Caixa>
  );
}

// ------------------------------------------------------------------ instalação

/** Luz do teto: distância das paredes por dentro do cômodo (ou arrastar na planta). */
function LugarDaLuz({
  posicao,
  comodo,
  unidade,
  ocupado,
  aoMover,
}: {
  posicao: Pt;
  comodo: PavimentoTela["comodos"][number];
  unidade: Unidade;
  ocupado: boolean;
  aoMover: (p: Pt) => void;
}) {
  const [x0, y0] = caixa(comodo.poligono!);
  const atual = [posicao[0] - x0, posicao[1] - y0].map((v) => formatar(Math.round(v), unidade, false));
  const [texto, setTexto] = useState(atual);
  const mm = texto.map((t) => paraMm(t, unidade));
  // campo não mexido guarda o lugar exato (a tela arredonda)
  const novo = mm.map((v, k) => (texto[k] === atual[k] ? posicao[k] : v === null ? null : Math.round((k ? y0 : x0) + v)));
  const fora = novo[0] !== null && novo[1] !== null && !dentro(novo as Pt, comodo.poligono!);
  const centro = meio(comodo.poligono!, comodo.centro ?? posicao);
  return (
    <form
      className="mt-1 text-sm"
      onSubmit={(e) => {
        e.preventDefault();
        if (novo[0] !== null && novo[1] !== null && !fora) aoMover(novo as Pt);
      }}
    >
      {["Da parede esquerda", "Da parede de baixo"].map((rotulo, k) => (
        <label key={rotulo} className="flex items-center gap-2 py-1">
          <span className="w-36 text-tinta-suave">{rotulo}</span>
          <input
            className="w-16 rounded-md border px-1"
            value={texto[k]}
            onChange={(e) => setTexto(texto.map((t, j) => (j === k ? e.target.value : t)))}
          />
          <span className="text-tinta-suave">{unidade}</span>
        </label>
      ))}
      {fora && <p className="text-xs text-erro">Fora do cômodo.</p>}
      <div className="mt-1 flex gap-2">
        <button className={botao} disabled={ocupado || fora || novo.includes(null) || texto.every((t, k) => t === atual[k])}>
          Mover
        </button>
        <button
          type="button"
          className={botao}
          disabled={ocupado || (centro[0] === posicao[0] && centro[1] === posicao[1])}
          onClick={() => aoMover(centro)}
        >
          Pôr no meio
        </button>
      </div>
      <p className="mt-1 text-xs text-tinta-suave">Ou arraste a luz na planta.</p>
    </form>
  );
}

function PainelInstalacao({ id, pav, geometria, unidade, base, fazer, ocupado, aoItem }: Ctx & { id: string }) {
  const i = pav.instalacoes?.find((x) => x.id === id);
  const [dist, setDist] = useState("");
  if (!i) return null;
  const caminho = { ...base, id_: id };
  const alterar = (campos: Record<string, unknown>, distancia?: number) =>
    fazer((versao) =>
      ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/instalacoes/{id_}", { params: { path: caminho, query: { versao } }, body: { campos, distancia } })),
    );
  const posicao = "posicao" in i && !i.parede && i.tipo === "ponto_luz" ? (i.posicao as Pt) : null;
  const comodo = posicao && geometria.comodos.find((c) => c.poligono && dentro(posicao, c.poligono));
  const nome = posicao ? "Luz no teto" : (TIPOS_INSTALACAO[i.tipo as TipoInstalacao] ?? i.tipo);
  return (
    <Caixa titulo={`${nome} ${id}`}>
      {comodo && <p className="mb-1 text-sm text-tinta-suave">No cômodo {comodo.nome}</p>}
      {"parede" in i && i.parede && <p className="mb-1 text-sm text-tinta-suave">Na parede {i.parede}</p>}
      <CampoMedida rotulo="Altura do piso" medida={i.altura} unidade={unidade} ocupado={ocupado} aoSalvar={(m) => alterar({ altura: m })} />
      {posicao && comodo && (
        <LugarDaLuz
          key={posicao.join()}
          {...{ posicao, comodo, unidade, ocupado }}
          aoMover={(p) => alterar({ posicao: p, comodo: comodo.id })}
        />
      )}
      {"parede" in i && i.parede && (
        <form
          className="mt-2 flex items-center gap-1 text-sm"
          onSubmit={(e) => {
            e.preventDefault();
            const mm = paraMm(dist, unidade);
            if (mm !== null) alterar({}, mm);
          }}
        >
          <span className="text-tinta-suave">Mover para</span>
          <input className="w-16 rounded-md border px-1" value={dist} onChange={(e) => setDist(e.target.value)} />
          <span className="text-tinta-suave">{unidade} do início</span>
          <button className={botao} disabled={paraMm(dist, unidade) === null || ocupado}>Ok</button>
        </form>
      )}
      <button
        className={`${perigo} mt-3`}
        disabled={ocupado}
        onClick={() =>
          fazer(
            (versao) => ou(api.DELETE("/projetos/{codigo}/pavimentos/{pavimento}/instalacoes/{id_}", { params: { path: caminho, query: { versao } } })),
            () => aoItem(null),
          )
        }
      >
        Remover
      </button>
    </Caixa>
  );
}

// ------------------------------------------------------------------ cômodo

function PainelComodo({ id, pav, geometria, unidade, base, fazer, ocupado, aoItem }: Ctx & { id: string }) {
  const c = pav.comodos?.find((x) => x.id === id);
  const [nome, setNome] = useState(c?.nome ?? "");
  if (!c) return null;
  const caminho = { ...base, id_: id };
  const alterar = (campos: Record<string, unknown>) =>
    fazer((versao) =>
      ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/comodos/{id_}", { params: { path: caminho, query: { versao } }, body: { campos } })),
    );
  const forma = geometria.comodos.find((x) => x.id === id);
  const luzes = geometria.instalacoes.filter(
    (i) => i.tipo === "ponto_luz" && !i.parede && i.posicao && forma?.poligono && dentro(i.posicao, forma.poligono),
  );
  const novaLuz = () => {
    const luz = proximoId("luz-", (pav.instalacoes ?? []).map((i) => i.id));
    const teto = c.pe_direito ?? pav.pe_direito;
    fazer(
      (versao) =>
        ou(
          api.POST("/projetos/{codigo}/pavimentos/{pavimento}/instalacoes", {
            params: { path: base, query: { versao } },
            body: {
              instalacao: {
                id: luz,
                forma: "ponto",
                tipo: "ponto_luz",
                posicao: lugarLivre(forma!.poligono!, forma!.centro!, luzes.map((l) => l.posicao!)),
                altura: { valor: teto.valor, origem: teto.origem, obs: "no teto" }, // acompanha o pé-direito
                comodo: id,
              },
            },
          }),
        ),
      () => aoItem({ tipo: "instalacao", id: luz }),
    );
  };
  return (
    <Caixa titulo={`Cômodo ${c.nome}`}>
      <form className="mb-2 flex gap-1 text-sm" onSubmit={(e) => (e.preventDefault(), nome.trim() && alterar({ nome: nome.trim() }))}>
        <input className="min-w-0 flex-1 rounded-md border px-1" value={nome} onChange={(e) => setNome(e.target.value)} />
        <button className={botao} disabled={nome.trim() === c.nome || ocupado}>Renomear</button>
      </form>
      <label className="mb-2 flex items-center gap-2 text-sm">
        <span className="text-tinta-suave">Tipo</span>
        <select className="rounded-md border" value={c.tipo} onChange={(e) => alterar({ tipo: e.target.value })}>
          {TIPOS_COMODO.map((t) => <option key={t} value={t}>{t.replace("_", " ")}</option>)}
        </select>
      </label>
      <CampoMedida rotulo="Pé-direito" medida={c.pe_direito ?? pav.pe_direito} unidade={unidade} ocupado={ocupado} aoSalvar={(m) => alterar({ pe_direito: m })} />
      <button className={`${botao} mt-1`} disabled={ocupado || !forma?.poligono} onClick={novaLuz}>
        + Luz no teto
      </button>
      {luzes.length > 0 && (
        <p className="mt-1 text-xs text-tinta-suave">
          luzes:{" "}
          {luzes.map((l) => (
            <button key={l.id} className="mr-1 link" onClick={() => aoItem({ tipo: "instalacao", id: l.id })}>
              {l.id}
            </button>
          ))}
        </p>
      )}
      <p className="mt-1 text-xs text-tinta-suave">
        paredes:{" "}
        {c.paredes.map((p) => (
          <button key={p} className="mr-1 link" onClick={() => aoItem({ tipo: "parede", id: p })}>
            {p}
          </button>
        ))}
      </p>
      <button
        className={`${perigo} mt-3`}
        disabled={ocupado}
        onClick={() =>
          fazer(
            (versao) => ou(api.DELETE("/projetos/{codigo}/pavimentos/{pavimento}/comodos/{id_}", { params: { path: caminho, query: { versao } } })),
            () => aoItem(null),
          )
        }
      >
        remover cômodo (e os móveis dele)
      </button>
    </Caixa>
  );
}
