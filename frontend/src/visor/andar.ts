/** Imersão: por onde dá para andar dentro do 3D.
 *
 * Da cena sai um mapa de quadradinhos do piso: livre onde cabe uma pessoa, ocupado perto de
 * parede e móvel. As folhas das portas não contam (elas se abrem para passar). Tudo aqui em
 * mm, nos eixos da planta.
 */

import type { Cena3D } from "./montarCena";

export type Ponto = [number, number];

/** Altura dos olhos (mm). */
export const OLHOS = 1600;
const CELULA = 50;
/** Meia largura da pessoa: passa numa porta de 60 cm. */
const CORPO = 180;
/** O que está entre estas alturas barra quem anda (tapete não, aéreo e luminária também não). */
const PE = 150;
const CABECA = 1600;

type Obstaculo = { contorno: Ponto[] };

export type Mapa = {
  x0: number;
  y0: number;
  nx: number;
  ny: number;
  livre: Uint8Array;
  /** Piso de cada cômodo (``""``: o cômodo mostrado, na cena que é dele). */
  pisos: Map<string, Ponto[]>;
};

export function dentro([x, y]: Ponto, poligono: Ponto[]): boolean {
  let d = false;
  for (let i = 0, j = poligono.length - 1; i < poligono.length; j = i++) {
    const [xi, yi] = poligono[i];
    const [xj, yj] = poligono[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) d = !d;
  }
  return d;
}

function distancia([x, y]: Ponto, poligono: Ponto[]): number {
  if (dentro([x, y], poligono)) return 0;
  let menor = Infinity;
  for (let i = 0, j = poligono.length - 1; i < poligono.length; j = i++) {
    const [ax, ay] = poligono[j];
    const [bx, by] = poligono[i];
    const [dx, dy] = [bx - ax, by - ay];
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    menor = Math.min(menor, Math.hypot(x - ax - t * dx, y - ay - t * dy));
  }
  return menor;
}

const caixa = (pontos: Ponto[]) => {
  const xs = pontos.map((p) => p[0]);
  const ys = pontos.map((p) => p[1]);
  return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
};

const barra = (z0: number, z1: number) => z1 > PE && z0 < CABECA;
const folha = (extras?: Record<string, string>) => !!extras?.acao?.startsWith("abertura/");

function obstaculos(cena: Cena3D): Obstaculo[] {
  const saida: Obstaculo[] = [];
  for (const p of cena.prismas)
    if (barra(p.z0, p.z1) && !folha(p.extras)) saida.push({ contorno: p.contorno as Ponto[] });
  for (const c of cena.caixas) {
    const [w, d, h] = c.tamanho.map((v) => v / 2);
    if (!barra(c.centro[2] - h, c.centro[2] + h) || folha(c.extras)) continue;
    const a = (c.rotacao * Math.PI) / 180;
    const [cos, sen] = [Math.cos(a), Math.sin(a)];
    const cantos: Ponto[] = [[-w, -d], [w, -d], [w, d], [-w, d]];
    saida.push({ contorno: cantos.map(([x, y]) => [c.centro[0] + x * cos - y * sen, c.centro[1] + x * sen + y * cos]) });
  }
  for (const m of cena.malhas ?? []) {
    const zs = m.vertices.map((v) => v[2]);
    if (!barra(Math.min(...zs), Math.max(...zs)) || folha(m.extras)) continue;
    const b = caixa(m.vertices.map((v) => [v[0], v[1]]));
    saida.push({ contorno: [[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]] });
  }
  return saida;
}

/** Mapa do piso. Com mais de um cômodo, as soleiras ligam um ao outro; com um só, quem anda
 * fica nele (do outro lado da porta não há nada desenhado). ``null``: cena sem piso. */
export function montarMapa(cena: Cena3D): Mapa | null {
  const pisos = new Map<string, Ponto[]>();
  const andaveis: Ponto[][] = [];
  for (const p of cena.prismas) {
    const contorno = p.contorno as Ponto[];
    if (p.nome === "piso" || p.nome.startsWith("piso-")) {
      pisos.set(p.nome.slice(5), contorno);
      andaveis.push(contorno);
    }
  }
  if (!andaveis.length) return null;
  if (pisos.size > 1)
    for (const p of cena.prismas) if (p.nome.startsWith("soleira-")) andaveis.push(p.contorno as Ponto[]);
  const b = caixa(andaveis.flat());
  const nx = Math.ceil((b.x1 - b.x0) / CELULA) + 1;
  const ny = Math.ceil((b.y1 - b.y0) / CELULA) + 1;
  const m: Mapa = { x0: b.x0, y0: b.y0, nx, ny, livre: new Uint8Array(nx * ny), pisos };
  const pintar = (pol: Ponto[], folga: number, valor: 0 | 1) => {
    const q = caixa(pol);
    const [i0, j0] = celula(m, [q.x0 - folga, q.y0 - folga]);
    const [i1, j1] = celula(m, [q.x1 + folga, q.y1 + folga]);
    for (let j = Math.max(0, j0); j <= Math.min(ny - 1, j1); j++)
      for (let i = Math.max(0, i0); i <= Math.min(nx - 1, i1); i++)
        if (m.livre[j * nx + i] !== valor && distancia(centro(m, i, j), pol) <= folga) m.livre[j * nx + i] = valor;
  };
  for (const pol of andaveis) pintar(pol, 0, 1);
  for (const o of obstaculos(cena)) pintar(o.contorno, CORPO, 0);
  return m;
}

const celula = (m: Mapa, [x, y]: Ponto): [number, number] => [
  Math.round((x - m.x0) / CELULA),
  Math.round((y - m.y0) / CELULA),
];
const centro = (m: Mapa, i: number, j: number): Ponto => [m.x0 + i * CELULA, m.y0 + j * CELULA];

export function livreEm(m: Mapa, p: Ponto): boolean {
  const [i, j] = celula(m, p);
  return i >= 0 && j >= 0 && i < m.nx && j < m.ny && m.livre[j * m.nx + i] === 1;
}

/** Quadradinhos ligados a ``k``, a pé (quem não passa espremido na quina). */
function* vizinhos(m: Mapa, k: number): Generator<[number, number]> {
  const i = k % m.nx;
  const j = (k - i) / m.nx;
  const ok = (a: number, b: number) => a >= 0 && b >= 0 && a < m.nx && b < m.ny && m.livre[b * m.nx + a] === 1;
  for (let dj = -1; dj <= 1; dj++)
    for (let di = -1; di <= 1; di++)
      if ((di || dj) && ok(i + di, j + dj) && ok(i + di, j) && ok(i, j + dj))
        yield [(j + dj) * m.nx + i + di, di && dj ? Math.SQRT2 : 1];
}

/** Tudo que se alcança a pé saindo de ``k``. */
function alcance(m: Mapa, k: number): Set<number> {
  const vistos = new Set([k]);
  for (const c of vistos) for (const [v] of vizinhos(m, c)) vistos.add(v); // o Set cresce durante a volta
  return vistos;
}

const maisPerto = (m: Mapa, celulas: Iterable<number>, p: Ponto): Ponto | null => {
  let melhor: Ponto | null = null;
  let d = Infinity;
  for (const k of celulas) {
    const c = centro(m, k % m.nx, Math.floor(k / m.nx));
    const e = Math.hypot(c[0] - p[0], c[1] - p[1]);
    if (e < d) [melhor, d] = [c, e];
  }
  return melhor;
};

/** Centro do cômodo, ou o ponto livre mais perto dele na maior área onde dá para andar (não
 * começa preso atrás do sofá). */
export function inicioEm(m: Mapa, comodo: string | null): Ponto {
  const piso = m.pisos.get(comodo ?? "") ?? m.pisos.get("") ?? [...m.pisos.values()][0];
  const b = caixa(piso);
  const meio: Ponto = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
  let maior: number[] = [];
  const vistos = new Set<number>();
  for (let k = 0; k < m.livre.length; k++) {
    if (!m.livre[k] || vistos.has(k) || !dentro(centro(m, k % m.nx, Math.floor(k / m.nx)), piso)) continue;
    const area = alcance(m, k);
    area.forEach((c) => vistos.add(c));
    const aqui = [...area].filter((c) => dentro(centro(m, c % m.nx, Math.floor(c / m.nx)), piso));
    if (aqui.length > maior.length) maior = aqui;
  }
  return maisPerto(m, maior, meio) ?? meio;
}

function retaLivre(m: Mapa, a: Ponto, b: Ponto): boolean {
  const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (CELULA / 2)));
  for (let i = 0; i <= n; i++) if (!livreEm(m, [a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n])) return false;
  return true;
}

/** Caminho a pé de ``de`` até ``ate`` desviando dos móveis (sem o ponto de partida). Se o
 * destino está ocupado ou fechado, vai até o ponto alcançável mais perto. */
export function caminho(m: Mapa, de: Ponto, ate: Ponto): Ponto[] {
  const [i, j] = celula(m, de);
  const partida = j * m.nx + i;
  if (!livreEm(m, de)) return [];
  const custo = new Map([[partida, 0]]);
  const veio = new Map<number, number>();
  // fila por camadas de custo: o mapa é pequeno, não precisa de heap
  const fila: number[][] = [[partida]];
  for (let n = 0; n < fila.length; n++)
    for (const k of fila[n] ?? []) {
      const c = custo.get(k)!;
      if (Math.floor(c) < n) continue; // já saiu por um caminho mais curto
      for (const [v, passo] of vizinhos(m, k))
        if (c + passo < (custo.get(v) ?? Infinity)) {
          custo.set(v, c + passo);
          veio.set(v, k);
          (fila[Math.floor(c + passo)] ??= []).push(v);
        }
    }
  const fim = maisPerto(m, custo.keys(), ate);
  if (!fim) return [];
  const pontos: Ponto[] = [];
  const [fi, fj] = celula(m, fim);
  for (let k: number | undefined = fj * m.nx + fi; k !== undefined && k !== partida; k = veio.get(k))
    pontos.unshift(centro(m, k % m.nx, Math.floor(k / m.nx)));
  // corta as esquinas que dão para seguir reto
  const reto: Ponto[] = [];
  let aqui = de;
  for (let n = 0; n < pontos.length; ) {
    let longe = n;
    for (let k = pontos.length - 1; k > n; k--)
      if (retaLivre(m, aqui, pontos[k])) {
        longe = k;
        break;
      }
    reto.push((aqui = pontos[longe]));
    n = longe + 1;
  }
  return reto;
}

/** Um passo na direção pedida; batendo, escorrega pela parede. */
export function passo(m: Mapa, p: Ponto, [dx, dy]: Ponto): Ponto {
  for (const q of [[p[0] + dx, p[1] + dy], [p[0] + dx, p[1]], [p[0], p[1] + dy]] as Ponto[]) if (livreEm(m, q)) return q;
  return p;
}
