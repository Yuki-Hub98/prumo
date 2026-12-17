/** As casas que se montam na tela de entrada e o tempo de cada passo. Só contas, sem three.js.
 *
 * Metros, com a casa centrada em (0, 0): ``x`` para a direita, ``z`` para a frente (a rua). */

/** Vão na parede: começa a ``d`` do início, com ``larg``; ``piso`` 0 = porta ou passagem. */
export type Vao = { d: number; larg: number; piso: number; alt: number; vidro?: boolean };
/** ``fora``: fecha o canto com a vizinha; as de dentro param no meio da parede onde encostam. */
export type Parede = { de: [number, number]; ate: [number, number]; vaos?: Vao[]; fora?: boolean };
export type Tom = "madeira" | "tecido" | "claro" | "escuro" | "planta";
/** Caixa apoiada em ``y``, centrada em ``x``/``z``. */
export type Bloco = { x: number; z: number; y: number; l: number; p: number; a: number; tom: Tom };
export type Andar = { y: number; alt: number; paredes: Parede[]; moveis: Bloco[] };
export type Casa = {
  nome: string;
  l: number;
  p: number;
  andares: Andar[];
  telhado: "duas-aguas" | "plano" | null;
  /** Meio da porta da frente: por onde a câmera entra. */
  porta: [number, number];
};

export const ESPESSURA = 0.15;

const porta = (d: number, larg = 0.9): Vao => ({ d, larg, piso: 0, alt: 2.1 });
const janela = (d: number, larg = 1.5, piso = 1, alt = 1.2): Vao => ({ d, larg, piso, alt, vidro: true });
const b = (tom: Tom, x: number, z: number, l: number, p: number, a: number, y = 0): Bloco => ({ tom, x, z, l, p, a, y });

const naAltura = (y: number, blocos: Bloco[]): Bloco[] => blocos.map((m) => ({ ...m, y: m.y + y }));

/** Cama com a cabeceira no fundo (``z`` menor). */
const cama = (x: number, z: number): Bloco[] => [
  b("madeira", x, z, 1.6, 2, 0.3),
  b("claro", x, z + 0.05, 1.5, 1.85, 0.22, 0.3),
  b("tecido", x, z + 0.4, 1.56, 1.2, 0.06, 0.52),
  b("claro", x - 0.38, z - 0.68, 0.6, 0.38, 0.12, 0.52),
  b("claro", x + 0.38, z - 0.68, 0.6, 0.38, 0.12, 0.52),
  b("madeira", x, z - 1.03, 1.7, 0.08, 1),
];
/** Sofá virado para a frente. */
const sofa = (x: number, z: number): Bloco[] => [
  b("tecido", x, z, 2.1, 0.85, 0.42),
  b("tecido", x, z - 0.35, 2.1, 0.2, 0.4, 0.42),
  b("tecido", x - 0.97, z, 0.18, 0.85, 0.2, 0.42),
  b("tecido", x + 0.97, z, 0.18, 0.85, 0.2, 0.42),
];
const mesa = (x: number, z: number, l = 1.4, p = 0.8): Bloco[] => [
  b("madeira", x, z, l, p, 0.05, 0.7),
  ...[-1, 1].flatMap((i) => [-1, 1].map((j) => b("escuro", x + i * (l / 2 - 0.08), z + j * (p / 2 - 0.08), 0.05, 0.05, 0.7))),
  ...[-1, 1].flatMap((j) => [-0.33, 0.33].map((i) => b("escuro", x + i, z + j * (p / 2 + 0.22), 0.4, 0.38, 0.45))),
];
const vaso = (x: number, z: number): Bloco[] => [
  b("escuro", x, z, 0.32, 0.32, 0.35),
  b("planta", x, z, 0.5, 0.5, 0.45, 0.35),
  b("planta", x + 0.08, z - 0.05, 0.32, 0.32, 0.35, 0.8),
];
const bancada = (x: number, z: number, l: number): Bloco[] => [b("madeira", x, z, l, 0.6, 0.86), b("claro", x, z, l + 0.04, 0.64, 0.04, 0.86)];

/** As quatro paredes de fora. Ordem: frente, direita, fundo, esquerda (a do lápis). */
function contorno(l: number, p: number, [f, d, t, e]: Vao[][]): Parede[] {
  const [x, z] = [l / 2, p / 2];
  return [
    { de: [-x, z], ate: [x, z], vaos: f, fora: true },
    { de: [x, z], ate: [x, -z], vaos: d, fora: true },
    { de: [x, -z], ate: [-x, -z], vaos: t, fora: true },
    { de: [-x, -z], ate: [-x, z], vaos: e, fora: true },
  ];
}

export const CASAS: Casa[] = [
  {
    nome: "Casa térrea",
    l: 9.6,
    p: 7.2,
    telhado: "duas-aguas",
    porta: [0, 3.6],
    andares: [
      {
        y: 0,
        alt: 2.7,
        paredes: [
          ...contorno(9.6, 7.2, [[janela(1.1, 2), porta(4.3, 1), janela(6.5, 2)], [janela(1.1), janela(4.6)], [janela(1.1), janela(4.5, 0.7, 1.6, 0.6), janela(7)], [janela(1), janela(4.6)]]),
          { de: [-1.2, -3.6], ate: [-1.2, 3.6], vaos: [porta(2.4), { d: 4.1, larg: 2.4, piso: 0, alt: 2.3 }] },
          { de: [-4.8, -0.3], ate: [-1.2, -0.3] },
          { de: [1.2, -3.6], ate: [1.2, 3.6], vaos: [porta(2.4), porta(4.2)] },
          { de: [1.2, -0.3], ate: [4.8, -0.3] },
          { de: [-1.2, -1.5], ate: [1.2, -1.5], vaos: [porta(0.8, 0.8)] },
        ],
        moveis: [
          ...sofa(-3, 0.5),
          b("madeira", -3, 1.6, 0.9, 0.5, 0.35),
          b("escuro", -3, 3.25, 1.8, 0.35, 0.45),
          ...vaso(-4.35, 3.1),
          ...bancada(-3, -3.2, 3.2),
          b("escuro", -4.35, -1.1, 0.7, 0.7, 1.8),
          ...mesa(-2.8, -1.6, 1.3, 0.75),
          ...cama(3, -2.35),
          b("madeira", 4.45, -0.9, 0.55, 1, 2.1),
          ...cama(3, 0.95),
          b("madeira", 4.45, 2.6, 0.55, 1.5, 2.1),
          b("claro", -0.7, -2.6, 0.45, 0.65, 0.45),
          b("claro", 0.6, -3.2, 0.9, 0.45, 0.85),
        ],
      },
    ],
  },
  {
    nome: "Sobrado",
    l: 7.4,
    p: 6.6,
    telhado: "plano",
    porta: [-1.4, 3.3],
    andares: [
      {
        y: 0,
        alt: 2.7,
        paredes: [
          ...contorno(7.4, 6.6, [[porta(1.8, 1), janela(3.9, 2.8, 0.3, 2)], [janela(1, 2), janela(4.4, 1.2)], [janela(1, 1.8), janela(4.6, 1.8)], [janela(4, 1.4)]]),
          { de: [-0.4, -3.3], ate: [-0.4, 0.2], vaos: [porta(2.2)] },
          { de: [-3.7, 0.2], ate: [-0.4, 0.2], vaos: [porta(1.9)] },
        ],
        moveis: [
          ...sofa(1.8, 0.4),
          b("madeira", 1.8, 1.5, 1, 0.55, 0.35),
          b("escuro", 1.8, 2.9, 1.8, 0.35, 0.45),
          ...vaso(3.2, 2.8),
          ...bancada(1.7, -2.9, 3.4),
          ...mesa(1.6, -1.4, 1.5, 0.8),
          // escada encostada na esquerda
          ...Array.from({ length: 10 }, (_, i) => b("madeira", -3.15, 2.4 - i * 0.24, 0.9, 0.24, 0.27 * (i + 1))),
          b("claro", -2.6, -2.9, 1.4, 0.5, 0.85),
          b("claro", -1, -2.8, 0.45, 0.65, 0.45),
        ],
      },
      {
        y: 2.9,
        alt: 2.6,
        paredes: [
          ...contorno(7.4, 6.6, [[janela(0.8, 1.6), janela(3.9, 2.8, 0.1, 2.1)], [janela(1), janela(4.2)], [janela(1, 1.8), janela(4.6, 1.8)], [janela(1), janela(4.2)]]),
          { de: [-0.4, -3.3], ate: [-0.4, 3.3], vaos: [porta(1.9), porta(4)] },
          { de: [-0.4, 0], ate: [3.7, 0] },
        ],
        moveis: naAltura(2.9, [
          ...cama(1.8, -2.1),
          b("madeira", 3.35, -0.75, 0.55, 1.1, 2.1),
          ...cama(1.6, 1.25),
          ...vaso(3.2, 2.8),
          b("madeira", -2.2, -2.95, 1.8, 0.5, 0.75),
          b("escuro", -2.2, -2.2, 0.5, 0.5, 0.5),
        ]),
      },
    ],
  },
  {
    nome: "Apartamento",
    l: 10.2,
    p: 6.2,
    telhado: null,
    porta: [3.8, 3.1],
    andares: [
      {
        y: 0,
        alt: 2.6,
        paredes: [
          ...contorno(10.2, 6.2, [[janela(0.8, 1.8), janela(3.9, 3.2, 0.1, 2.1), porta(8.4, 1)], [], [janela(0.8, 1.8), janela(4.2), janela(7.6, 0.7, 1.5, 0.6)], [janela(2.3)]]),
          { de: [-1.9, -3.1], ate: [-1.9, 3.1], vaos: [porta(1.2), porta(4)] },
          { de: [-5.1, 0], ate: [-1.9, 0] },
          { de: [1.9, -3.1], ate: [1.9, -0.3], vaos: [porta(1.7)] },
          { de: [1.9, -0.3], ate: [5.1, -0.3], vaos: [porta(0.4)] },
        ],
        moveis: [
          ...cama(-3.5, -1.95),
          b("madeira", -4.75, -0.6, 0.55, 1, 2.1),
          ...cama(-3.5, 1.2),
          ...sofa(0, 0.7),
          b("madeira", 0, 1.7, 1, 0.5, 0.35),
          ...bancada(0, -2.75, 3.3),
          ...mesa(0, -1.35, 1.5, 0.8),
          b("escuro", 1.45, 2.4, 0.4, 0.9, 0.6),
          ...vaso(-1.5, 2.7),
          b("claro", 4.6, -2.6, 0.5, 0.7, 0.45),
          b("claro", 3.2, -2.8, 1.1, 0.48, 0.85),
          b("madeira", 4.8, 1.1, 0.4, 1.6, 2),
        ],
      },
    ],
  },
];

export const area = (c: Casa): number => c.l * c.p * c.andares.length;
/** Altura do que se constrói (sem contar o telhado de duas águas). */
export const alturaParedes = (c: Casa): number => Math.max(...c.andares.map((a) => a.y + a.alt));
export const CUMEEIRA = 1.7;
export const alturaTotal = (c: Casa): number =>
  alturaParedes(c) + (c.telhado === "duas-aguas" ? CUMEEIRA : c.telhado === "plano" ? 0.35 : 0);

// ---------------------------------------------------------------- o tempo

/** Segundos em que cada passo começa; o último é quando vem a próxima casa. */
export const PASSOS = { riscar: 0, levantar: 3.4, mostrar: 7.6, abrir: 9.6, fechar: 13.6, desmontar: 15, fim: 17.6 } as const;

export type Quadro = {
  /** Quanto do risco da planta já foi feito (0 a 1). */
  risco: number;
  /** Até onde a casa está construída (0 a 1 da altura total). */
  obra: number;
  /** Andares e telhado separados para ver por dentro (0 a 1). */
  aberta: number;
  /** Luzes de dentro (0 a 1). */
  luz: number;
  passo: "Riscando a planta" | "Levantando as paredes" | "Pronta" | "Vista por dentro" | "Próximo projeto";
};

const suave = (t: number): number => {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
};
const entre = (t: number, a: number, z: number): number => suave((t - a) / (z - a));

export function quadro(t: number): Quadro {
  const p = PASSOS;
  const desmonta = entre(t, p.desmontar, p.fim - 0.5);
  return {
    risco: Math.min(entre(t, p.riscar + 0.3, p.levantar), 1 - entre(t, p.fim - 0.8, p.fim)),
    obra: entre(t, p.levantar, p.mostrar) * (1 - desmonta),
    aberta: entre(t, p.abrir, p.abrir + 1.4) * (1 - entre(t, p.fechar - 0.2, p.desmontar)),
    luz: entre(t, p.mostrar - 0.6, p.mostrar + 0.6) * (1 - entre(t, p.desmontar, p.desmontar + 0.8)),
    passo:
      t < p.levantar
        ? "Riscando a planta"
        : t < p.mostrar
          ? "Levantando as paredes"
          : t < p.abrir || (t >= p.fechar && t < p.desmontar)
            ? "Pronta"
            : t < p.fechar
              ? "Vista por dentro"
              : "Próximo projeto",
  };
}

export type Traco = { de: [number, number]; ate: [number, number]; inicio: number; fim: number };

/** As paredes do térreo na ordem em que o prumo risca, cada uma com sua parte do tempo
 * (0 a 1), proporcional ao comprimento. */
export function tracos(c: Casa): Traco[] {
  const ps = c.andares[0].paredes;
  const comp = ps.map((p) => Math.hypot(p.ate[0] - p.de[0], p.ate[1] - p.de[1]));
  const total = comp.reduce((a, x) => a + x, 0);
  let feito = 0;
  return ps.map((p, i) => {
    const inicio = feito / total;
    feito += comp[i];
    return { de: p.de, ate: p.ate, inicio, fim: feito / total };
  });
}

/** Onde o prumo está com ``risco`` da planta feito. */
export function ponta(ts: Traco[], risco: number): [number, number] {
  const t = ts.find((x) => risco <= x.fim + 1e-9) ?? ts[ts.length - 1];
  const k = Math.min(1, Math.max(0, (risco - t.inicio) / (t.fim - t.inicio)));
  return [t.de[0] + (t.ate[0] - t.de[0]) * k, t.de[1] + (t.ate[1] - t.de[1]) * k];
}

// ---------------------------------------------------------------- caber na tela

/** Onde a casa aparece: a parte livre da janela, fora do cartão de login. */
export type Espaco = { larg: number; alt: number; dx: number; dy: number };

/** Mesmas medidas da variante ``lado`` do ``index.css`` e das classes do ``Palco``. */
const LARGA = 900;
const CARTAO = 460;
const CARTAO_DEITADO = 360;
/** Faixa de baixo da tela larga, onde fica a frase (some em tela baixa). */
const RODAPE = 150;
const BAIXA = 560;

/** Tela larga ou celular deitado: cartão à direita, casa no resto. Estreita: casa em cima, cartão embaixo.
 * ``dx``/``dy``: quanto o meio da casa sai do meio da janela (px). */
export function espaco(larg: number, alt: number): Espaco {
  if (larg >= LARGA || (larg >= 640 && larg > alt)) {
    const cartao = larg >= LARGA ? CARTAO : CARTAO_DEITADO;
    const rodape = alt > BAIXA ? RODAPE : 0;
    return { larg: larg - cartao, alt: alt - rodape, dx: -cartao / 2, dy: -rodape / 2 };
  }
  const livre = Math.max(180, alt * 0.38);
  return { larg, alt: livre, dx: 0, dy: -(alt - livre) / 2 };
}

/** Distância da câmera para um raio (m) caber no espaço livre. */
export function distancia(raio: number, e: Espaco, altJanela: number, campo: number): number {
  const meia = Math.tan(((campo / 2) * Math.PI) / 180);
  return raio / (meia * Math.min(e.alt, e.larg) / altJanela);
}

/** Coluna da tela de projetos (``max-w-3xl``) e a menor lateral em que uma casa ainda se lê. */
const COLUNA = 768;
const LATERAL_MINIMA = 150;

/** As casas dos dois lados da tela de projetos: px por metro e onde cada uma fica, em px a
 * partir do meio da tela (``y`` para baixo). ``null``: não há lateral. */
export function laterais(larg: number, alt: number): { escala: number; esquerda: [number, number]; direita: [number, number] } | null {
  const lateral = (larg - COLUNA) / 2;
  if (lateral < LATERAL_MINIMA || alt < 420) return null;
  // 15 m cobrem a maior casa e o prumo ao lado dela, em qualquer giro; a sobra de altura é para ela abrir
  const escala = Math.min(lateral / 15, alt / 22);
  const x = larg / 2 - lateral / 2;
  return { escala, esquerda: [-x, alt * 0.1], direita: [x, alt * 0.2] };
}
