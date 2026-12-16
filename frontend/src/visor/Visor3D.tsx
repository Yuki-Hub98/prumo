import { usePode } from "../conta";
import { opcao } from "../estilo";
import { Line, OrbitControls } from "@react-three/drei";
import { Hand, Lightbulb, LightbulbOff, LogOut, Moon, PersonStanding, RotateCw, Sun } from "lucide-react";
import { Canvas, type ThreeEvent, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import { Box3, Color, Mesh, MeshStandardMaterial, Plane, Vector3, type Object3D } from "three";
import type { Cores } from "../api/cliente";
import { type Acao, alternar, Animador, convite, type Estados, ligada, type Modo, MODO_PARADO, sairDaImersao, todas } from "./acoes";
import { Agua, Luzes } from "./Efeitos";
import { arestas, ehForro, ehTeto, enquadrar, VISTAS_3D, type Vista3D } from "./enquadrar";
import { type Andando, type Destino, Imersao, MarcaNoPiso, pontoDaPlanta, SetasDeAndar } from "./Imersao";
import { type Cena3D, descartar, montarCena } from "./montarCena";
import { acimaDoMostrado, caixasMostradas, mostrar } from "./mostrados";
import { type Contexto, corDo, movelDaPeca, papel } from "./pintar";

/** Cores do painel aplicadas ao vivo (``cores`` nulo = as cores com que o modelo saiu). */
export type Pintura = { cores: Cores | null; ctx: Contexto };

/** Cada malha com material próprio e a cor original guardada (uma vez por modelo). */
function prepararPintura(scene: Object3D) {
  scene.traverse((o) => {
    if (!(o instanceof Mesh) || o.userData.corOriginal) return;
    const mat = o.material;
    if (!(mat instanceof MeshStandardMaterial)) return;
    // material próprio: cada parede pode ter a sua cor, mesmo saindo do mesmo material
    o.material = mat.clone();
    o.userData.corOriginal = mat.color.clone();
    o.userData.material = mat.name;
  });
}

function pintar(scene: Object3D, pintura: Pintura | null) {
  scene.traverse((o) => {
    if (!(o instanceof Mesh) || !o.userData.corOriginal) return;
    const original = o.userData.corOriginal as Color;
    const p = pintura ? papel(o.name, o.userData.material as string, pintura.ctx, o.userData) : null;
    const cor = p && pintura?.cores ? corDo(p, pintura.cores, pintura.ctx) : null;
    const mat = o.material as MeshStandardMaterial;
    mat.color.copy(cor ? new Color(cor) : original);
  });
}

/** Folga do contorno em volta do móvel (m). */
const FOLGA_CONTORNO = 0.03;

/** Móvel selecionado: uma linha grossa e quase transparente em volta, sem mudar a cor
 * dele (a cor escolhida continua aparecendo como é). */
function Contorno({ scene, selecionado, versao }: { scene: Object3D; selecionado: string | null; versao: number }) {
  const pontos = useMemo(() => {
    if (!selecionado) return null;
    const caixa = new Box3();
    scene.traverse((o) => {
      if (
        o instanceof Mesh &&
        (o.userData.movel === selecionado || movelDaPeca(o.name, (o.userData.material as string) ?? "", [selecionado]))
      )
        caixa.expandByObject(o);
    });
    if (caixa.isEmpty()) return null;
    caixa.expandByScalar(FOLGA_CONTORNO);
    return arestas({ min: caixa.min.toArray(), max: caixa.max.toArray() });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- ``versao``: o móvel andou
  }, [scene, selecionado, versao]);
  if (!pontos) return null;
  // amarelo trena (o mesmo da seleção na planta), quase transparente para não esconder a cor
  return <Line points={pontos} segments lineWidth={5} color={corToken("--trena", "#f2b200")} transparent opacity={0.5} depthWrite={false} />;
}

/** Cor de um token CSS (para o three.js, que não lê ``var(...)``). */
function corToken(nome: string, padrao: string): string {
  if (typeof document === "undefined") return padrao;
  return getComputedStyle(document.documentElement).getPropertyValue(nome).trim() || padrao;
}

/** Id do móvel de uma malha clicada, subindo até achar. */
function movelDe(o: Object3D | null, ids: string[]): string | null {
  for (let x = o; x; x = x.parent) {
    if (typeof x.userData.movel === "string" && ids.includes(x.userData.movel)) return x.userData.movel;
    const id = movelDaPeca(x.name, (x.userData.material as string | undefined) ?? "", ids);
    if (id) return id;
  }
  return null;
}

type Controles = { target: Vector3; update: () => void; enabled: boolean };

/** Passo do arrastar no 3D (m): 1 cm, como na planta. */
const PASSO_3D = 0.01;
const PISO = new Plane(new Vector3(0, 1, 0), 0);
/** Imersão: clique até esta altura é no piso (ou no tapete) e anda até lá (m). */
const RENTE_AO_PISO = 0.12;

/** Malhas de um móvel (para mover juntas). */
function pecasDo(scene: Object3D, id: string): Object3D[] {
  const pecas: Object3D[] = [];
  scene.traverse((o) => {
    if (o instanceof Mesh && (o.userData.movel === id || movelDaPeca(o.name, (o.userData.material as string) ?? "", [id])))
      pecas.push(o);
  });
  return pecas;
}

function Modelo({
  cena,
  chave,
  vista,
  teto,
  pintura,
  selecionado,
  aoMovel,
  aoArrastar,
  moveis,
  andares,
  ate,
  interagir,
  imersao,
  estados,
  aoAcionar,
  aoApontar,
  aoPiso,
  aoAndar,
}: {
  /** Dentro do cômodo: a câmera é da :func:`Imersao`, com teto e sem corte de parede. */
  imersao: boolean;
  /** Imersão: mouse em cima do piso (``null``: saiu) e clique nele. */
  aoPiso: (p: Vector3 | null) => void;
  aoAndar: (p: Vector3) => void;
  /** Modo interagir: o clique aciona a peça em vez de selecionar o móvel. */
  interagir: boolean;
  estados: Estados;
  aoAcionar: (a: Acao) => void;
  /** Mouse em cima de algo que se mexe (``null``: saiu). */
  aoApontar: (a: Acao | null) => void;
  moveis: string[];
  andares: string[];
  ate: string | null;
  cena: Cena3D;
  chave: string;
  vista: Vista3D;
  teto: boolean;
  pintura: Pintura | null;
  selecionado: string | null;
  aoMovel?: (id: string) => void;
  aoArrastar?: (id: string, d: [number, number]) => void;
}) {
  // arrastar o móvel selecionado pelo piso: as peças andam juntas; ao soltar, grava (mm)
  const arrasto = useRef<{ id: string; ini: Vector3; pecas: Object3D[]; bases: Vector3[]; d: Vector3 } | null>(null);
  const [andou, setAndou] = useState(0);
  // remontado a cada versão do projeto: muda junto com a planta, sem esperar render
  const scene = useMemo(() => montarCena(cena), [cena]);
  useEffect(() => () => descartar(scene), [scene]);
  const camera = useThree((s) => s.camera);
  const gl = useThree((s) => s.gl);
  const controles = useThree((s) => s.controls) as unknown as Controles | null;

  // no pavimento são vários pisos (um por cômodo): a caixa junta todos; na casa toda, só
  // os andares mostrados
  const [todo, piso] = useMemo(() => caixasMostradas(scene, andares, ate), [scene, andares, ate]);

  useEffect(() => {
    prepararPintura(scene);
    pintar(scene, pintura);
  }, [scene, pintura]);

  const acoes = useMemo(() => new Map((cena.acoes ?? []).map((a) => [a.id, a])), [cena]);
  const animador = useMemo(() => new Animador(scene, cena.acoes ?? []), [scene, cena]);
  // cena remontada com o modo ligado: o que estava aberto volta aberto, sem animar de novo
  const novo = useRef<Animador | null>(null);
  useEffect(() => {
    if (!interagir) animador.desfazer();
  }, [animador, interagir]);
  useFrame((_, dt) => {
    if (!interagir) return;
    animador.andar(estados, Math.min(dt, 0.05), novo.current !== animador);
    novo.current = animador;
  });
  const acaoDe = (o: Object3D): Acao | null => acoes.get(o.userData.acao as string) ?? null;

  // teto e luminárias: escondidos por padrão, para ver o cômodo por dentro de cima. Na casa
  // toda, os andares acima do "mostrar até" somem e só o teto (laje) do último mostrado segue
  // o botão: os de baixo ficam (são o piso do de cima)
  useEffect(() => {
    const topo = ate ? andares.indexOf(ate) : -1;
    scene.traverse((o) => {
      const pav = o.userData.pavimento as string | undefined;
      const i = pav ? andares.indexOf(pav) : -1;
      if (acimaDoMostrado(o, andares, ate)) mostrar(o, false);
      // no modo interagir as lâmpadas aparecem mesmo sem o teto: é nelas que se clica
      else if (ehTeto(o.name, o.userData))
        mostrar(o, teto || imersao || (ehForro(o.userData) && vista !== "cima") || (topo >= 0 && i < topo) || (interagir && !!o.userData.acao));
      else if (o.userData.pavimento) mostrar(o, true);
    });
  }, [scene, teto, ate, andares, interagir, imersao, vista]);

  // a câmera só volta para a vista pronta quando ela muda (ou outro cômodo): editar o projeto
  // não pode tirar a câmera de onde a pessoa girou
  const caixas = useRef({ todo, piso });
  caixas.current = { todo, piso };
  useEffect(() => {
    if (imersao) return;
    const e = enquadrar(vista, caixas.current.todo, caixas.current.piso);
    camera.position.set(...e.posicao);
    camera.lookAt(...e.alvo);
    if (controles) {
      controles.target.set(...e.alvo);
      controles.update();
    }
  }, [vista, chave, ate, camera, controles, imersao]); // trocar o "mostrar até" reenquadra
  useEffect(() => {
    const e = enquadrar(vista, todo, piso);
    gl.clippingPlanes = e.corte && !imersao ? [new Plane(new Vector3(...e.corte.normal), e.corte.constante)] : [];
  }, [vista, todo, piso, gl, imersao]);

  return (
    <>
    <Contorno scene={scene} selecionado={interagir ? null : selecionado} versao={andou} />
    <primitive
      object={scene}
      onPointerDown={(e: ThreeEvent<PointerEvent>) => {
        if (interagir || !aoArrastar || !selecionado || e.button !== 0) return;
        const id = movelDe(e.object, moveis);
        if (id !== selecionado) return;
        const ini = e.ray.intersectPlane(PISO, new Vector3());
        if (!ini) return;
        e.stopPropagation();
        (e.target as Element).setPointerCapture?.(e.pointerId);
        if (controles) controles.enabled = false; // não gira a câmera enquanto arrasta
        const pecas = pecasDo(scene, id);
        arrasto.current = { id, ini, pecas, bases: pecas.map((p) => p.position.clone()), d: new Vector3() };
      }}
      onPointerUp={(e: ThreeEvent<PointerEvent>) => {
        const a = arrasto.current;
        if (!a) return;
        e.stopPropagation();
        arrasto.current = null;
        if (controles) controles.enabled = true;
        // x do 3D = x da planta; z do 3D = −y da planta (m → mm)
        const dx = Math.round(a.d.x * 1000);
        const dy = Math.round(-a.d.z * 1000);
        if (dx || dy) aoArrastar?.(a.id, [dx, dy]);
      }}
      onClick={(e: ThreeEvent<MouseEvent>) => {
        if (e.delta > 4) return; // arrastou para girar: não é clique
        if (interagir) {
          e.stopPropagation(); // só a peça da frente: não abre a gaveta atrás da porta
          const a = acaoDe(e.object);
          if (a) aoAcionar(a);
          else if (imersao && e.point.y < RENTE_AO_PISO) aoAndar(e.point);
          return;
        }
        if (!aoMovel) return;
        const id = movelDe(e.object, moveis);
        if (id) {
          e.stopPropagation();
          aoMovel(id);
        }
      }}
      // mãozinha em cima de móvel (clicável); fora dele, o cursor de girar/arrastar de sempre
      onPointerMove={(e: ThreeEvent<PointerEvent>) => {
        e.stopPropagation(); // só o objeto mais perto (o que o clique pegaria)
        const a = arrasto.current;
        if (a) {
          const p = e.ray.intersectPlane(PISO, new Vector3());
          if (!p) return;
          const passo = (v: number) => Math.round(v / PASSO_3D) * PASSO_3D;
          a.d.set(passo(p.x - a.ini.x), 0, passo(p.z - a.ini.z));
          a.pecas.forEach((o, i) => o.position.set(a.bases[i].x + a.d.x, a.bases[i].y, a.bases[i].z + a.d.z));
          setAndou((n) => n + 1);
          gl.domElement.style.cursor = "grabbing";
          return;
        }
        if (interagir) {
          const x = acaoDe(e.object);
          const piso = imersao && !x && !e.buttons && e.point.y < RENTE_AO_PISO; // arrastando, olha em volta
          if (imersao) aoPiso(piso ? e.point.clone() : null);
          gl.domElement.style.cursor = x || piso ? "pointer" : "";
          aoApontar(x);
          return;
        }
        const id = movelDe(e.object, moveis);
        gl.domElement.style.cursor = !id || !aoMovel ? "" : id === selecionado && aoArrastar ? "grab" : "pointer";
      }}
      onPointerOut={() => {
        gl.domElement.style.cursor = "";
        if (interagir) aoApontar(null);
        if (imersao) aoPiso(null);
      }}
    />
    </>
  );
}

const botao = (ativo: boolean) =>
  `px-2 py-0.5 text-sm ${opcao(ativo)}`;

/** Visor 3D ao vivo do cômodo ou do pavimento (montado da cena do core): girar (arrastar),
 * zoom (roda), mover (botão direito), vistas prontas com corte da parede do lado da câmera,
 * teto liga/desliga e as cores do painel aplicadas ao vivo (``pintura``). */
export default function Visor3D({
  cena,
  chave,
  pintura = null,
  selecionado = null,
  aoMovel,
  aoArrastar,
  aoGirar,
  moveis = [],
  andares = [],
  ate = null,
  modo,
  aoModo,
  comodo = null,
  comodos = [],
}: {
  /** Cômodo da lista: onde a imersão começa. */
  comodo?: string | null;
  comodos?: { id: string; nome?: string | null }[];
  /** Interagir, noite e o que está aberto: guardado por quem chama, para não se perder ao
   * trocar de cômodo (o visor é remontado). */
  modo: Modo;
  aoModo: (m: (antes: Modo) => Modo) => void;
  /** Casa toda: os andares, de baixo para cima, e até qual mostrar. */
  andares?: string[];
  ate?: string | null;
  /** Arrastar o móvel selecionado pelo piso (deslocamento em mm na planta). */
  aoArrastar?: (id: string, d: [number, number]) => void;
  /** Girar o móvel selecionado 90°. */
  aoGirar?: (id: string) => void;
  /** Ids de todos os móveis (para achar o móvel de uma peça clicada). */
  moveis?: string[];
  cena: Cena3D;
  /** Cômodo ou pavimento mostrado: trocar recoloca a câmera na vista pronta. */
  chave: string;
  pintura?: Pintura | null;
  /** Móvel selecionado: aparece com um contorno em volta. */
  selecionado?: string | null;
  /** Clique num móvel do modelo. */
  aoMovel?: (id: string) => void;
}) {
  const liberada = usePode()("imersao"); // interagir e imersão são do mesmo módulo
  const semPlano = "Não está liberado na sua conta";
  const [vista, setVista] = useState<Vista3D>("cima");
  const [teto, setTeto] = useState(false);
  const { noite, estados } = modo;
  const casa = andares.length > 0;
  const imersao = modo.imersao && !casa; // a casa toda não tem por onde andar entre os andares
  const interagir = modo.interagir || imersao;
  const andando = useRef<Andando>(new Set());
  const [marca, setMarca] = useState<Vector3 | null>(null);
  const [destino, setDestino] = useState<Destino | null>(null);
  // "Ir para": vale até trocar o cômodo na lista de cima
  const [ida, setIda] = useState<{ de: string | null; para: string; vez: number } | null>(null);
  const inicio = ida && ida.de === comodo ? ida.para : comodo;
  const setEstados = (f: (e: Estados) => Estados) => aoModo((m) => ({ ...m, estados: f(m.estados) }));
  const [sobre, setApontada] = useState<Acao | null>(null);
  const acoes = cena.acoes ?? [];
  const apontada = sobre && acoes.find((a) => a.id === sobre.id); // trocou de cômodo: some
  // casa toda: o que é de um andar escondido não acende nem molha
  const visiveis = acoes.filter((a) => {
    const i = andares.indexOf(a.extras?.pavimento ?? "");
    return !ate || i < 0 || i <= andares.indexOf(ate);
  });
  const acesas = acoes.some((a) => a.tipo === "luz" && ligada(a, estados));
  const temLuz = acoes.some((a) => a.tipo === "luz");
  const escuro = interagir && noite;
  const trocarModo = () => {
    setApontada(null);
    aoModo(() => ({ ...MODO_PARADO, interagir: !interagir })); // ao sair, tudo como no desenho
  };
  const trocarImersao = () => {
    setApontada(null);
    setMarca(null);
    setDestino(null);
    setIda(null);
    aoModo((m) => (m.imersao ? sairDaImersao(m) : { ...m, imersao: true }));
  };
  const convidar = apontada && interagir ? convite(apontada, estados) : null;
  const porFora = "arraste o fundo para girar · roda para zoom · botão direito para deslocar a vista";
  const cortada = vista !== "cima" && vista !== "perspectiva" ? " · parede da frente cortada" : "";
  const dica = imersao
    ? `${convidar ?? "Clique no piso para andar até lá, e nas portas e luzes para usar"} · arraste para olhar em volta · setas ou W A S D andam · roda aproxima · Esc sai`
    : interagir
      ? `${convidar ?? "Clique em portas, gavetas, torneiras, luzes, TV e sofá-cama"} · ${porFora}${cortada}`
      : `Clique num móvel para selecionar${aoArrastar ? " · arraste o selecionado para mover" : ""} · ${porFora}${cortada}`;
  return (
    <div className="relative h-full w-full bg-visor">
      <div className="absolute left-3 top-3 z-10 flex flex-wrap gap-1">
        {!imersao && (
          <>
            {VISTAS_3D.map((v) => (
              <button key={v.nome} className={botao(vista === v.nome)} onClick={() => setVista(v.nome)}>
                {v.titulo}
              </button>
            ))}
            <label className="ml-2 flex items-center gap-1 rounded-md border border-linha-forte bg-superficie px-2 py-0.5 text-sm">
              <input type="checkbox" checked={teto} onChange={(e) => setTeto(e.target.checked)} />
              Teto
            </label>
          </>
        )}
        {acoes.length > 0 && !imersao && (
          <button
            className={`ml-2 px-2 py-0.5 text-sm ${opcao(interagir)} disabled:cursor-not-allowed disabled:opacity-45`}
            aria-pressed={interagir}
            disabled={!liberada}
            onClick={trocarModo}
            title={liberada ? "Clique nas portas, gavetas, torneiras e luzes para usá-las" : semPlano}
          >
            <Hand size={14} className="mr-1 inline" />
            Interagir
          </button>
        )}
        <button
          className={`px-2 py-0.5 text-sm ${opcao(imersao)} disabled:cursor-not-allowed disabled:opacity-45`}
          aria-pressed={imersao}
          disabled={casa || !liberada}
          onClick={trocarImersao}
          title={
            !liberada
              ? semPlano
              : casa
              ? "Escolha um cômodo ou o pavimento inteiro para entrar"
              : imersao
                ? "Voltar a ver por fora (Esc)"
                : "Entrar no cômodo: olhar em volta e andar lá dentro"
          }
        >
          {imersao ? <LogOut size={14} className="mr-1 inline" /> : <PersonStanding size={14} className="mr-1 inline" />}
          {imersao ? "Sair da imersão" : "Imersão"}
        </button>
        {imersao && comodos.length > 1 && (
          <select
            className="rounded-md border text-sm"
            aria-label="Ir para o cômodo"
            value=""
            onChange={(e) => {
              const para = e.target.value;
              e.currentTarget.blur(); // as setas do teclado voltam a andar
              setIda((i) => ({ de: comodo, para, vez: (i?.vez ?? 0) + 1 }));
            }}
          >
            <option value="" disabled>
              Ir para…
            </option>
            {comodos.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome ?? c.id}
              </option>
            ))}
          </select>
        )}
        {interagir && (
          <>
            {([true, false] as const).map((abre) => (
              <button
                key={String(abre)}
                className={botao(false)}
                onClick={() => setEstados((e) => todas(acoes, e, "abrir", abre))}
              >
                {abre ? "Abrir tudo" : "Fechar tudo"}
              </button>
            ))}
            {temLuz && (
              <button className={botao(false)} onClick={() => setEstados((e) => todas(acoes, e, "luz", !acesas))}>
                {acesas ? <LightbulbOff size={14} className="mr-1 inline" /> : <Lightbulb size={14} className="mr-1 inline" />}
                {acesas ? "Apagar luzes" : "Acender luzes"}
              </button>
            )}
            <button className={botao(false)} onClick={() => aoModo((m) => ({ ...m, noite: !noite }))}>
              {noite ? <Sun size={14} className="mr-1 inline" /> : <Moon size={14} className="mr-1 inline" />}
              {noite ? "Dia" : "Noite"}
            </button>
          </>
        )}
        {selecionado && aoGirar && !interagir && (
          <button className={`ml-2 px-2 py-0.5 text-sm ${opcao(false)}`} onClick={() => aoGirar(selecionado)} title="Girar o móvel selecionado 90°">
            <RotateCw size={14} className="mr-1 inline" />
            Girar 90°
          </button>
        )}
      </div>
      <p
        className={`absolute bottom-3 left-3 z-10 text-xs ${
          imersao ? "rounded-md bg-superficie/85 px-2 py-0.5 text-tinta" : escuro ? "text-white/80" : "text-tinta-suave"
        }`}
      >
        {dica}
      </p>
      <Canvas camera={{ fov: 45, near: 0.05, far: 200 }} gl={{ localClippingEnabled: true, logarithmicDepthBuffer: true }}>
        {escuro ? (
          <color attach="background" args={["#141922"]} />
        ) : (
          imersao && <color attach="background" args={["#cfe2ee"]} /> // o céu pela janela
        )}
        <ambientLight intensity={escuro ? 0.12 : 0.7} />
        <hemisphereLight args={["#ffffff", "#b9a88f", escuro ? 0.08 : 0.6]} />
        <directionalLight position={[4, 9, 6]} intensity={escuro ? 0.08 : 1.4} />
        {interagir && <Luzes acoes={visiveis} estados={estados} noite={noite} />}
        {interagir && <Agua acoes={visiveis} estados={estados} />}
        {imersao && (
          <Imersao
            cena={cena}
            comodo={inicio}
            partida={`${chave}|${inicio}|${ida?.vez ?? 0}`}
            destino={destino}
            andando={andando}
            acoes={acoes}
            estados={estados}
            aoAbrir={(a) => setEstados((e) => ({ ...e, [a.id]: true }))}
            aoSair={trocarImersao}
          />
        )}
        {imersao && marca && <MarcaNoPiso ponto={marca} />}
        <Modelo
          cena={cena}
          chave={chave}
          vista={vista}
          teto={teto}
          pintura={pintura}
          selecionado={selecionado}
          aoMovel={aoMovel}
          aoArrastar={aoArrastar}
          moveis={moveis}
          andares={andares}
          ate={ate}
          interagir={interagir}
          imersao={imersao}
          aoPiso={setMarca}
          aoAndar={(p) => setDestino({ p: pontoDaPlanta(p) })}
          estados={estados}
          aoAcionar={(a) => setEstados((e) => alternar(a, e))}
          aoApontar={setApontada}
        />
        {!imersao && <OrbitControls makeDefault enableDamping={false} />}
      </Canvas>
      {imersao && <SetasDeAndar andando={andando} />}
    </div>
  );
}
