/** Imersão: a pessoa dentro do cômodo, na altura dos olhos. Arrastar olha em volta, o clique
 * no piso, as setas da tela e as do teclado andam (``andar.ts`` diz por onde dá). */

import { useFrame, useThree } from "@react-three/fiber";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp } from "lucide-react";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import { DoubleSide, PerspectiveCamera, Shape, type Vector3 } from "three";
import { type Acao, type Estados, ligada } from "./acoes";
import { caminho, inicioEm, livreEm, type Mapa, montarMapa, OLHOS, passo, type Ponto } from "./andar";
import { type Cena3D, paraThree } from "./montarCena";
import { comecarOlhando, girarOlhar, type Olhar, rumo } from "./olhar";

/** mm por segundo: andando sem pressa. */
const VELOCIDADE = 1500;
const ABERTURA = 65;
/** Porta fechada abre quando se chega a esta distância dela (mm). */
const PERTO_DA_PORTA = 900;

export type Direcao = "frente" | "tras" | "esquerda" | "direita";
/** Setas apertadas agora (tela e teclado). */
export type Andando = Set<Direcao>;

const TECLAS: Record<string, Direcao> = {
  arrowup: "frente",
  w: "frente",
  arrowdown: "tras",
  s: "tras",
  arrowleft: "esquerda",
  a: "esquerda",
  arrowright: "direita",
  d: "direita",
};

/** Ponto clicado no piso; objeto novo a cada clique. */
export type Destino = { p: Ponto };

export const pontoDaPlanta = (v: Vector3): Ponto => [v.x * 1000, -v.z * 1000];

const digitando = (alvo: EventTarget | null) =>
  alvo instanceof HTMLElement && (alvo.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(alvo.tagName));

export function Imersao({
  cena,
  comodo,
  partida,
  destino,
  andando,
  acoes,
  estados,
  aoAbrir,
  aoSair,
}: {
  cena: Cena3D;
  /** Cômodo onde começar. */
  comodo: string | null;
  /** Mudou: volta para o meio do cômodo. */
  partida: string;
  destino: Destino | null;
  andando: RefObject<Andando>;
  acoes: Acao[];
  estados: Estados;
  aoAbrir: (a: Acao) => void;
  aoSair: () => void;
}) {
  const camera = useThree((s) => s.camera);
  const tela = useThree((s) => s.gl.domElement);
  const mapa = useMemo(() => montarMapa(cena), [cena]);
  const onde = useRef<Ponto>([0, 0]);
  const olhar = useRef<Olhar>({ giro: 0, altura: 0 });
  const rota = useRef<Ponto[]>([]);
  const atual = useRef<{ mapa: Mapa | null; partida: string | null }>({ mapa: null, partida: null });

  // portas entre os cômodos desenhados: o meio da soleira de cada uma
  const portas = useMemo(() => {
    const por = new Map(acoes.map((a) => [a.id, a]));
    if (!mapa || mapa.pisos.size < 2) return []; // um cômodo só: não sai dele
    return cena.prismas.flatMap((p) => {
      const a = p.nome.startsWith("soleira-") ? por.get(`abertura/${p.extras?.abertura}`) : undefined;
      const n = p.contorno.length;
      return a ? [{ a, p: [0, 1].map((k) => p.contorno.reduce((s, c) => s + c[k], 0) / n) as Ponto }] : [];
    });
  }, [cena, acoes, mapa]);

  // outro cômodo: começa no meio dele. Só o projeto mudou: fica onde está, se ainda couber
  useEffect(() => {
    if (!mapa) return;
    const comecar = atual.current.partida !== partida;
    if (comecar || !livreEm(mapa, onde.current)) {
      onde.current = inicioEm(mapa, comodo);
      if (comecar) olhar.current = comecarOlhando(mapa, comodo, onde.current);
    }
    rota.current = [];
    atual.current = { mapa, partida };
  }, [mapa, partida, comodo]);

  useEffect(() => {
    if (mapa && destino) rota.current = caminho(mapa, onde.current, destino.p);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só um clique novo muda a rota
  }, [destino]);

  useEffect(() => {
    if (!(camera instanceof PerspectiveCamera)) return;
    const antes = camera.fov;
    camera.rotation.order = "YXZ"; // gira de pé, sem entortar o horizonte
    camera.fov = ABERTURA;
    camera.updateProjectionMatrix();
    let arrasto: { id: number; x: number; y: number } | null = null;
    const descer = (e: PointerEvent) => {
      if (arrasto) return;
      arrasto = { id: e.pointerId, x: e.clientX, y: e.clientY };
      tela.setPointerCapture(e.pointerId);
    };
    const mover = (e: PointerEvent) => {
      if (arrasto?.id !== e.pointerId) return;
      // a cena vem junto com o mouse: o ponto agarrado fica embaixo dele
      const porPixel = (camera.fov * Math.PI) / 180 / tela.clientHeight;
      olhar.current = girarOlhar(olhar.current, (e.clientX - arrasto.x) * porPixel, (e.clientY - arrasto.y) * porPixel);
      arrasto = { id: e.pointerId, x: e.clientX, y: e.clientY };
    };
    const soltar = (e: PointerEvent) => {
      if (arrasto?.id === e.pointerId) arrasto = null;
    };
    const roda = (e: WheelEvent) => {
      e.preventDefault();
      camera.fov = Math.min(85, Math.max(30, camera.fov + Math.sign(e.deltaY) * 4));
      camera.updateProjectionMatrix();
    };
    tela.addEventListener("pointerdown", descer);
    tela.addEventListener("pointermove", mover);
    tela.addEventListener("pointerup", soltar);
    tela.addEventListener("pointercancel", soltar);
    tela.addEventListener("wheel", roda, { passive: false });
    return () => {
      tela.removeEventListener("pointerdown", descer);
      tela.removeEventListener("pointermove", mover);
      tela.removeEventListener("pointerup", soltar);
      tela.removeEventListener("pointercancel", soltar);
      tela.removeEventListener("wheel", roda);
      camera.rotation.order = "XYZ";
      camera.fov = antes;
      camera.updateProjectionMatrix();
    };
  }, [camera, tela]);

  const sair = useRef(aoSair);
  sair.current = aoSair;
  useEffect(() => {
    const setas = andando.current;
    const descer = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || digitando(e.target)) return;
      if (e.key === "Escape") return sair.current();
      const d = TECLAS[e.key.toLowerCase()];
      if (!d) return;
      e.preventDefault(); // a seta não rola a página
      setas.add(d);
    };
    const subir = (e: KeyboardEvent) => {
      const d = TECLAS[e.key.toLowerCase()];
      if (d) setas.delete(d);
    };
    const parar = () => setas.clear();
    window.addEventListener("keydown", descer);
    window.addEventListener("keyup", subir);
    window.addEventListener("blur", parar);
    return () => {
      window.removeEventListener("keydown", descer);
      window.removeEventListener("keyup", subir);
      window.removeEventListener("blur", parar);
      setas.clear();
    };
  }, [andando]);

  useFrame((_, dt) => {
    if (!mapa) return;
    const antes = onde.current;
    let resta = VELOCIDADE * Math.min(dt, 0.05);
    const setas = andando.current;
    const frente = Number(setas.has("frente")) - Number(setas.has("tras"));
    const lado = Number(setas.has("direita")) - Number(setas.has("esquerda"));
    if (frente || lado) {
      rota.current = [];
      const [fx, fy] = rumo(olhar.current.giro);
      const v = resta / Math.hypot(frente, lado);
      onde.current = passo(mapa, antes, [(fx * frente + fy * lado) * v, (fy * frente - fx * lado) * v]);
    } else
      while (rota.current.length && resta > 0) {
        const [x, y] = onde.current;
        const [tx, ty] = rota.current[0];
        const d = Math.hypot(tx - x, ty - y);
        if (d <= resta) {
          onde.current = [tx, ty];
          rota.current.shift();
        } else onde.current = [x + ((tx - x) * resta) / d, y + ((ty - y) * resta) / d];
        resta -= d;
      }
    const agora = onde.current;
    for (const { a, p } of portas) {
      const d = Math.hypot(agora[0] - p[0], agora[1] - p[1]);
      // só chegando perto: dá para fechar a porta ao passar
      if (d < PERTO_DA_PORTA && d < Math.hypot(antes[0] - p[0], antes[1] - p[1]) && !ligada(a, estados)) aoAbrir(a);
    }
    camera.position.set(...paraThree(agora[0], agora[1], OLHOS));
    camera.rotation.set(olhar.current.altura, olhar.current.giro, 0);
  });
  return null;
}

/** Onde o clique leva: um alvo no piso com a seta apontando para lá (como no Street View). */
export function MarcaNoPiso({ ponto }: { ponto: Vector3 }) {
  const camera = useThree((s) => s.camera);
  const seta = useMemo(() => {
    const s = new Shape();
    s.moveTo(0, 0.1);
    s.lineTo(0.09, -0.07);
    s.lineTo(0, -0.025);
    s.lineTo(-0.09, -0.07);
    s.closePath();
    return s;
  }, []);
  const giro = Math.atan2(camera.position.x - ponto.x, camera.position.z - ponto.z);
  const nada = () => null; // a marca não pode pegar o clique
  return (
    <group position={[ponto.x, ponto.y + 0.012, ponto.z]} rotation={[0, giro, 0]}>
      <group rotation={[-Math.PI / 2, 0, 0]}>
        <mesh raycast={nada}>
          <ringGeometry args={[0.16, 0.2, 40]} />
          <meshBasicMaterial color="#f2b200" transparent opacity={0.9} side={DoubleSide} depthWrite={false} />
        </mesh>
        <mesh raycast={nada}>
          <shapeGeometry args={[seta]} />
          <meshBasicMaterial color="#f2b200" transparent opacity={0.9} side={DoubleSide} depthWrite={false} />
        </mesh>
      </group>
    </group>
  );
}

const SETAS: { d: Direcao; nome: string; lugar: string; Icone: typeof ArrowUp }[] = [
  { d: "frente", nome: "Andar para a frente", lugar: "col-start-2 row-start-1", Icone: ArrowUp },
  { d: "esquerda", nome: "Andar para a esquerda", lugar: "col-start-1 row-start-2", Icone: ArrowLeft },
  { d: "tras", nome: "Andar para trás", lugar: "col-start-2 row-start-2", Icone: ArrowDown },
  { d: "direita", nome: "Andar para a direita", lugar: "col-start-3 row-start-2", Icone: ArrowRight },
];
/** Um toque rápido na seta ainda dá um passo (ms). */
const UM_PASSO = 400;

/** Setas na tela: um toque dá um passo, segurar continua andando. */
export function SetasDeAndar({ andando }: { andando: RefObject<Andando> }) {
  const desde = useRef(0);
  const apertar = (d: Direcao) => {
    desde.current = performance.now();
    andando.current.add(d);
  };
  const soltar = (d: Direcao) => {
    if (!andando.current.has(d)) return;
    setTimeout(() => andando.current.delete(d), Math.max(0, UM_PASSO - (performance.now() - desde.current)));
  };
  return (
    <div className="absolute bottom-10 left-1/2 z-10 grid -translate-x-1/2 grid-cols-3 gap-1.5" role="group" aria-label="Andar">
      {SETAS.map(({ d, nome, lugar, Icone }) => (
        <button
          key={d}
          type="button"
          aria-label={nome}
          title={nome}
          className={`${lugar} grid size-11 touch-none place-items-center rounded-full border border-linha-forte bg-superficie/85 text-tinta shadow-flutuante hover:bg-superficie active:bg-trena active:text-trena-sobre`}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            apertar(d);
          }}
          onPointerUp={() => soltar(d)}
          onPointerCancel={() => soltar(d)}
          onClick={(e) => {
            if (e.detail !== 0) return; // mouse e dedo já andaram no pointerdown
            apertar(d);
            soltar(d);
          }}
        >
          <Icone size={22} />
        </button>
      ))}
    </div>
  );
}
