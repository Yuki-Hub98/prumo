import { Download, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { buscarApi } from "../api/cliente";
import { usePode } from "../conta";
import { btn } from "../estilo";
import { type Formato, FORMATOS, nomeDoArquivo, urlExportar } from "../exportar";
import type { Unidade } from "../unidades";

type Pav = { id: string; nome?: string | null; comodos?: { id: string; nome?: string | null }[] };

/** Botão "Exportar" no topo: escolhe a casa toda ou um cômodo e baixa a planilha de medidas,
 * os desenhos, o projeto em JSON ou tudo junto. Sai a versão da tela, rascunho incluído. */
export function Exportar({
  codigo,
  pavimentos,
  comodo,
  unidade,
}: {
  codigo: string;
  pavimentos: Pav[];
  /** Cômodo selecionado na tela: já vem escolhido. */
  comodo: string | null;
  unidade: Unidade;
}) {
  const liberado = usePode()("exportar");
  const [aberto, setAberto] = useState(false);
  const [alvo, setAlvo] = useState("");
  const [baixando, setBaixando] = useState<Formato | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const caixa = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: PointerEvent) => !caixa.current?.contains(e.target as Node) && setAberto(false);
    const tecla = (e: KeyboardEvent) => e.key === "Escape" && setAberto(false);
    document.addEventListener("pointerdown", fora);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("pointerdown", fora);
      document.removeEventListener("keydown", tecla);
    };
  }, [aberto]);

  const baixar = async (formato: Formato) => {
    setBaixando(formato);
    setErro(null);
    try {
      const r = await buscarApi(urlExportar(codigo, formato, alvo || null, unidade));
      if (!r.ok) {
        const corpo = (await r.json().catch(() => null)) as { mensagem?: string } | null;
        throw new Error(corpo?.mensagem ?? `a API respondeu ${r.status}`);
      }
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = nomeDoArquivo(r.headers.get("content-disposition"), `${codigo}-${formato}`);
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setErro(e instanceof Error ? e.message : String(e));
    } finally {
      setBaixando(null);
    }
  };
  const demorado = FORMATOS.find((f) => f.formato === baixando)?.demora;

  return (
    <div className="relative" ref={caixa}>
      <button
        type="button"
        className={btn("fantasma", "sm")}
        aria-expanded={aberto}
        disabled={!liberado}
        onClick={() => {
          if (!aberto && !baixando) {
            setAlvo(comodo ?? "");
            setErro(null);
          }
          setAberto(!aberto);
        }}
        title={liberado ? "Baixar medidas, desenhos e o projeto" : "Exportar não está liberado na sua conta"}
      >
        {baixando ? <LoaderCircle size={16} className="animate-spin" /> : <Download size={16} />} Exportar
      </button>
      {aberto && (
        <div
          role="dialog"
          aria-label="Exportar"
          className="absolute right-0 top-full z-30 mt-1 grid w-80 grid-cols-1 gap-2 rounded-md border border-linha-forte bg-superficie p-3 text-sm whitespace-normal shadow-lg"
        >
          <label className="grid gap-1">
            <span className="text-xs text-tinta-suave">O que exportar</span>
            <select className="rounded-md border" value={alvo} disabled={!!baixando} onChange={(e) => setAlvo(e.target.value)}>
              <option value="">Casa toda</option>
              {pavimentos.map((p) => (
                <optgroup key={p.id} label={p.nome ?? p.id}>
                  {(p.comodos ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nome ?? c.id}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
          <ul className="grid gap-1">
            {FORMATOS.map((f) => (
              <li key={f.formato}>
                <button
                  type="button"
                  disabled={!!baixando}
                  onClick={() => void baixar(f.formato)}
                  className="flex w-full items-start gap-2 rounded-md border border-linha px-2 py-1.5 text-left hover:bg-superficie-2 disabled:opacity-50"
                >
                  {baixando === f.formato ? (
                    <LoaderCircle size={16} className="mt-0.5 shrink-0 animate-spin" />
                  ) : (
                    <Download size={16} className="mt-0.5 shrink-0 text-tinta-suave" />
                  )}
                  <span>
                    <span className="font-semibold">{f.nome}</span>
                    <span className="block text-xs text-tinta-suave">{f.dica}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <p className="text-xs text-tinta-suave" role="status">
            {baixando
              ? demorado && !alvo
                ? "Desenhando a casa toda… pode levar 1 minuto. Pode continuar usando a tela."
                : "Preparando…"
              : "As fotos realistas ficam na aba Imagens."}
          </p>
          {erro && <p className="text-xs text-erro">{erro}</p>}
        </div>
      )}
    </div>
  );
}
