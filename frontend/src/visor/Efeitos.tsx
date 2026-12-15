/** O que a ação põe na cena além de mexer peças: a luz que a lâmpada joga e a água caindo. */

import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import { BufferAttribute, BufferGeometry } from "three";
import { type Acao, type Estados, ligada } from "./acoes";
import { paraThree } from "./montarCena";

type V3 = [number, number, number];

/** Luzes de verdade ao mesmo tempo: cada uma pesa em todos os materiais do modelo. */
const MAX_LUZES = 14;

export function Luzes({ acoes, estados, noite }: { acoes: Acao[]; estados: Estados; noite: boolean }) {
  const pontos = acoes
    .filter((a) => (a.tipo === "luz" || a.tipo === "fogo") && ligada(a, estados))
    .flatMap((a) => (a.pontos ?? []).map((p, i) => ({ a, p: paraThree(...(p as V3)), k: `${a.id}${i}` })));
  // sempre a mesma quantidade de luzes: mudar o número recompila os materiais e trava a tela
  return (
    <>
      {Array.from({ length: MAX_LUZES }, (_, i) => {
        const x = pontos[i];
        const boca = x?.a.tipo === "fogo";
        return (
          <pointLight
            key={i}
            position={x?.p ?? [0, -50, 0]}
            color={x?.a.cor ?? "#ffffff"}
            intensity={!x ? 0 : (noite ? 5 : 1.6) * (boca ? 0.25 : 1)}
            distance={boca ? 1.5 : 6}
            decay={1.6}
          />
        );
      })}
    </>
  );
}

const GRAVIDADE = 9.8;

/** Água: riscos curtos caindo da saída até a cuba ou o piso. */
function Jato({ acao, ponto }: { acao: Acao; ponto: V3 }) {
  const [x, y, z] = paraThree(...ponto);
  const queda = Math.max(0.02, (ponto[2] - (acao.ate ?? 0)) / 1000);
  const raio = (acao.raio ?? 5) / 1000;
  const chuva = raio > 0.03;
  const n = chuva ? 320 : 90;
  const gotas = useMemo(
    () =>
      Array.from({ length: n }, (_, i) => {
        const ang = i * 2.399963;
        const r = raio * Math.sqrt((i + 0.5) / n);
        return { x: Math.cos(ang) * r, z: Math.sin(ang) * r, fase: (i * Math.SQRT2) % 1 };
      }),
    [n, raio],
  );
  const geo = useMemo(() => {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(new Float32Array(n * 6), 3));
    return g;
  }, [n]);
  useEffect(() => () => geo.dispose(), [geo]);
  const v0 = chuva ? 2.2 : 1.1;
  const tempo = (-v0 + Math.sqrt(v0 * v0 + 2 * GRAVIDADE * queda)) / GRAVIDADE;
  useFrame(({ clock }) => {
    const pos = geo.getAttribute("position") as BufferAttribute;
    const cai = (t: number) => Math.min(queda, v0 * t + (GRAVIDADE * t * t) / 2);
    gotas.forEach((g, i) => {
      const t = ((clock.elapsedTime / tempo + g.fase) % 1) * tempo;
      const abre = chuva ? 1 + t * 0.9 : 1; // o chuveiro abre um pouco no caminho
      pos.setXYZ(2 * i, g.x * abre, -cai(t), g.z * abre);
      pos.setXYZ(2 * i + 1, g.x * abre, -cai(t + (chuva ? 0.016 : 0.03)), g.z * abre);
    });
    pos.needsUpdate = true;
  });
  return (
    <group position={[x, y, z]}>
      <lineSegments geometry={geo} frustumCulled={false} raycast={() => null}>
        <lineBasicMaterial color="#8fc6ea" transparent opacity={0.75} />
      </lineSegments>
      {!chuva && (
        <mesh position={[0, -queda / 2, 0]} raycast={() => null}>
          <cylinderGeometry args={[raio, raio * 0.75, queda, 12]} />
          <meshStandardMaterial color="#a9d4ee" transparent opacity={0.55} roughness={0.1} />
        </mesh>
      )}
    </group>
  );
}

export function Agua({ acoes, estados }: { acoes: Acao[]; estados: Estados }) {
  return (
    <>
      {acoes
        .filter((a) => a.tipo === "agua" && ligada(a, estados))
        .flatMap((a) => (a.pontos ?? []).map((p, i) => <Jato key={`${a.id}${i}`} acao={a} ponto={p as V3} />))}
    </>
  );
}
