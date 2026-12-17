import { PerformanceMonitor } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { type MutableRefObject, useEffect, useMemo, useRef, useState } from "react";
import {
  BoxGeometry,
  BufferGeometry,
  Color,
  CylinderGeometry,
  DoubleSide,
  EdgesGeometry,
  ExtrudeGeometry,
  Float32BufferAttribute,
  type Group,
  type HemisphereLight,
  LineBasicMaterial,
  type Material,
  type Mesh,
  MeshDepthMaterial,
  MeshStandardMaterial,
  Path,
  type PerspectiveCamera,
  type PointLight,
  RGBADepthPacking,
  ShaderMaterial,
  Shape,
  Vector2,
  Vector3,
} from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Tema } from "../tema";
import {
  alturaParedes,
  alturaTotal,
  type Andar,
  type Bloco,
  type Casa,
  CASAS,
  CUMEEIRA,
  distancia,
  ESPESSURA,
  espaco,
  type Parede,
  PASSOS,
  ponta,
  type Quadro,
  quadro,
  type Tom,
  tracos,
} from "./casas";

const CAMPO = 32;
export const SEGUNDOS_ENTRANDO = 1.7;

export const CORES = {
  claro: { papel: "#f6f4ee", malha: "#cfc8b6", tinta: "#1e2124", parede: "#fffdf8", laje: "#e9e4d8", vidro: "#b9cdd6", madeira: "#c39a6b", tecido: "#7d8a91", claro: "#ffffff", escuro: "#4a4f55", planta: "#5f8a5a", trena: "#f2b200", projeto: "#1f5fa8", telhado: "#d9d2c2" },
  escuro: { papel: "#121416", malha: "#3a4046", tinta: "#eceae4", parede: "#5f6265", laje: "#484b4e", vidro: "#5d7886", madeira: "#8d6a45", tecido: "#55636c", claro: "#a9aeb3", escuro: "#2b3035", planta: "#4c7350", trena: "#f5ba14", projeto: "#6aa6ee", telhado: "#4e5154" },
} as const;
export type Cores = Record<keyof (typeof CORES)["claro"], string>;

// ---------------------------------------------------------------- material que se constrói

/** Altura até onde a casa existe, dividida por todos os materiais dela. */
export type Obra = { corte: { value: number }; faixa: { value: number }; trena: { value: Color }; fantasma: { value: number } };

function comCorte<M extends Material>(m: M, obra: Obra, tipo: "cheio" | "linha" | "sombra"): M {
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { uCorte: obra.corte, uFaixa: obra.faixa, uTrena: obra.trena, uFantasma: obra.fantasma });
    s.vertexShader = `varying float vAlt;\nvarying vec3 vOnde;\n${s.vertexShader}`.replace("#include <begin_vertex>", "#include <begin_vertex>\nvAlt = position.y; vOnde = position;");
    s.fragmentShader = `varying float vAlt;\nvarying vec3 vOnde;\nuniform float uCorte, uFaixa, uFantasma;\nuniform vec3 uTrena;\n${s.fragmentShader}`;
    if (tipo === "linha")
      // o que ainda não foi construído aparece como risco fraco
      s.fragmentShader = s.fragmentShader.replace("#include <color_fragment>", "#include <color_fragment>\nif (vAlt > uCorte) diffuseColor.a *= uFantasma;");
    else {
      s.fragmentShader = s.fragmentShader.replace("#include <clipping_planes_fragment>", "#include <clipping_planes_fragment>\nif (vAlt > uCorte) discard;");
      // a faixa do leitor, na altura em que a obra está, e a malha de 25 cm que ela deixa atrás
      s.fragmentShader = s.fragmentShader.replace(
        "#include <emissivemap_fragment>",
        `#include <emissivemap_fragment>
        float atras = uCorte - vAlt;
        vec3 passo = fwidth(vOnde * 4.);
        // face reta: num dos eixos nada muda (passo 0), e ele não conta para a malha
        vec3 grade = abs(fract(vOnde * 4. - .5) - .5) / max(passo, 1e-4) + (1. - step(1e-4, passo)) * 10.;
        float fio = 1. - min(min(grade.y, min(grade.x, grade.z)), 1.);
        totalEmissiveRadiance += uTrena * uFaixa * ((1. - smoothstep(0., .1, atras)) * 1.5 + (1. - smoothstep(0., 1.3, atras)) * fio * .8);`,
      );
    }
  };
  m.customProgramCacheKey = () => `obra-${tipo}`;
  return m;
}

// ---------------------------------------------------------------- geometria

function geometriaParede(p: Parede, andar: Andar): BufferGeometry {
  const [dx, dz] = [p.ate[0] - p.de[0], p.ate[1] - p.de[1]];
  const comp = Math.hypot(dx, dz);
  const alt = andar.alt;
  const meia = ESPESSURA / 2;
  const sobra = p.fora ? meia : 0;
  // o contorno desce e sobe nas portas; janela é furo
  const forma = new Shape().moveTo(-sobra, 0);
  for (const v of (p.vaos ?? []).filter((x) => x.piso === 0))
    forma.lineTo(v.d, 0).lineTo(v.d, v.alt).lineTo(v.d + v.larg, v.alt).lineTo(v.d + v.larg, 0);
  forma.lineTo(comp + sobra, 0).lineTo(comp + sobra, alt).lineTo(-sobra, alt).closePath();
  for (const v of (p.vaos ?? []).filter((x) => x.piso > 0))
    forma.holes.push(
      new Path().moveTo(v.d, v.piso).lineTo(v.d, v.piso + v.alt).lineTo(v.d + v.larg, v.piso + v.alt).lineTo(v.d + v.larg, v.piso).closePath(),
    );
  return new ExtrudeGeometry(forma, { depth: ESPESSURA, bevelEnabled: false })
    .translate(0, 0, -meia)
    .rotateY(-Math.atan2(dz, dx))
    .translate(p.de[0], andar.y, p.de[1]);
}

function vidros(andar: Andar): BufferGeometry[] {
  return andar.paredes.flatMap((p) => {
    const [dx, dz] = [p.ate[0] - p.de[0], p.ate[1] - p.de[1]];
    const comp = Math.hypot(dx, dz);
    return (p.vaos ?? [])
      .filter((v) => v.vidro)
      .map((v) => {
        const k = (v.d + v.larg / 2) / comp;
        return new BoxGeometry(v.larg, v.alt, 0.03)
          .rotateY(-Math.atan2(dz, dx))
          .translate(p.de[0] + dx * k, andar.y + v.piso + v.alt / 2, p.de[1] + dz * k);
      });
  });
}

const caixa = (m: Bloco) => new BoxGeometry(m.l, m.a, m.p).translate(m.x, m.y + m.a / 2, m.z);
const arestas = (gs: BufferGeometry[]) => mergeGeometries(gs.map((g) => new EdgesGeometry(g, 25)));

/** Os dois triângulos de parede que fecham o telhado dos lados; sobem junto com ele. */
function empenas(c: Casa): BufferGeometry | null {
  if (c.telhado !== "duas-aguas") return null;
  const b = c.p / 2;
  const topo = CUMEEIRA * (b / (b + 0.5)) - 0.05;
  const tri = new Shape().moveTo(-b, 0).lineTo(0, topo).lineTo(b, 0).closePath();
  return mergeGeometries(
    [-1, 1].map((l) =>
      new ExtrudeGeometry(tri, { depth: ESPESSURA, bevelEnabled: false })
        .translate(0, 0, -ESPESSURA / 2)
        .rotateY(Math.PI / 2)
        .translate((l * c.l) / 2, alturaParedes(c), 0),
    ),
  );
}

function geometriaTelhado(c: Casa): BufferGeometry | null {
  const y = alturaParedes(c);
  if (c.telhado === "plano") return new BoxGeometry(c.l + 0.5, 0.35, c.p + 0.5).translate(0, y + 0.175, 0);
  if (c.telhado !== "duas-aguas") return null;
  const b = c.p / 2 + 0.5;
  const perfil = new Shape().moveTo(-b, 0).lineTo(0, CUMEEIRA).lineTo(b, 0).lineTo(b - 0.25, 0).lineTo(0, CUMEEIRA - 0.2).lineTo(-b + 0.25, 0).closePath();
  return new ExtrudeGeometry(perfil, { depth: c.l + 0.8, bevelEnabled: false })
    .translate(0, 0, -(c.l + 0.8) / 2)
    .rotateY(Math.PI / 2)
    .translate(0, y, 0);
}

const TONS: Tom[] = ["madeira", "tecido", "claro", "escuro", "planta"];

function usePecas(casa: Casa) {
  const pecas = useMemo(
    () => ({
      andares: casa.andares.map((a) => {
        const paredes = a.paredes.map((p) => geometriaParede(p, a));
        const laje = new BoxGeometry(casa.l + 0.3, 0.2, casa.p + 0.3).translate(0, a.y - 0.1, 0);
        const moveis = a.moveis.map((m) => ({ tom: m.tom, g: caixa(m) }));
        return {
          paredes: mergeGeometries(paredes),
          laje,
          vidros: mergeGeometries(vidros(a)),
          moveis: TONS.flatMap((tom) => {
            const gs = moveis.filter((m) => m.tom === tom).map((m) => m.g);
            return gs.length ? [{ tom, g: mergeGeometries(gs) }] : [];
          }),
          linhas: arestas([...paredes, laje, ...moveis.map((m) => m.g)]),
        };
      }),
      telhado: geometriaTelhado(casa),
      empenas: empenas(casa),
    }),
    [casa],
  );
  useEffect(
    () => () => {
      for (const a of pecas.andares) [a.paredes, a.laje, a.vidros, a.linhas, ...a.moveis.map((m) => m.g)].forEach((g) => g.dispose());
      pecas.telhado?.dispose();
      pecas.empenas?.dispose();
    },
    [pecas],
  );
  const linhasTelhado = useMemo(() => (pecas.telhado ? new EdgesGeometry(pecas.telhado, 25) : null), [pecas]);
  return { ...pecas, linhasTelhado };
}

// ---------------------------------------------------------------- cena

export type Relogio = MutableRefObject<{ t: number; q: Quadro; entrando: number }>;

export function CasaViva({ casa, cores, relogio, obra, acesa = true }: { /** Luz de dentro de cada andar; sem ela, só as janelas acendem. */ acesa?: boolean; casa: Casa; cores: Cores; relogio: Relogio; obra: Obra }) {
  const p = usePecas(casa);
  const brilho = cores === CORES.escuro ? 0.9 : 0.2; // de dia a janela acesa quase não aparece
  const grupos = useRef<(Group | null)[]>([]);
  const luzes = useRef<(PointLight | null)[]>([]);
  const m = useMemo(() => {
    const cheio = (cor: string, extra = {}) =>
      comCorte(new MeshStandardMaterial({ color: cor, roughness: 0.85, side: DoubleSide, ...extra }), obra, "cheio");
    return {
      parede: cheio(cores.parede),
      laje: cheio(cores.laje),
      telhado: cheio(cores.telhado),
      vidro: cheio(cores.vidro, { transparent: true, opacity: 0.4, roughness: 0.1, emissive: "#ffd9a0", emissiveIntensity: 0 }),
      moveis: Object.fromEntries(TONS.map((t) => [t, cheio(cores[t])])) as Record<Tom, MeshStandardMaterial>,
      linha: comCorte(new LineBasicMaterial({ color: cores.tinta, transparent: true, opacity: 0.55 }), obra, "linha"),
      sombra: comCorte(new MeshDepthMaterial({ depthPacking: RGBADepthPacking }), obra, "sombra"),
    };
  }, [cores, obra]);
  useEffect(() => () => [m.parede, m.laje, m.telhado, m.vidro, m.linha, m.sombra, ...Object.values(m.moveis)].forEach((x) => x.dispose()), [m]);

  useFrame(() => {
    const { q } = relogio.current;
    grupos.current.forEach((g, i) => g && (g.position.y = q.aberta * i * 2.3)); // térreo fica; o resto sobe
    luzes.current.forEach((l) => l && (l.intensity = q.luz * 9));
    m.vidro.emissiveIntensity = q.luz * brilho;
  });
  return (
    <>
      {p.andares.map((a, i) => (
        <group key={i} ref={(g) => void (grupos.current[i] = g)}>
          <mesh geometry={a.paredes} material={m.parede} customDepthMaterial={m.sombra} castShadow receiveShadow />
          <mesh geometry={a.laje} material={m.laje} receiveShadow />
          <mesh geometry={a.vidros} material={m.vidro} />
          {a.moveis.map((x) => (
            <mesh key={x.tom} geometry={x.g} material={m.moveis[x.tom]} customDepthMaterial={m.sombra} castShadow receiveShadow />
          ))}
          <lineSegments geometry={a.linhas} material={m.linha} />
          {acesa && <pointLight ref={(l) => void (luzes.current[i] = l)} position={[0, casa.andares[i].y + 2.2, 0.6]} color="#ffcf8f" distance={9} decay={1.6} />}
        </group>
      ))}
      {p.telhado && p.linhasTelhado && (
        <group ref={(g) => void (grupos.current[p.andares.length] = g)}>
          <mesh geometry={p.telhado} material={m.telhado} customDepthMaterial={m.sombra} castShadow />
          {p.empenas && <mesh geometry={p.empenas} material={m.parede} customDepthMaterial={m.sombra} castShadow receiveShadow />}
          <lineSegments geometry={p.linhasTelhado} material={m.linha} />
        </group>
      )}
    </>
  );
}

/** Papel quadriculado sem fim, com a onda que sai de onde o prumo tocou. */
export function Papel({ cores, relogio, toque, alcance = [5, 19] }: { /** Onde a malha começa a sumir e onde acaba (m). */ alcance?: [number, number]; cores: Cores; relogio: Relogio; toque: MutableRefObject<{ x: number; z: number; em: number }> }) {
  const material = useMemo(
    () =>
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        uniforms: { some: { value: new Vector2(alcance[0], alcance[1]) }, malha: { value: new Color(cores.malha) }, trena: { value: new Color(cores.trena) }, onda: { value: new Vector3(0, 0, 99) } },
        vertexShader: "varying vec2 p; void main(){ p = vec2(position.x, -position.y); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
        fragmentShader: `varying vec2 p; uniform vec3 malha, trena, onda; uniform vec2 some;
          float grade(float passo){ vec2 g = abs(fract(p/passo-.5)-.5)/fwidth(p/passo); return 1.-min(min(g.x,g.y),1.); }
          void main(){
            float fica = 1.-smoothstep(some.x,some.y,length(p));
            float linha = max(grade(1.)*.35, grade(5.)*.8);
            float r = distance(p, onda.xy) - onda.z*7.;
            float anel = (1.-smoothstep(0.,1.4,abs(r)))*(1.-smoothstep(.2,2.6,onda.z));
            gl_FragColor = vec4(mix(malha, trena, anel), fica*(linha*(1.+anel*2.)+anel*.1));
            #include <colorspace_fragment>
          }`,
      }),
    [cores, alcance[0], alcance[1]],
  );
  useEffect(() => () => material.dispose(), [material]);
  useFrame(({ clock }) => {
    const o = toque.current;
    if (o.em < 0) o.em = clock.elapsedTime; // tocou agora
    (material.uniforms.onda.value as Vector3).set(o.x, o.z, clock.elapsedTime - o.em);
    material.opacity = 1 - relogio.current.entrando;
  });
  return (
    <>
      <mesh rotation-x={-Math.PI / 2} position-y={-0.215} material={material}>
        <planeGeometry args={[44, 44]} />
      </mesh>
      <mesh rotation-x={-Math.PI / 2} position-y={-0.21} receiveShadow>
        <planeGeometry args={[44, 44]} />
        <shadowMaterial transparent opacity={0.16} />
      </mesh>
    </>
  );
}

/** A planta riscada no papel, parede por parede, atrás do prumo. */
export function Risco({ casa, cores, relogio }: { casa: Casa; cores: Cores; relogio: Relogio }) {
  const ts = useMemo(() => tracos(casa), [casa]);
  const malhas = useRef<(Mesh | null)[]>([]);
  useFrame(() => {
    ts.forEach((t, i) => {
      const m = malhas.current[i];
      if (!m) return;
      const k = Math.min(1, Math.max(0, (relogio.current.q.risco - t.inicio) / (t.fim - t.inicio)));
      m.visible = k > 0;
      const [x, z] = [t.ate[0] - t.de[0], t.ate[1] - t.de[1]];
      m.scale.x = Math.max(1e-4, Math.hypot(x, z) * k + ESPESSURA);
      // com as paredes de pé, o risco some (senão aparece no chão das portas)
      m.position.set(t.de[0] + (x * k) / 2, relogio.current.q.obra > 0.02 ? -0.15 : 0.012, t.de[1] + (z * k) / 2);
    });
  });
  return (
    <>
      {ts.map((t, i) => (
        <mesh key={i} ref={(m) => void (malhas.current[i] = m)} rotation-y={-Math.atan2(t.ate[1] - t.de[1], t.ate[0] - t.de[0])} visible={false}>
          <boxGeometry args={[1, 0.015, ESPESSURA]} />
          <meshBasicMaterial color={cores.tinta} />
        </mesh>
      ))}
    </>
  );
}

/** O prumo: risca a planta e depois espera ao lado, balançando com o que a pessoa faz. */
export function Prumo({ casa, cores, relogio, toque, empurrao, parada, fio = 14 }: { fio?: number; parada: boolean; casa: Casa; cores: Cores; relogio: Relogio; toque: MutableRefObject<{ x: number; z: number; em: number }>; empurrao: MutableRefObject<number> }) {
  const grupo = useRef<Group>(null);
  const feixe = useRef<Mesh>(null);
  const ts = useMemo(() => tracos(casa), [casa]);
  const v = useRef({ ax: 0, az: 0, vx: 0, vz: 0, tocou: false });
  useEffect(() => {
    v.current.tocou = false;
  }, [casa]);
  useFrame(({ clock }, dt0) => {
    const g = grupo.current;
    if (!g) return;
    const dt = Math.min(dt0, 0.04);
    const { q, t, entrando } = relogio.current;
    const riscando = t < PASSOS.levantar;
    const alvo = riscando ? ponta(ts, q.risco) : [-casa.l / 2 - 1.1, casa.p / 2 + 1.1];
    const alturaAlvo = riscando ? 0.45 : 1.1;
    const k = parada ? 1 : 1 - Math.exp(-dt * (riscando ? 14 : 2.5));
    const antes = [g.position.x, g.position.z];
    g.position.x += (alvo[0] - g.position.x) * k;
    g.position.z += (alvo[1] - g.position.z) * k;
    g.position.y += (alturaAlvo + fio + entrando * 12 - g.position.y) * (parada ? 1 : 1 - Math.exp(-dt * 3.5));
    // pêndulo: puxado pelo movimento do fio e pelos empurrões (tecla, senha errada)
    const s = v.current;
    s.vx += (-26 * s.ax - 1.6 * s.vx) * dt - (g.position.x - antes[0]) * 0.22 + empurrao.current;
    s.vz += (-26 * s.az - 1.6 * s.vz) * dt - (g.position.z - antes[1]) * 0.22;
    empurrao.current = 0;
    s.ax += s.vx * dt;
    s.az += s.vz * dt;
    g.rotation.set((-s.az * 14) / fio, 0, (s.ax * 14) / fio);
    if (riscando && !s.tocou && t > 0.25) {
      s.tocou = true;
      toque.current = { x: g.position.x, z: g.position.z, em: clock.elapsedTime };
    }
    if (feixe.current) feixe.current.visible = riscando && q.risco > 0 && q.risco < 1;
  });
  const peso = useMemo(
    () => mergeGeometries([new CylinderGeometry(0.2, 0.2, 0.3, 6).translate(0, 0.65, 0), new CylinderGeometry(0.05, 0.2, 0.22, 6).translate(0, 0.91, 0), new CylinderGeometry(0.2, 0.005, 0.5, 6).translate(0, 0.25, 0)]),
    [],
  );
  const bordas = useMemo(() => new EdgesGeometry(peso, 20), [peso]);
  return (
    <group ref={grupo} position={[-casa.l / 2, fio + 9, casa.p / 2]}>
      <group position-y={-fio}>
        <mesh geometry={peso} castShadow>
          <meshStandardMaterial color={cores.trena} roughness={0.35} metalness={0.25} emissive={cores.trena} emissiveIntensity={0.25} />
        </mesh>
        <lineSegments geometry={bordas}>
          <lineBasicMaterial color="#1e2124" />
        </lineSegments>
        <mesh position-y={1.06}>
          <sphereGeometry args={[0.07, 12, 12]} />
          <meshBasicMaterial color={cores.tinta} />
        </mesh>
        <mesh position-y={1 + fio / 2}>
          <cylinderGeometry args={[0.013, 0.013, fio, 5]} />
          <meshBasicMaterial color={cores.tinta} />
        </mesh>
        <mesh ref={feixe} position-y={-0.22} visible={false}>
          <cylinderGeometry args={[0.025, 0.07, 0.46, 8, 1, true]} />
          <meshBasicMaterial color={cores.trena} transparent opacity={0.75} />
        </mesh>
      </group>
    </group>
  );
}

/** O leitor: lâmina fina que sobe com a obra. */
export function Leitor({ casa, cores, relogio }: { casa: Casa; cores: Cores; relogio: Relogio }) {
  const grupo = useRef<Group>(null);
  const borda = useMemo(() => new EdgesGeometry(new BoxGeometry(casa.l + 1.6, 0.001, casa.p + 1.6)), [casa]);
  useEffect(() => () => borda.dispose(), [borda]);
  useFrame(() => {
    const { obra } = relogio.current.q;
    if (!grupo.current) return;
    grupo.current.visible = obra > 0.002 && obra < 0.998;
    grupo.current.position.y = obra * alturaTotal(casa);
  });
  return (
    <group ref={grupo} visible={false}>
      <mesh rotation-x={-Math.PI / 2}>
        <planeGeometry args={[casa.l + 1.6, casa.p + 1.6]} />
        <meshBasicMaterial color={cores.trena} transparent opacity={0.09} side={DoubleSide} depthWrite={false} />
      </mesh>
      <lineSegments geometry={borda}>
        <lineBasicMaterial color={cores.trena} />
      </lineSegments>
    </group>
  );
}

const mm = (m: number) => Math.round(m * 1000).toLocaleString("pt-BR").replace(/\./g, " ");

/** Cotas da casa, no azul de "Quero assim"; os números correm enquanto a planta é riscada. */
function Cotas({ casa, cores, relogio }: { casa: Casa; cores: Cores; relogio: Relogio }) {
  const [x, z, h] = [casa.l / 2, casa.p / 2, alturaParedes(casa)];
  const f = 0.9;
  const linhas = useMemo(() => {
    const y = 0.02;
    const pts = [
      [-x, y, z + f, x, y, z + f], [-x, y, z + f - 0.2, -x, y, z + f + 0.2], [x, y, z + f - 0.2, x, y, z + f + 0.2],
      [x + f, y, -z, x + f, y, z], [x + f - 0.2, y, -z, x + f + 0.2, y, -z], [x + f - 0.2, y, z, x + f + 0.2, y, z],
    ].flat();
    const g = new BufferGeometry();
    g.setAttribute("position", new Float32BufferAttribute(pts, 3));
    return g;
  }, [x, z]);
  useEffect(() => () => linhas.dispose(), [linhas]);
  // etiquetas por cima do desenho, postas no lugar a cada quadro
  const tela = useThree((s) => s.gl.domElement.parentElement);
  const textos = useRef<HTMLSpanElement[]>([]);
  useEffect(() => {
    textos.current = [0, 1, 2].map(() => {
      const el = document.createElement("span");
      el.className = "num pointer-events-none absolute left-0 top-0 whitespace-nowrap bg-papel px-1 text-[11px] text-projeto";
      el.style.opacity = "0";
      tela?.appendChild(el);
      return el;
    });
    return () => textos.current.forEach((el) => el.remove());
  }, [tela]);
  const ponto = useMemo(() => new Vector3(), []);
  const lugares = useMemo((): [number, number, number][] => [[0, 0, z + f + 0.45], [x + f + 0.5, 0, 0], [-x - 0.5, h / 2, z]], [x, z, h]);
  const material = useRef<LineBasicMaterial>(null);
  useFrame(({ camera, size }) => {
    const { q, entrando } = relogio.current;
    const some = 1 - entrando;
    if (material.current) material.current.opacity = q.risco * some;
    [casa.l, casa.p, h].forEach((v, i) => {
      const el = textos.current[i];
      if (!el) return;
      const k = i === 2 ? q.obra : q.risco;
      el.textContent = `${mm(v * k)} mm`;
      el.style.opacity = String(Math.min(1, k * 3) * some);
      ponto.set(...lugares[i]).project(camera);
      el.style.transform = `translate(${((ponto.x + 1) / 2) * size.width}px, ${((1 - ponto.y) / 2) * size.height}px) translate(-50%, -50%)`;
    });
  });
  return (
    <>
      <lineSegments geometry={linhas}>
        <lineBasicMaterial ref={material} color={cores.projeto} transparent opacity={0} />
      </lineSegments>
    </>
  );
}

/** Parte ``a``–``z`` de um movimento de 0 a 1, com começo e fim macios. */
const trecho = (t: number, a: number, z: number) => {
  const x = Math.min(1, Math.max(0, (t - a) / (z - a)));
  return x * x * (3 - 2 * x);
};

export type Estado = "livre" | "entrando";

/** Gira devagar em volta da casa, segue o mouse de leve e, ao entrar, passa pela porta. */
function Camera({ casa, relogio, parada, arrasto }: { casa: Casa; relogio: Relogio; parada: boolean; arrasto: MutableRefObject<number> }) {
  const { camera, size, scene } = useThree();
  const olho = useRef({ giro: 0.62, mx: 0, my: 0, dist: 0, alto: 0 });
  const mouse = useRef({ x: 0, y: 0 });
  useEffect(() => {
    const mover = (e: PointerEvent) => {
      if (e.pointerType === "mouse") mouse.current = { x: (e.clientX / window.innerWidth) * 2 - 1, y: (e.clientY / window.innerHeight) * 2 - 1 };
    };
    window.addEventListener("pointermove", mover);
    return () => window.removeEventListener("pointermove", mover);
  }, []);
  const v = useMemo(() => ({ pos: new Vector3(), mira: new Vector3(), porta: new Vector3(), dentro: new Vector3() }), []);
  useFrame((_, dt0) => {
    const dt = Math.min(dt0, 0.05);
    const cam = camera as PerspectiveCamera;
    const { t, q, entrando } = relogio.current;
    const o = olho.current;
    const e = espaco(size.width, size.height);
    // enquanto risca, olha mais de cima, como numa prancheta
    const prancheta = parada ? 0 : 1 - Math.min(1, Math.max(0, (t - PASSOS.levantar + 0.8) / 2.6));
    const raio = Math.hypot(casa.l, casa.p) / 2 + 0.4 + q.aberta * casa.andares.length * 1.3 + (casa.andares.length - 1) * 0.9;
    const dist = distancia(raio, e, size.height, CAMPO);
    const suave = o.dist === 0 || parada ? 1 : 1 - Math.exp(-dt * 2.2);
    o.dist += (dist - o.dist) * suave;
    o.alto += (0.5 + prancheta * prancheta * 0.42 - o.alto) * suave;
    o.mx += (mouse.current.x * 0.14 - o.mx) * Math.min(1, dt * 3);
    o.my += (mouse.current.y * 0.06 - o.my) * Math.min(1, dt * 3);
    if (!parada && entrando === 0) o.giro += dt * 0.055;
    o.giro += arrasto.current;
    arrasto.current = 0;
    // entrando: primeiro dá a volta até a frente da casa, depois passa pela porta
    const volta = trecho(entrando, 0, 0.6);
    const giro = Math.atan2(Math.sin(o.giro + o.mx), Math.cos(o.giro + o.mx)) * (1 - volta);
    const alto = Math.min(1.35, Math.max(0.12, o.alto + o.my)) * (1 - volta) + 0.1 * volta;
    const meio = (alturaTotal(casa) / 2) * (0.3 + 0.7 * q.obra) + q.aberta * casa.andares.length * 1.1;
    v.mira.set(0, meio * 0.8, 0);
    v.pos.set(Math.sin(giro) * Math.cos(alto), Math.sin(alto), Math.cos(giro) * Math.cos(alto)).multiplyScalar(o.dist).add(v.mira);
    if (entrando > 0) {
      const [px, pz] = casa.porta;
      v.pos.x += px * volta;
      v.pos.lerp(v.porta.set(px, 1.5, pz - 1.2), trecho(entrando, 0.4, 1));
      v.mira.lerp(v.dentro.set(px, 1.45, pz - 5), volta);
    }
    // a névoa começa depois da casa, por mais longe que a câmera esteja (celular)
    if (scene.fog) Object.assign(scene.fog, { near: o.dist + 12, far: o.dist + 50 });
    cam.position.copy(v.pos);
    cam.lookAt(v.mira);
    cam.updateMatrixWorld(); // as etiquetas das cotas usam ainda neste quadro
    cam.setViewOffset(size.width, size.height, -e.dx * (1 - entrando), -e.dy * (1 - entrando), size.width, size.height);
  });
  return null;
}

/** O tempo da cena: um lugar só, lido por todos. Roda antes dos outros (primeiro filho). */
export function Tempo({ casa, relogio, obra, parada, estado, adianto = 0, aoPasso, aoFim }: { /** Segundos já andados quando a casa chega. */ adianto?: number; casa: Casa; relogio: Relogio; obra: Obra; parada: boolean; estado: Estado; aoPasso: (p: Quadro["passo"]) => void; aoFim: () => void }) {
  const passo = useRef<string>("");
  const acabou = useRef(false);
  useEffect(() => {
    relogio.current = { ...relogio.current, t: adianto, q: quadro(adianto) };
    acabou.current = false;
  }, [casa, relogio, adianto]);
  const invalidate = useThree((s) => s.invalidate);
  useEffect(() => invalidate(), [casa, invalidate]);
  useFrame((_, dt0) => {
    const r = relogio.current;
    const dt = Math.min(dt0, 0.05);
    if (parada) r.t = PASSOS.abrir - 0.01;
    else if (estado === "entrando") {
      r.entrando = Math.min(1, r.entrando + dt / SEGUNDOS_ENTRANDO);
      // termina a casa às pressas, esteja onde estiver
      const pronta = quadro(PASSOS.abrir);
      const k = 1 - Math.exp(-dt * 9);
      for (const c of ["risco", "obra", "luz"] as const) r.q[c] += (pronta[c] - r.q[c]) * k;
      r.q.aberta *= 1 - k;
      r.t = Math.max(r.t, PASSOS.levantar + 2);
    } else r.t += dt;
    if (estado !== "entrando") r.q = quadro(r.t);
    obra.corte.value = r.q.obra >= 0.999 ? 99 : r.q.obra <= 0.001 ? -1 : r.q.obra * alturaTotal(casa);
    obra.faixa.value = r.q.obra > 0.001 && r.q.obra < 0.999 ? 1.1 : 0;
    obra.fantasma.value = 0.22 * Math.min(1, Math.max(0, (r.q.risco - 0.7) / 0.3));
    if (r.q.passo !== passo.current) aoPasso((passo.current = r.q.passo) as Quadro["passo"]);
    if (r.t >= PASSOS.fim && !acabou.current) {
      acabou.current = true;
      aoFim();
    }
  });
  return null;
}

export function Luzes({ escuro, sombras }: { escuro: boolean; sombras: boolean }) {
  const ceu = useRef<HemisphereLight>(null);
  return (
    <>
      <hemisphereLight ref={ceu} args={[escuro ? "#dcdde0" : "#ffffff", escuro ? "#3d3c39" : "#cfc6b4", escuro ? 2 : 2.3]} />
      <directionalLight
        position={[8, 14, 9]}
        intensity={escuro ? 1.9 : 2.1}
        color={escuro ? "#f1f1ef" : "#fff3df"}
        castShadow={sombras}
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0006}
        shadow-normalBias={0.03}
      >
        <orthographicCamera attach="shadow-camera" args={[-11, 11, 11, -11, 1, 40]} />
      </directionalLight>
    </>
  );
}

export default function CenaLogin({
  tema,
  indice,
  parada,
  estado,
  empurrao,
  aoPasso,
  aoFim,
  aoPronta,
}: {
  tema: Tema;
  /** Qual das ``CASAS``. */
  indice: number;
  /** Sem animação (a pessoa pediu menos movimento no sistema): casa pronta e parada. */
  parada: boolean;
  estado: Estado;
  /** Some aqui para balançar o prumo. */
  empurrao: MutableRefObject<number>;
  aoPasso: (p: Quadro["passo"]) => void;
  aoFim: () => void;
  aoPronta: () => void;
}) {
  const casa = CASAS[indice];
  const cores: Cores = CORES[tema];
  const relogio: Relogio = useRef({ t: 0, q: quadro(0), entrando: 0 });
  const toque = useRef({ x: 0, z: 0, em: -99 });
  const arrasto = useRef(0);
  const [leve, setLeve] = useState(false); // máquina fraca: menos pontos e sem sombra
  const obra: Obra = useMemo(
    () => ({ corte: { value: -1 }, faixa: { value: 0 }, trena: { value: new Color(cores.trena) }, fantasma: { value: 0 } }),
    [cores],
  );
  return (
    <Canvas
      shadows={leve ? false : "percentage"}
      dpr={leve ? 1 : [1, 1.75]}
      frameloop={parada ? "demand" : "always"}
      camera={{ fov: CAMPO, near: 0.1, far: 200, position: [10, 10, 14] }}
      onCreated={aoPronta}
      onPointerMove={(e) => {
        if (e.buttons) arrasto.current -= e.movementX * 0.006;
      }}
      style={{ touchAction: "pan-y" }}
    >
      <Tempo casa={casa} relogio={relogio} obra={obra} parada={parada} estado={estado} aoPasso={aoPasso} aoFim={aoFim} />
      <Camera casa={casa} relogio={relogio} parada={parada} arrasto={arrasto} />
      <PerformanceMonitor onDecline={() => setLeve(true)} />
      <fog attach="fog" args={[cores.papel, 30, 70]} />
      <Luzes escuro={tema === "escuro"} sombras={!leve} />
      <Papel cores={cores} relogio={relogio} toque={toque} />
      <Risco casa={casa} cores={cores} relogio={relogio} />
      <CasaViva key={casa.nome} casa={casa} cores={cores} relogio={relogio} obra={obra} />
      <Leitor casa={casa} cores={cores} relogio={relogio} />
      <Cotas casa={casa} cores={cores} relogio={relogio} />
      <Prumo casa={casa} cores={cores} relogio={relogio} toque={toque} empurrao={empurrao} parada={parada} />
    </Canvas>
  );
}
