import createClient from "openapi-fetch";
import type { components, paths } from "./esquema";

export const URL_API: string = import.meta.env.VITE_API_URL ?? "http://localhost:8010";

/** A sessão acabou (venceu, saiu em outra aba, conta desativada): o App volta para o login. */
export const AVISO_SAIU = "prumo-saiu";

/** ``fetch`` da API: leva o cookie da sessão e avisa quando ela acabou. */
export async function buscarApi(pedido: RequestInfo | URL, opcoes?: RequestInit): Promise<Response> {
  const r = await fetch(pedido, { ...opcoes, credentials: "include" });
  if (r.status === 401) {
    const corpo = (await r.clone().json().catch(() => null)) as { erro?: string } | null;
    if (corpo?.erro === "entrar") window.dispatchEvent(new Event(AVISO_SAIU));
  }
  return r;
}

export const api = createClient<paths>({ baseUrl: URL_API, fetch: buscarApi });

export type Esquemas = components["schemas"];
/** Medida enviada à API (mm inteiros + origem). */
export type Medida = Esquemas["Medida"];

/** Buscas tipadas; os tipos de resposta saem delas (iguais ao que a API devolve). */
export const buscar = {
  geometria: (codigo: string, pavimento: string) =>
    ou(
      api.GET("/projetos/{codigo}/pavimentos/{pavimento}/geometria", {
        params: { path: { codigo, pavimento } },
      }),
    ),
  problemas: (codigo: string) =>
    ou(api.GET("/projetos/{codigo}/problemas", { params: { path: { codigo } } })),
  projeto: (codigo: string) =>
    ou(api.GET("/projetos/{codigo}", { params: { path: { codigo } } })),
  variacoes: (codigo: string, comodo: string) =>
    ou(
      api.GET("/projetos/{codigo}/comodos/{comodo}/variacoes", {
        params: { path: { codigo, comodo } },
      }),
    ),
  renders: (codigo: string, comodo: string) =>
    ou(api.GET("/projetos/{codigo}/renders", { params: { path: { codigo }, query: { comodo } } })),
  rendersPavimento: (codigo: string, pavimento: string) =>
    ou(api.GET("/projetos/{codigo}/renders", { params: { path: { codigo }, query: { pavimento } } })),
  moverMovel: (codigo: string, comodo: string, id_: string, versao: number, body: object) =>
    ou(
      api.POST("/projetos/{codigo}/comodos/{comodo}/moveis/{id_}/mover", {
        params: { path: { codigo, comodo, id_ }, query: { versao } },
        body,
      }),
    ),
};

export type PavimentoTela = Awaited<ReturnType<typeof buscar.geometria>>;
export type MovelTela = PavimentoTela["moveis"][number];
export type Problema = Awaited<ReturnType<typeof buscar.problemas>>[number];
export type ProjetoCompleto = Awaited<ReturnType<typeof buscar.projeto>>;
export type ResultadoEdicao = Awaited<ReturnType<typeof buscar.moverMovel>>;
export type Variacao = Awaited<ReturnType<typeof buscar.variacoes>>[string];
export type Cores = Esquemas["CoresVariacao"];
export type InfoRender = Awaited<ReturnType<typeof buscar.renders>>[number];

/** Erro da API num texto para mostrar (409 de versão, 422 de edição inválida...). */
export class ErroApi extends Error {
  constructor(
    mensagem: string,
    readonly status: number,
  ) {
    super(mensagem);
  }
}

export function mensagemDe(erro: unknown, status: number): ErroApi {
  const e = erro as { mensagem?: string; detail?: { msg: string; loc: string[] }[] | string };
  if (e?.mensagem) return new ErroApi(e.mensagem, status);
  if (Array.isArray(e?.detail))
    return new ErroApi(e.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`).join("; "), status);
  return new ErroApi(typeof e?.detail === "string" ? e.detail : `erro ${status}`, status);
}

/** Desembrulha a resposta do openapi-fetch: dado ou exceção legível. */
export async function ou<T>(
  pedido: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await pedido;
  if (error !== undefined || data === undefined) throw mensagemDe(error, response.status);
  return data;
}

export type Referencia = Esquemas["ReferenciaResumo"];

/** Sobe uma foto de referência do cômodo (o corpo é a própria imagem). */
export async function enviarFoto(codigo: string, comodo: string, arquivo: File): Promise<Referencia> {
  const caminho = `/projetos/${encodeURIComponent(codigo)}/comodos/${encodeURIComponent(comodo)}/referencias`;
  const r = await buscarApi(`${URL_API}${caminho}?nome=${encodeURIComponent(arquivo.name)}`, {
    method: "POST",
    headers: { "Content-Type": arquivo.type || "application/octet-stream" },
    body: arquivo,
  });
  const corpo = await r.json().catch(() => undefined);
  if (!r.ok) throw mensagemDe(corpo, r.status);
  return corpo as Referencia;
}

/** Endereço da imagem da foto de referência. */
export const urlFoto = (codigo: string, id: number) => `${URL_API}/projetos/${encodeURIComponent(codigo)}/referencias/${id}/arquivo`;
