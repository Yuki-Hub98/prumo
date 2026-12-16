/** Desenho das peças (placas, tábuas, tijolinho, réguas de forro) no 3D ao vivo.
 *
 * A cena manda o tamanho da peça, o rejunte e o jeito de assentar (``Material3D.placa``), os
 * mesmos dados que o Blender usa. Aqui o desenho é feito na placa de vídeo, a partir da
 * posição de cada ponto: não há imagem repetida nem borrão de perto. A cor da peça continua
 * sendo ``color``: a pintura do painel vale por cima e o rejunte fica com a cor dele.
 */

import { Color, type IUniform, MeshStandardMaterial, type MeshStandardMaterialParameters, Vector2, Vector3 } from "three";
import type { Esquemas } from "../api/cliente";

export type Placa = Esquemas["Placa3D"];
type Mat = Esquemas["Material3D"];

const M = 0.001;
const RAD = Math.PI / 180;
const DESENHO: Record<Placa["desenho"], number> = { placa: 0, tabua: 1, liso: 2 };

/** Piso sem tipo escolhido (só pelo tipo do cômodo ou pelo texto): o mesmo desenho da foto. */
export function placaPadrao(m: Mat): Placa | null {
  const base = { desloca: 0.5, angulo: 0, origem: [0, 0, 0] as [number, number, number], parede: null };
  const escura = (k: number) => `#${new Color(m.cor).multiplyScalar(k).getHexString()}`;
  if (m.textura === "porcelanato")
    return { ...base, desenho: "placa", comprimento: 600, largura: 600, junta: 4, cor_junta: escura(0.7), desloca: 0, mancha: 0.04 };
  if (m.textura === "madeira")
    return { ...base, desenho: "tabua", comprimento: 1200, largura: 190, junta: 2.4, cor_junta: escura(0.4), mancha: 0.1 };
  return null;
}

/** Eixos (u, v) do desenho nos eixos do three: u ao longo do lado comprido da peça. */
export function eixos(p: Placa): { u: Vector3; v: Vector3; origem: Vector3 } {
  // planta (x, y, z para cima) → three (x, z, −y)
  const paraTres = (x: number, y: number, z: number) => new Vector3(x, z, -y);
  const dir = (p.parede ?? 0) * RAD;
  const a = p.parede === null ? paraTres(1, 0, 0) : paraTres(Math.cos(dir), Math.sin(dir), 0);
  const b = p.parede === null ? paraTres(0, 1, 0) : paraTres(0, 0, 1);
  const [cos, sen] = [Math.cos(p.angulo * RAD), Math.sin(p.angulo * RAD)];
  const u = a.clone().multiplyScalar(cos).addScaledVector(b, sen);
  const v = b.clone().multiplyScalar(cos).addScaledVector(a, -sen);
  return { u, v, origem: paraTres(...p.origem).multiplyScalar(M) };
}

const VERTICE = /* glsl */ `
uniform vec3 pU; uniform vec3 pV; uniform vec3 pOrigem;
varying vec2 vPlaca;
`;

const FRAGMENTO = /* glsl */ `
uniform vec2 pPeca; uniform float pJunta; uniform vec3 pRejunte;
uniform float pDesloca; uniform float pMancha; uniform int pDesenho;
varying vec2 vPlaca;
float acaso(vec2 p) { p = fract(p * vec2(123.34, 345.45)); p += dot(p, p + 34.345); return fract(p.x * p.y); }
float nuvem(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(acaso(i), acaso(i + vec2(1, 0)), f.x), mix(acaso(i + vec2(0, 1)), acaso(i + vec2(1, 1)), f.x), f.y);
}
float nuvens(vec2 p) { return nuvem(p) * 0.55 + nuvem(p * 2.1 + 7.3) * 0.3 + nuvem(p * 4.3 + 3.1) * 0.15; }
`;

const COR = /* glsl */ `
float pFresta = 0.0;
{
  float grao = max(length(dFdx(vPlaca)), length(dFdy(vPlaca))); // metros por ponto da tela
  if (pDesenho == 2) {
    diffuseColor.rgb *= 0.82 + 0.36 * nuvens(vPlaca * 1.6);
  } else {
    float fiada = floor(vPlaca.y / pPeca.y);
    float x = vPlaca.x / pPeca.x + pDesloca * (1.0 - mod(fiada, 2.0));
    vec2 f = vec2(fract(x), fract(vPlaca.y / pPeca.y));
    vec2 peca = vec2(floor(x), fiada);
    float sorte = acaso(peca + 17.0);
    float tom = 1.0 + pMancha * (sorte * 2.0 - 1.0);
    if (pDesenho == 1) {
      vec2 fibra = vec2(vPlaca.x * 2.2 + sorte * 40.0, vPlaca.y * 46.0 + sorte * 90.0);
      float veio = nuvem(fibra) * 0.6 + nuvem(fibra * vec2(1.7, 3.1)) * 0.4;
      tom *= mix(1.0, 0.8 + 0.36 * veio, 1.0 - smoothstep(0.006, 0.03, grao));
    } else {
      tom *= 0.98 + 0.04 * nuvens(vPlaca * 3.0 + sorte * 20.0);
    }
    diffuseColor.rgb *= tom;
    if (pJunta > 0.0) {
      vec2 perto = min(f, 1.0 - f) * pPeca;
      float meia = pJunta * 0.5, larga = max(meia, grao * 0.6); // de longe afina, sem serrilhar
      float borda = grao * 0.5 + 1e-5;
      pFresta = (1.0 - smoothstep(larga - borda, larga + borda, min(perto.x, perto.y))) * pow(meia / larga, 0.6);
      diffuseColor.rgb = mix(diffuseColor.rgb, pRejunte, pFresta);
    }
  }
}
`;

/** Material com o desenho das peças. Clonar (a pintura clona) leva o desenho junto. */
export class MaterialPlaca extends MeshStandardMaterial {
  placa: Placa | null = null;

  constructor(parametros?: MeshStandardMaterialParameters, placa?: Placa) {
    super(parametros);
    if (placa) this.desenhar(placa);
  }

  desenhar(p: Placa): void {
    this.placa = p;
    const { u, v, origem } = eixos(p);
    const valores: Record<string, IUniform> = {
      pU: { value: u },
      pV: { value: v },
      pOrigem: { value: origem },
      pPeca: { value: new Vector2(Math.max(p.comprimento, 1) * M, Math.max(p.largura, 1) * M) },
      pJunta: { value: p.junta * M },
      pRejunte: { value: new Color(p.cor_junta) },
      pDesloca: { value: p.desloca },
      pMancha: { value: p.mancha },
      pDesenho: { value: DESENHO[p.desenho] },
    };
    this.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, valores);
      s.vertexShader = s.vertexShader
        .replace("#include <common>", `#include <common>\n${VERTICE}`)
        .replace(
          "#include <begin_vertex>",
          "#include <begin_vertex>\nvPlaca = vec2(dot(position - pOrigem, pU), dot(position - pOrigem, pV));",
        );
      s.fragmentShader = s.fragmentShader
        .replace("#include <common>", `#include <common>\n${FRAGMENTO}`)
        .replace("#include <color_fragment>", `#include <color_fragment>\n${COR}`)
        .replace(
          "#include <roughnessmap_fragment>",
          "#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 0.85, pFresta);",
        );
    };
    this.customProgramCacheKey = () => "placa";
  }

  override copy(de: MeshStandardMaterial): this {
    super.copy(de);
    if (de instanceof MaterialPlaca && de.placa) this.desenhar(de.placa);
    return this;
  }
}
