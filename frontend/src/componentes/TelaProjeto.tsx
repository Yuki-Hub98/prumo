import { BotaoTema } from "./BotaoTema";
import { Box, PencilRuler } from "lucide-react";
import { Marca } from "./Logo";
import { alternar, opcao } from "../estilo";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { api, ou, type Cores, type Medida, type MovelTela, type Problema } from "../api/cliente";
import { proximoId, type Pt } from "../editor/geometria";
import { lajeComContorno, vigaEntre, type Elemento } from "../estruturas";
import { PainelPlanta } from "../editor/PainelPlanta";
import { BarraRascunho, BotoesDesfazer, PainelHistorico, useRascunho } from "./Desfazer";
import { PainelAcabamentos } from "./PainelAcabamentos";
import { PainelCores } from "./PainelCores";
import { PainelEstruturas } from "./PainelEstruturas";
import { PainelImagens } from "./PainelImagens";
import { PainelReferencias } from "./PainelReferencias";
import { Elevacao } from "./Elevacao";
import { escolher } from "../elevacao";
import { Exportar } from "./Exportar";
import { NovoAndar } from "./NovoAndar";
import { PainelTinta } from "./PainelTinta";
import { Tela3D } from "./Tela3D";
import { Abas, ColunaLateral } from "./ColunaLateral";
import { Bloqueado } from "./Bloqueado";
import { MenuConta } from "./MenuConta";
import { type Funcao, useConta, usePode } from "../conta";
import { useEditar, useElevacoes, useGeometria, useProblemas, useProjeto, useProjetos, useUnidade, useVariacoes } from "../dados";
import { AdicionarMovel, FaixaPreliminar, FaltaMedir, PainelMovel, PainelProblemas, piorGravidade } from "./Paineis";
import { formatar } from "../unidades";
import { Planta, type Item, type LadoMovel } from "./Planta";

export function TelaProjeto({
  codigo,
  comodoInicial,
  variacaoInicial,
  modoInicial = "moveis",
  selInicial,
  aoVoltar,
}: {
  modoInicial?: "moveis" | "planta";
  /** ``tipo:id`` (ex.: ``parede:p2``) para abrir com o item selecionado no editor. */
  selInicial?: string;
  codigo: string;
  comodoInicial?: string;
  variacaoInicial?: string;
  aoVoltar: () => void;
}) {
  const pode = usePode();
  const { nivel } = useConta();
  const acesso = useProjetos().data?.find((p) => p.codigo === codigo)?.acesso;
  /** Leitor, ou projeto dividido só para ver: nada na tela muda o projeto. */
  const soLer = nivel === "leitor" || acesso === "leitura";
  const podeMover = !soLer && pode("moveis");
  /** O painel, se a conta tem a função dele; para quem só lê, com os campos travados. */
  const painel = (f: Funcao, o_que: string, conteudo: () => ReactNode) =>
    pode(f) || (soLer && f === "fotos") ? ( // quem só vê olha as fotos que o dono já fez
      <fieldset disabled={soLer} className="min-w-0">
        {conteudo()}
      </fieldset>
    ) : (
      <Bloqueado o_que={o_que} />
    );
  const projeto = useProjeto(codigo);
  const pavimentos = projeto.data?.projeto.pavimentos ?? [];
  const [pav, setPav] = useState<string | null>(null);
  // o andar escolhido pode deixar de existir (removido, desfeito): volta para o primeiro
  const pavimento = (pav && pavimentos.some((p) => p.id === pav) ? pav : pavimentos[0]?.id) ?? "terreo";
  const geometria = useGeometria(codigo, pavimento);
  // andar de baixo mais próximo que tenha paredes, de referência ao desenhar o de cima
  const abaixo =
    pavimentos
      .slice(0, Math.max(0, pavimentos.findIndex((p) => p.id === pavimento)))
      .reverse()
      .find((p) => (p.paredes?.length ?? 0) > 0)?.id ?? null;
  const fundo = useGeometria(codigo, abaixo ?? "", !!abaixo).data;
  const problemas = useProblemas(codigo).data ?? [];
  const unidade = useUnidade();
  const editar = useEditar(codigo);
  const [selecionado, setSelecionado] = useState<string | null>(null);
  const [aba, setAba] = useState<"movel" | "cores" | "acabamentos" | "imagens" | "problemas" | "estruturas">("cores");
  const [estruturaSel, setEstruturaSel] = useState<string | null>(null);
  /** Desenhando viga/laje pela planta (``laje``: redesenhar o contorno dessa laje). */
  const [tracando, setTracando] = useState<{ tipo: "viga" | "laje"; laje?: string } | null>(null);
  // clicar num móvel abre a aba Móvel e seleciona o cômodo dele (a aba Cores já pinta o móvel)
  const selecionar = (id: string | null) => {
    setSelecionado(id);
    if (!id) return;
    if (aba !== "cores" && aba !== "acabamentos" && aba !== "estruturas") setAba("movel"); // pintando: fica em Cores, com a linha do móvel marcada
    const m = geometria.data?.moveis.find((x) => x.id === id);
    if (m) setComodo(m.comodo);
  };
  const [novos, setNovos] = useState<Problema[]>([]);
  const acoes = useRascunho(codigo, setNovos, soLer);
  // "Ver na planta" de um problema (pisca na planta) e "Ver o que falta medir" da faixa
  const [destaque, setDestaque] = useState<{ p: Problema; vez: number } | null>(null);
  const [pedidoFalta, setPedidoFalta] = useState(0);
  const [comodo, setComodo] = useState<string | null>(comodoInicial ?? null);
  const [ativa, setAtiva] = useState<Record<string, string>>(
    comodoInicial && variacaoInicial ? { [comodoInicial]: variacaoInicial } : {},
  );
  /** Planta aproximada no ``comodo`` (lista de cima da planta). */
  const [foco, setFoco] = useState(false);
  /** Parede vista de frente ("Fundo", "Direita 2"); ``null``: de cima. */
  const [lado, setLado] = useState<string | null>(null);
  const [historico, setHistorico] = useState(false);
  const [ver3d, setVer3d] = useState(false);
  // cotas na planta: liga/desliga, lembrado neste navegador
  const [cotas, setCotas] = useState(() => {
    try {
      return localStorage.getItem("planta-cotas") === "1";
    } catch {
      return false;
    }
  });
  const trocarCotas = (sim: boolean) => {
    setCotas(sim);
    try {
      localStorage.setItem("planta-cotas", sim ? "1" : "0");
    } catch {
      /* sem armazenamento: vale só agora */
    }
  };
  const [rascunho, setRascunho] = useState<Cores | null>(null);
  const aoRascunho = useCallback((c: Cores | null) => setRascunho(c), []);
  const variacoesComodo = useVariacoes(codigo, comodo).data;
  const coresAtivas = comodo ? variacoesComodo?.[ativa[comodo] ?? "base"]?.cores : undefined;

  // editor de planta
  const [modo, setModo] = useState<"moveis" | "planta">(modoInicial);
  const [item, setItem] = useState<Item | null>(() => {
    const [tipo, id] = selInicial?.split(":") ?? [];
    return tipo && id ? ({ tipo, id } as Item) : null;
  });
  const [espessura, setEspessura] = useState<Medida | null>(null);
  const comodoFoco = foco ? comodo : null;
  // a parede de frente é só para ver: editando a planta, a tela volta para cima
  const elevacoes = useElevacoes(codigo, modo === "moveis" && !ver3d ? comodoFoco : null);
  const elevacao = comodoFoco && modo === "moveis" ? escolher(elevacoes.data ?? [], lado) : null;
  const trocarFoco = (id: string | null) => {
    setFoco(!!id);
    if (id) setComodo(id);
    else setLado(null);
  };
  const [escolhendo, setEscolhendo] = useState<string[] | null>(null);
  const idsNovos = useRef(new Set<string>()); // ids já pedidos nesta sequência de desenho
  const base = { codigo, pavimento };
  useEffect(() => setTracando(null), [aba, modo, pavimento]);
  const concluirTraco = (pts: Pt[]) => {
    const t = tracando;
    setTracando(null);
    if (!t || !geometria.data) return;
    const ids = (geometria.data.estrutura ?? []).map((x) => x.id);
    if (t.laje) {
      const id_ = t.laje;
      editar.mutate((versao) =>
        ou(api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/estrutura/{id_}", { params: { path: { ...base, id_ }, query: { versao } }, body: { contorno: pts } })),
      );
      return;
    }
    const novo: Elemento =
      t.tipo === "viga" ? vigaEntre(proximoId("viga-", ids), pts[0], pts[1], geometria.data.paredes) : lajeComContorno(proximoId("laje-", ids), pts);
    editar.mutate(
      (versao) => ou(api.POST("/projetos/{codigo}/pavimentos/{pavimento}/estrutura", { params: { path: base, query: { versao } }, body: novo })),
      { onSuccess: () => setEstruturaSel(novo.id) },
    );
  };

  const aoItemEditor = (i: Item | null) => {
    if (escolhendo !== null) {
      if (i?.tipo === "parede")
        setEscolhendo((e) => (e!.includes(i.id) ? e!.filter((x) => x !== i.id) : [...e!, i.id]));
      return;
    }
    setItem(i);
  };
  const moverVertice = (de: Pt, para: Pt) =>
    editar.mutate((versao) =>
      ou(api.POST("/projetos/{codigo}/pavimentos/{pavimento}/vertices/mover", { params: { path: base, query: { versao } }, body: { de, para } })),
    );
  const novaParede = (a: Pt, b: Pt) => {
    if (!espessura || !geometria.data) return;
    const id = proximoId("p", [...geometria.data.paredes.map((p) => p.id), ...idsNovos.current]);
    idsNovos.current.add(id);
    editar.mutate((versao) =>
      ou(
        api.POST("/projetos/{codigo}/pavimentos/{pavimento}/paredes", {
          params: { path: base, query: { versao } },
          body: { id, inicio: a, fim: b, espessura, lado_a: "externo", lado_b: "externo" },
        }),
      ),
    );
  };

  const mover = (m: MovelTela, centro: [number, number]) =>
    editar.mutate(
      (versao) =>
        ou(
          api.POST("/projetos/{codigo}/comodos/{comodo}/moveis/{id_}/mover", {
            params: { path: { codigo, comodo: m.comodo, id_: m.id }, query: { versao } },
            body: { centro },
          }),
        ),
      { onSuccess: (r) => setNovos(r.novos) },
    );

  const girar = (m: MovelTela) =>
    editar.mutate(
      (versao) =>
        ou(
          api.POST("/projetos/{codigo}/comodos/{comodo}/moveis/{id_}/mover", {
            params: { path: { codigo, comodo: m.comodo, id_: m.id }, query: { versao } },
            body: { rotacao: (((m.rotacao ?? 0) + 90) % 360) as 0 | 90 | 180 | 270 },
          }),
        ),
      { onSuccess: (r) => setNovos(r.novos) },
    );

  const redimensionar = (m: MovelTela, lado: LadoMovel, tamanho: number) =>
    editar.mutate(
      (versao) =>
        ou(
          api.POST("/projetos/{codigo}/comodos/{comodo}/moveis/{id_}/redimensionar", {
            params: { path: { codigo, comodo: m.comodo, id_: m.id }, query: { versao } },
            body: { lado, tamanho },
          }),
        ),
      { onSuccess: (r) => setNovos(r.novos) },
    );

  const sel = geometria.data?.moveis.find((m) => m.id === selecionado);
  // com o painel Cores aberto, o rascunho (ao vivo); fechado, as cores salvas da variação ativa
  const variacaoAtiva = comodo ? (ativa[comodo] ?? "base") : "base";
  const coresVistas =
    modo !== "moveis" || variacaoAtiva === "base"
      ? null
      : aba === "cores"
        ? rascunho
        : (variacoesComodo?.[variacaoAtiva]?.cores ?? null);

  function verNaPlanta(p: Problema) {
    if (p.pavimento && p.pavimento !== pavimento) setPav(p.pavimento);
    setVer3d(false);
    trocarFoco(null); // o problema pode ser em outro cômodo
    setDestaque((d) => ({ p, vez: (d?.vez ?? 0) + 1 }));
  }

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center gap-2 border-b border-linha bg-superficie px-3 py-2 whitespace-nowrap">
        <button
          className="flex items-center gap-1.5 rounded-md px-1 text-sm text-tinta-suave hover:text-tinta"
          onClick={aoVoltar}
          title="Voltar para a lista de projetos"
        >
          <Marca altura={22} />
          ← Projetos
        </button>
        <h1 className="font-cond text-lg font-semibold">{codigo}</h1>
        {projeto.data && <span className="text-xs text-tinta-suave">Versão {projeto.data.versao}</span>}
        <div className="flex items-center gap-1">
          <select
            className="rounded-md border text-sm"
            value={pavimento}
            onChange={(e) => {
              setPav(e.target.value);
              setComodo(null);
              trocarFoco(null);
              setSelecionado(null);
            }}
            aria-label="andar"
          >
            {pavimentos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome ?? p.id}
              </option>
            ))}
          </select>
          {!soLer && pode("planta") && <NovoAndar
            codigo={codigo}
            pavimentos={pavimentos}
            atual={pavimento}
            unidade={unidade}
            aoCriado={(id) => {
              setPav(id);
              setComodo(null);
              trocarFoco(null);
              setSelecionado(null);
              setVer3d(false);
              setModo("planta");
            }}
          />}
        </div>
        {soLer && <span className="rounded-md bg-superficie-2 px-2 py-0.5 text-xs text-tinta-suave">Só ver</span>}
        {!soLer && <div className="flex shrink-0 overflow-hidden rounded-md border border-linha-forte text-sm">
          {(["moveis", "planta"] as const).map((m) => (
            <button
              key={m}
              className={`px-3 py-0.5 ${alternar(modo === m)}`}
              onClick={() => {
                setModo(m);
                setItem(null);
                setEspessura(null);
                setEscolhendo(null);
                setSelecionado(null);
              }}
            >
              {m === "moveis" ? "Móveis e cores" : "Editar planta"}
            </button>
          ))}
        </div>}
        <div className="flex shrink-0 overflow-hidden rounded-md border border-linha-forte text-sm">
          {([false, true] as const).map((v) => (
            <button
              key={String(v)}
              className={`px-3 py-0.5 ${alternar(ver3d === v)}`}
              onClick={() => setVer3d(v)}
            >
              <span className="inline-flex items-center gap-1">
                {v ? <Box size={14} /> : <PencilRuler size={14} />}
                {v ? "3D" : "Planta"}
              </span>
            </button>
          ))}
        </div>
        {!soLer && <BotoesDesfazer acoes={acoes} aoHistorico={() => setHistorico((h) => !h)} />}
        <Exportar codigo={codigo} pavimentos={pavimentos} comodo={comodo} unidade={unidade} />
        {editar.isPending && <span className="text-xs text-tinta-suave">Gravando…</span>}
        {editar.error && <span className="text-sm text-erro">{editar.error.message}</span>}
        <span className="ml-auto flex items-center">
          <BotaoTema />
          <MenuConta compacto />
        </span>
      </header>
      <FaixaPreliminar
        codigo={codigo}
        aoVer={() => {
          if (modo === "moveis") setAba("problemas");
          setPedidoFalta((n) => n + 1);
        }}
      />
      <div className="flex min-h-0 flex-1">
        <main className="relative min-w-0 flex-1">
          {!ver3d && geometria.data && (
            <div className="pointer-events-none absolute inset-x-3 top-3 z-10 flex flex-wrap gap-1 text-sm *:pointer-events-auto">
              {geometria.data.comodos.length > 0 && (
                <select
                  className="rounded-md border shadow-sm"
                  aria-label="cômodo na planta"
                  value={comodoFoco ?? ""}
                  onChange={(e) => trocarFoco(e.target.value || null)}
                >
                  <option value="">Andar inteiro</option>
                  {geometria.data.comodos.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nome ?? c.id}
                    </option>
                  ))}
                </select>
              )}
              {comodoFoco && modo === "moveis" && (
                <>
                  <button className={`px-2 py-0.5 ${opcao(!elevacao)}`} aria-pressed={!elevacao} onClick={() => setLado(null)}>
                    De cima
                  </button>
                  {elevacoes.data?.map((e) => (
                    <button
                      key={e.id}
                      className={`px-2 py-0.5 ${opcao(e === elevacao)}`}
                      aria-pressed={e === elevacao}
                      title={`Ver de frente a parede de ${formatar(e.largura, unidade)}`}
                      onClick={() => setLado(e.titulo)}
                    >
                      {e.titulo}
                    </button>
                  ))}
                  {elevacoes.error && <span className="rounded-md bg-erro-fundo px-2 py-0.5 text-erro">{elevacoes.error.message}</span>}
                </>
              )}
              {elevacao ? (
                <span className="self-center px-1 text-xs text-tinta-suave">medidas em {unidade} · para mudar um móvel, volte em "De cima"</span>
              ) : (
                <label className="flex items-center gap-1 rounded-md border border-linha-forte bg-superficie px-2 py-0.5 shadow-sm">
                  <input type="checkbox" checked={cotas} onChange={(e) => trocarCotas(e.target.checked)} />
                  Cotas <span className="text-xs text-tinta-suave">({unidade})</span>
                </label>
              )}
            </div>
          )}
          {ver3d && !pode("visor3d") ? (
            <Bloqueado o_que="Ver em 3D" />
          ) : ver3d ? (
            <Tela3D
              codigo={codigo}
              andares={pavimentos.map((p) => ({ id: p.id, nome: p.nome }))}
              pavimento={pavimento}
              comodo={comodo}
              comodos={pavimentos.find((p) => p.id === pavimento)?.comodos ?? []}
              aoComodo={setComodo}
              aoFoco={(sim) => {
                setFoco(sim);
                if (!sim) setLado(null);
              }}
              cores={coresVistas}
              geometria={geometria.data}
              selecionado={selecionado}
              aoSelecionarMovel={selecionar}
              aoMoverMovel={
                podeMover
                  ? (id, [dx, dy]) => {
                      const m = geometria.data?.moveis.find((x) => x.id === id);
                      if (m) mover(m, [m.centro[0] + dx, m.centro[1] + dy]);
                    }
                  : undefined
              }
              aoGirarMovel={
                podeMover
                  ? (id) => {
                      const m = geometria.data?.moveis.find((x) => x.id === id);
                      if (m) girar(m);
                    }
                  : undefined
              }
            />
          ) : elevacao ? (
            <Elevacao key={`${comodoFoco}:${elevacao.id}`} elevacao={elevacao} unidade={unidade} />
          ) : geometria.data ? (
            <Planta
              foco={comodoFoco}
              aoSairDoFoco={() => trocarFoco(null)}
              geometria={geometria.data}
              unidade={unidade}
              problemas={problemas.filter((p) => !p.pavimento || p.pavimento === pavimento)} // os de outro andar ficam na lista
              selecionado={selecionado}
              aoSelecionar={selecionar}
              aoMover={mover}
              fixo={!podeMover}
              aoRedimensionar={redimensionar}
              comodoSelecionado={comodo}
              aoSelecionarComodo={setComodo}
              cores={coresVistas}
              fundo={abaixo ? (fundo ?? null) : null}
              destaque={destaque}
              mostrarCotas={cotas}
              estrutura={
                modo === "moveis" && aba === "estruturas" && !soLer && pode("estruturas")
                  ? {
                      sel: estruturaSel,
                      aoSelecionar: setEstruturaSel,
                      tracar: tracando ? { tipo: tracando.tipo, aoConcluir: concluirTraco, aoCancelar: () => setTracando(null) } : undefined,
                      aoMover: (id, campo, ponto) =>
                        editar.mutate((versao) =>
                          ou(
                            api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/estrutura/{id_}", {
                              params: { path: { ...base, id_: id }, query: { versao } },
                              body: { [campo]: ponto },
                            }),
                          ),
                        ),
                    }
                  : undefined
              }
              editor={
                modo === "planta" && pode("planta")
                  ? {
                      item,
                      destacadas: escolhendo ?? [],
                      desenhando: espessura !== null,
                      aoItem: aoItemEditor,
                      aoMoverVertice: moverVertice,
                      aoNovaParede: novaParede,
                      espessura: espessura?.valor ?? 0,
                      aoMoverLuz: (id, posicao, comodo) =>
                        editar.mutate((versao) =>
                          ou(
                            api.PATCH("/projetos/{codigo}/pavimentos/{pavimento}/instalacoes/{id_}", {
                              params: { path: { ...base, id_: id }, query: { versao } },
                              body: { campos: { posicao, comodo } },
                            }),
                          ),
                        ),
                    }
                  : undefined
              }
            />
          ) : (
            <p className="p-4 text-tinta-suave">{geometria.error?.message ?? "Carregando…"}</p>
          )}
        </main>
        <ColunaLateral titulo={soLer ? "Detalhes" : modo === "planta" ? "Editar planta" : "Painel de edição"}>
          {historico && (
            <div className="max-h-[50%] shrink-0 overflow-y-auto border-b border-linha">
              <PainelHistorico codigo={codigo} aoFechar={() => setHistorico(false)} />
            </div>
          )}
          {modo === "planta" ? (
            <div className="min-h-0 flex-1 overflow-y-auto">
              {!pode("planta") && <Bloqueado o_que="Editar planta" />}
              {geometria.data && pode("planta") && (
                <PainelPlanta
                  codigo={codigo}
                  pavimento={pavimento}
                  geometria={geometria.data}
                  unidade={unidade}
                  item={item}
                  aoItem={setItem}
                  desenhando={espessura !== null}
                  aoDesenhar={(sim, m) => {
                    idsNovos.current.clear();
                    setEspessura(sim ? (m ?? null) : null);
                  }}
                  escolhendo={escolhendo}
                  aoEscolher={setEscolhendo}
                />
              )}
              <PainelProblemas problemas={problemas} novos={novos} aoVer={verNaPlanta} />
              <FaltaMedir codigo={codigo} unidade={unidade} pedido={pedidoFalta} />
            </div>
          ) : (
            <>
              <Abas
                abas={[
                  { id: "movel", titulo: "Móvel" },
                  { id: "cores", titulo: "Cores" },
                  { id: "acabamentos", titulo: "Pisos" },
                  { id: "imagens", titulo: "Imagens" },
                  { id: "estruturas", titulo: "Estruturas" },
                  { id: "problemas", titulo: "Problemas", marca: problemas.length, tom: piorGravidade(problemas) },
                ]}
                ativa={aba}
                aoTrocar={setAba}
              />
              <div className="min-h-0 flex-1 overflow-y-auto" role="tabpanel">
                {aba === "movel" && painel("moveis", "Mexer nos móveis", () => (
                  <>
                    {sel && geometria.data ? (
                      <PainelMovel
                        key={sel.id}
                        codigo={codigo}
                        comodo={sel.comodo}
                        id={sel.id}
                        geometria={geometria.data}
                        unidade={unidade}
                        aoRemovido={() => setSelecionado(null)}
                      />
                    ) : (
                      <p className="border-b border-linha p-3 text-sm text-tinta-suave">
                        Clique num móvel na planta para {soLer ? "ver as medidas" : "editar medidas, girar ou encostar na parede"}.
                      </p>
                    )}
                    {geometria.data && !soLer && (
                      <AdicionarMovel codigo={codigo} geometria={geometria.data} unidade={unidade} aoCriado={selecionar} />
                    )}
                  </>
                ))}
                {aba === "cores" && soLer && (
                  <VariacoesParaVer
                    nomes={comodo ? Object.entries(variacoesComodo ?? {}).map(([id, v]) => [id, v.nome ?? id]) : null}
                    ativa={variacaoAtiva}
                    aoAtivar={(nome) => comodo && setAtiva((a) => ({ ...a, [comodo]: nome }))}
                  />
                )}
                {aba === "cores" && !soLer && painel("cores", "Pintar", () =>
                  (comodo && geometria.data ? (
                    <PainelCores
                      key={comodo}
                      codigo={codigo}
                      comodo={comodo}
                      geometria={geometria.data}
                      ativa={ativa[comodo] ?? "base"}
                      aoAtivar={(nome) => setAtiva((a) => ({ ...a, [comodo]: nome }))}
                      aoRascunho={aoRascunho}
                      destaque={sel?.comodo === comodo ? sel.id : null}
                      aoSelecionarMovel={selecionar}
                    />
                  ) : (
                    <p className="p-3 text-sm text-tinta-suave">Clique num cômodo para pintar paredes, piso e móveis.</p>
                  )))}
                {aba === "acabamentos" && painel("pisos", "Escolher pisos e forros", () =>
                  (comodo && geometria.data ? (
                    <PainelAcabamentos
                      key={comodo}
                      codigo={codigo}
                      pavimento={pavimento}
                      comodo={comodo}
                      geometria={geometria.data}
                      unidade={unidade}
                      pintados={{ piso: !!coresAtivas?.piso, teto: !!coresAtivas?.teto }}
                    />
                  ) : (
                    <p className="p-3 text-sm text-tinta-suave">Clique num cômodo para escolher piso, cerâmica e forro.</p>
                  )))}
                {aba === "cores" && pode("tinta") && (
                  <PainelTinta
                    codigo={codigo}
                    pavimento={pavimento}
                    escolhas={Object.fromEntries(
                      (pavimentos.find((p) => p.id === pavimento)?.comodos ?? []).map((c) => [c.id, ativa[c.id] ?? "base"]),
                    )}
                  />
                )}
                {aba === "imagens" && painel("fotos", "Pedir fotos realistas", () =>
                  (comodo ? (
                    <>
                      {pode("referencias") && <PainelReferencias
                        key={`ref-${comodo}`}
                        codigo={codigo}
                        comodo={comodo}
                        aoAtivarVariacao={(nome) => setAtiva((a) => ({ ...a, [comodo]: nome }))}
                      />}
                      <PainelImagens key={`img-${comodo}`} codigo={codigo} comodo={comodo} variacao={ativa[comodo] ?? "base"} />
                    </>
                  ) : (
                    <p className="p-3 text-sm text-tinta-suave">Clique num cômodo para pedir as imagens 3D dele.</p>
                  )))}
                {aba === "estruturas" && geometria.data && painel("estruturas", "Mexer nas estruturas", () => geometria.data && (
                  <PainelEstruturas
                    codigo={codigo}
                    pavimento={pavimento}
                    geometria={geometria.data}
                    comodo={comodo}
                    unidade={unidade}
                    sel={estruturaSel}
                    aoSelecionar={setEstruturaSel}
                    tracando={tracando}
                    aoTracar={setTracando}
                  />
                ))}
                {aba === "problemas" && (
                  <>
                    <PainelProblemas problemas={problemas} novos={novos} aoVer={verNaPlanta} />
                    <FaltaMedir codigo={codigo} unidade={unidade} pedido={pedidoFalta} />
                  </>
                )}
              </div>
            </>
          )}
        </ColunaLateral>
      </div>
      {!soLer && <BarraRascunho acoes={acoes} />}
    </div>
  );
}

/** Para quem só vê: troca entre as variações de cor prontas, sem mudar nenhuma. */
function VariacoesParaVer({
  nomes,
  ativa,
  aoAtivar,
}: {
  /** ``[código, nome]``; ``null``: nenhum cômodo escolhido. */
  nomes: string[][] | null;
  ativa: string;
  aoAtivar: (codigo: string) => void;
}) {
  if (!nomes) return <p className="p-3 text-sm text-tinta-suave">Clique num cômodo para ver as variações de cor dele.</p>;
  return (
    <div className="flex flex-wrap gap-1 p-3 text-sm">
      {[["base", "base"], ...nomes].map(([id, nome]) => (
        <button key={id} className={`px-2 py-0.5 ${opcao(ativa === id)}`} aria-pressed={ativa === id} onClick={() => aoAtivar(id)}>
          {nome}
        </button>
      ))}
    </div>
  );
}
