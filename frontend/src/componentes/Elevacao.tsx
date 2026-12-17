import { useEffect, useRef, useState } from "react";
import type { ElevacaoTela } from "../dados";
import { enquadrarDesenho, naUnidade } from "../elevacao";
import { formatar, type Unidade } from "../unidades";
import { type Vista, zoom } from "../vista";

/** Cor de cada camada do desenho, com os tokens do tema. */
const COR: Record<string, string> = {
  PAREDE: "var(--tinta)",
  ABERTURA: "var(--projeto)",
  MOVEL: "var(--tinta-suave)",
  HIDRAULICA: "var(--projeto)",
};
const cor = (camada: string) => COR[camada] ?? "var(--tinta)";
const ANCORA = { inicio: "start", meio: "middle", fim: "end" } as const;
/** Altura da maiúscula em relação ao corpo da letra. */
const MAIUSCULA = 0.72;

/** Uma parede do cômodo vista de dentro, com móveis, aberturas, alturas e cotas. Só para
 * ver: roda = zoom, arrastar = deslocar. */
export function Elevacao({ elevacao, unidade }: { elevacao: ElevacaoTela; unidade: Unidade }) {
  const svg = useRef<SVGSVGElement>(null);
  const inteira = enquadrarDesenho(elevacao.limites);
  const inteiraRef = useRef(inteira);
  inteiraRef.current = inteira;
  const [vista, setVista] = useState<Vista | null>(null);
  const v = vista ?? inteira;
  const arrasto = useRef<{ tela: [number, number]; v: Vista; escala: number } | null>(null);
  useEffect(() => {
    const s = svg.current;
    if (!s) return;
    const aoRodar = (ev: WheelEvent) => {
      ev.preventDefault();
      const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(s.getScreenCTM()!.inverse());
      setVista((a) => zoom(a ?? inteiraRef.current, [p.x, p.y], ev.deltaY > 0 ? 1.15 : 1 / 1.15));
    };
    s.addEventListener("wheel", aoRodar, { passive: false });
    return () => s.removeEventListener("wheel", aoRodar);
  }, []);
  const tique = elevacao.altura_texto * 0.4;
  const marcas = elevacao.marcas ?? [];

  return (
    <div className="relative h-full w-full">
      {vista && (
        <button
          className="absolute bottom-3 right-3 z-10 rounded-md border border-linha-forte bg-superficie px-2 py-0.5 text-sm shadow-sm"
          onClick={() => setVista(null)}
        >
          Ver tudo
        </button>
      )}
      {marcas.length > 0 && (
        <p className="absolute bottom-3 left-3 z-10 max-w-[70%] rounded-md border border-linha bg-superficie px-2 py-1 text-xs text-tinta-suave">
          {marcas.map((m) => naUnidade(m, unidade)).join(" · ")}
        </p>
      )}
      {/* folga em cima (botões) e embaixo (marcas) */}
      <div className="h-full w-full bg-papel pb-12 pt-14">
        <svg
          ref={svg}
          viewBox={v.join(" ")}
          role="img"
          aria-label={`Parede vista de frente: ${elevacao.titulo}`}
          className="h-full w-full cursor-grab touch-none select-none overflow-visible active:cursor-grabbing"
          onPointerDown={(e) => {
            if (e.button > 1) return;
            e.preventDefault();
            e.currentTarget.setPointerCapture(e.pointerId);
            arrasto.current = { tela: [e.clientX, e.clientY], v, escala: e.currentTarget.getScreenCTM()!.a };
          }}
          onPointerMove={(e) => {
            const a = arrasto.current;
            if (!a) return;
            const [dx, dy] = [e.clientX - a.tela[0], e.clientY - a.tela[1]];
            if (dx || dy) setVista([a.v[0] - dx / a.escala, a.v[1] - dy / a.escala, a.v[2], a.v[3]]);
          }}
          onPointerUp={() => (arrasto.current = null)}
          onPointerCancel={() => (arrasto.current = null)}
        >
          {(elevacao.formas ?? []).map((f, i) => {
            const p = {
              points: f.pontos.map(([x, y]) => `${x},${-y}`).join(" "),
              fill: f.cheia ? cor(f.camada) : "none",
              fillOpacity: 0.85,
              stroke: f.cheia ? "none" : cor(f.camada),
              strokeWidth: f.camada === "PAREDE" ? 1.5 : 1,
              strokeDasharray: f.tracejada ? "6 4" : undefined,
              vectorEffect: "non-scaling-stroke" as const,
            };
            return f.fechada ? <polygon key={i} {...p} /> : <polyline key={i} {...p} />;
          })}
          {(elevacao.circulos ?? []).map((c, i) => (
            <circle key={i} cx={c.centro[0]} cy={-c.centro[1]} r={c.raio} fill="none" stroke={cor(c.camada)} vectorEffect="non-scaling-stroke" />
          ))}
          {(elevacao.cotas ?? []).map((c, i) => {
            const [[x0, y0], [x1, y1]] = [c.inicio, c.fim];
            const deitada = y0 === y1;
            const [mx, my] = [(x0 + x1) / 2, -(y0 + y1) / 2];
            return (
              <g key={i} stroke="var(--tinta-suave)">
                <line x1={x0} y1={-y0} x2={x1} y2={-y1} vectorEffect="non-scaling-stroke" />
                {[c.inicio, c.fim].map(([x, y], k) => (
                  <line key={k} x1={x - tique} y1={-y + tique} x2={x + tique} y2={-y - tique} vectorEffect="non-scaling-stroke" />
                ))}
                <Escrito
                  texto={formatar(c.valor, unidade, false)}
                  x={deitada ? mx : mx - elevacao.altura_texto * 0.9}
                  y={deitada ? my - elevacao.altura_texto * 0.9 : my}
                  altura={elevacao.altura_texto}
                  girar={deitada ? 0 : 90}
                />
              </g>
            );
          })}
          {(elevacao.textos ?? []).map((t, i) => (
            <Escrito
              key={i}
              texto={naUnidade(t.texto, unidade)}
              x={t.ponto[0]}
              y={-t.ponto[1]}
              altura={t.altura}
              girar={t.rotacao}
              ancora={ANCORA[t.ancora]}
              fill={t.camada === "MOVEL" ? "var(--tinta)" : cor(t.camada)}
            />
          ))}
        </svg>
      </div>
    </div>
  );
}

/** Texto centrado na altura em (x, y); ``altura``: da maiúscula, em mm do imóvel. */
function Escrito({
  texto,
  x,
  y,
  altura,
  girar,
  ancora = "middle",
  fill = "var(--tinta)",
}: {
  texto: string;
  x: number;
  y: number;
  altura: number;
  girar: number;
  ancora?: "start" | "middle" | "end";
  fill?: string;
}) {
  return (
    <text
      transform={`translate(${x} ${y}) rotate(${-girar})`}
      y={altura / 2}
      fontSize={altura / MAIUSCULA}
      textAnchor={ancora}
      fill={fill}
      stroke="var(--papel)"
      strokeWidth={altura * 0.25}
      paintOrder="stroke"
      pointerEvents="none"
    >
      {texto}
    </text>
  );
}
