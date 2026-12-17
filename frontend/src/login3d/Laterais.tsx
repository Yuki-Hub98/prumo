import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { SemQuebrar, useAmbiente } from "./ambiente";
import { laterais } from "./casas";

const CenaLaterais = lazy(() => import("./CenaLaterais"));

/** Casas se montando dos dois lados da tela de projetos. Só enfeite: não recebe clique, e em
 * tela sem lateral (celular) nem é carregada. */
export function Laterais() {
  const { tresD, tema, parada } = useAmbiente();
  const [cabe, setCabe] = useState(() => laterais(window.innerWidth, window.innerHeight) !== null);
  const [pronta, setPronta] = useState(false);
  useEffect(() => {
    const medir = () => setCabe(laterais(window.innerWidth, window.innerHeight) !== null);
    window.addEventListener("resize", medir);
    return () => window.removeEventListener("resize", medir);
  }, []);
  const aoPronta = useCallback(() => setPronta(true), []);
  if (!tresD || !cabe) return null;
  return (
    <div aria-hidden="true" className={`pointer-events-none absolute inset-0 transition-opacity duration-1000 ${pronta ? "opacity-100" : "opacity-0"}`}>
      <SemQuebrar>
        <Suspense fallback={null}>
          <CenaLaterais tema={tema} parada={parada} aoPronta={aoPronta} />
        </Suspense>
      </SemQuebrar>
    </div>
  );
}
