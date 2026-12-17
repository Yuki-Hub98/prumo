import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Color, type Group } from "three";
import type { Tema } from "../tema";
import { CasaViva, CORES, type Cores, Leitor, Luzes, type Obra, Papel, Prumo, type Relogio, Risco, Tempo } from "./CenaLogin";
import { CASAS, laterais, PASSOS, quadro } from "./casas";

/** Câmera parada, de cima e de frente; quem gira são as casas. */
const ALTO = 0.6;
const LONGE = 120;
const QUADROS_POR_SEGUNDO = 30;

const nada = () => {};

/** Uma casa de um lado: mesmo ciclo da entrada, sem cotas, sombras nem luz de dentro. */
function Lado({ lado, cores, parada }: { lado: -1 | 1; cores: Cores; parada: boolean }) {
  const [feitas, setFeitas] = useState(0);
  // os lados andam meio ciclo separados, e nunca com a mesma casa
  const casa = CASAS[(feitas + (lado < 0 ? 0 : 1)) % CASAS.length];
  const adianto = lado > 0 && feitas === 0 ? PASSOS.fim / 2 : 0;
  const proxima = useCallback(() => setFeitas((n) => n + 1), []);
  const relogio: Relogio = useRef({ t: 0, q: quadro(0), entrando: 0 });
  const toque = useRef({ x: 0, z: 0, em: -99 });
  const empurrao = useRef(0);
  const obra: Obra = useMemo(
    () => ({ corte: { value: -1 }, faixa: { value: 0 }, trena: { value: new Color(cores.trena) }, fantasma: { value: 0 } }),
    [cores],
  );
  const grupo = useRef<Group>(null);
  const giro = useRef(0);
  const { size } = useThree();
  useFrame((_, dt) => {
    const l = laterais(size.width, size.height);
    if (!l || !grupo.current) return;
    if (!parada) giro.current += Math.min(dt, 0.05) * 0.05;
    const [x, y] = lado < 0 ? l.esquerda : l.direita;
    grupo.current.position.set(x / l.escala, 0, y / l.escala / Math.sin(ALTO));
    grupo.current.rotation.y = -lado * (0.6 + giro.current);
  });
  return (
    <group ref={grupo}>
      <Tempo casa={casa} relogio={relogio} obra={obra} parada={parada} estado="livre" adianto={adianto} aoPasso={nada} aoFim={proxima} />
      <Papel cores={cores} relogio={relogio} toque={toque} alcance={[4, 8.5]} />
      <Risco casa={casa} cores={cores} relogio={relogio} />
      <CasaViva key={casa.nome} casa={casa} cores={cores} relogio={relogio} obra={obra} acesa={false} />
      <Leitor casa={casa} cores={cores} relogio={relogio} />
      <Prumo casa={casa} cores={cores} relogio={relogio} toque={toque} empurrao={empurrao} parada={parada} fio={60} />
    </group>
  );
}

/** Escala da câmera e o ritmo: metade dos quadros da entrada, e nada com a aba escondida. */
function Ritmo({ parada }: { parada: boolean }) {
  const { camera, size, invalidate } = useThree();
  useEffect(() => {
    camera.position.set(0, Math.sin(ALTO) * LONGE, Math.cos(ALTO) * LONGE);
    camera.lookAt(0, 0, 0);
    camera.zoom = laterais(size.width, size.height)?.escala ?? 20;
    camera.updateProjectionMatrix();
    invalidate();
  }, [camera, size, invalidate]);
  useEffect(() => {
    if (parada) return invalidate();
    const id = setInterval(() => !document.hidden && invalidate(), 1000 / QUADROS_POR_SEGUNDO);
    return () => clearInterval(id);
  }, [parada, invalidate]);
  return null;
}

export default function CenaLaterais({ tema, parada, aoPronta }: { tema: Tema; parada: boolean; aoPronta: () => void }) {
  return (
    <Canvas orthographic frameloop="demand" dpr={[1, 1.5]} camera={{ near: 1, far: 320 }} onCreated={aoPronta}>
      <Ritmo parada={parada} />
      <Luzes escuro={tema === "escuro"} sombras={false} />
      <Lado lado={-1} cores={CORES[tema]} parada={parada} />
      <Lado lado={1} cores={CORES[tema]} parada={parada} />
    </Canvas>
  );
}
