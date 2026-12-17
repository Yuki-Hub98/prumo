import { Component, lazy, type MutableRefObject, type ReactNode, Suspense, useCallback, useEffect, useState } from "react";
import { BotaoTema } from "../componentes/BotaoTema";
import { Logo } from "../componentes/Logo";
import { temaAtual } from "../tema";
import type { Estado } from "./CenaLogin";
import { area, CASAS, type Quadro } from "./casas";
import { MENOS_MOVIMENTO, menosMovimento } from "./movimento";

// three.js é pesado: o formulário aparece na hora e a cena entra quando chegar
const CenaLogin = lazy(() => import("./CenaLogin"));

/** Sem 3D (placa antiga, navegador sem WebGL) fica só o papel quadriculado. */
class SemQuebrar extends Component<{ children: ReactNode }, { quebrou: boolean }> {
  state = { quebrou: false };
  static getDerivedStateFromError() {
    return { quebrou: true };
  }
  render() {
    return this.state.quebrou ? null : this.props.children;
  }
}

function temWebGL(): boolean {
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return false;
  }
}

/** Fundo da entrada: casas que se montam atrás do cartão (``children``). */
export function Palco({ titulo, estado = "livre", empurrao, children }: { titulo: string; estado?: Estado; empurrao: MutableRefObject<number>; children: ReactNode }) {
  const [tresD] = useState(temWebGL);
  const [parada, setParada] = useState(menosMovimento);
  const [tema, setTema] = useState(temaAtual);
  const [indice, setIndice] = useState(0);
  const [passo, setPasso] = useState<Quadro["passo"]>("Riscando a planta");
  const [pronta, setPronta] = useState(false);
  useEffect(() => {
    const trocar = () => setTema(temaAtual());
    const mq = window.matchMedia(MENOS_MOVIMENTO);
    const mudou = () => setParada(mq.matches);
    window.addEventListener("prumo-tema", trocar);
    mq.addEventListener("change", mudou);
    return () => {
      window.removeEventListener("prumo-tema", trocar);
      mq.removeEventListener("change", mudou);
    };
  }, []);
  const proxima = useCallback(() => setIndice((i) => (i + 1) % CASAS.length), []);
  const aoPronta = useCallback(() => setPronta(true), []);
  const casa = CASAS[indice];
  const entrando = estado === "entrando";
  return (
    <main className="papel-quadriculado relative min-h-dvh overflow-hidden">
      {tresD && (
        <div aria-hidden="true" className={`absolute inset-0 cursor-grab transition-opacity duration-700 active:cursor-grabbing ${pronta ? "bg-papel opacity-100" : "opacity-0"}`}>
          <SemQuebrar>
            <Suspense fallback={null}>
              <CenaLogin tema={tema} indice={indice} parada={parada} estado={estado} empurrao={empurrao} aoPasso={setPasso} aoFim={proxima} aoPronta={aoPronta} />
            </Suspense>
          </SemQuebrar>
        </div>
      )}
      <div className={`pointer-events-none relative z-10 flex min-h-dvh flex-col justify-between transition-opacity duration-500 ${entrando ? "opacity-0" : ""}`}>
        <header className="pointer-events-auto flex items-center justify-between gap-3 p-4 lado:max-[899px]:justify-start min-[900px]:p-6">
          <span className="rounded-md bg-papel p-1">
            <Logo altura={36} />
          </span>
          <span className="rounded-md bg-papel">
            <BotaoTema />
          </span>
        </header>
        {pronta && (
          <footer className="hidden p-6 lado:[@media(min-height:561px)]:block">
            <p className="font-cond text-3xl font-semibold">Medido é diferente de chutado.</p>
            <p className="mt-1 text-sm text-tinta-suave">
              {casa.nome} · <span className="num">{area(casa).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} m²</span> · {passo}
            </p>
            <div className="pointer-events-auto mt-3 flex gap-4 text-sm">
              {CASAS.map((c, i) => (
                <button
                  key={c.nome}
                  type="button"
                  aria-pressed={i === indice}
                  className={`border-b-2 pb-1 ${i === indice ? "border-tinta text-tinta" : "border-transparent text-tinta-suave hover:text-tinta"}`}
                  onClick={() => setIndice(i)}
                >
                  {c.nome}
                </button>
              ))}
            </div>
          </footer>
        )}
      </div>
      <div
        className={`pointer-events-none absolute inset-x-0 bottom-0 top-[38dvh] z-20 flex items-start justify-center overflow-y-auto p-4 transition-[opacity,translate] duration-500 lado:inset-y-0 lado:left-auto lado:w-[360px] lado:p-4 lado:min-[900px]:w-[460px] lado:min-[900px]:p-8 ${entrando ? "translate-y-4 opacity-0" : ""}`}
      >
        <section className="pointer-events-auto w-full max-w-sm lado:my-auto rounded-lg border border-linha-forte bg-superficie p-6 shadow-flutuante">
          <h1 className="mb-4 text-lg font-semibold">{titulo}</h1>
          {children}
        </section>
      </div>
      {/* a casa "abre" para a tela de projetos, que tem o fundo de papel */}
      <div className={`pointer-events-none absolute inset-0 z-30 bg-papel ${entrando ? "opacity-100 transition-opacity delay-[1150ms] duration-500" : "opacity-0"}`} />
    </main>
  );
}
