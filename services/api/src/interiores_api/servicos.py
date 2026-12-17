"""Camada de serviço (pré-filtro entre as rotas e o core).

Aqui fica a orquestração: carregar o projeto do banco, chamar a função de edição
do core, gravar a versão nova com histórico, reexportar o JSON e registrar o
log. **Regra de negócio não entra aqui**: quem decide se a edição é válida é o
``interiores_core.edicao``; aqui só se confere o que é do pedido (projeto
existe, versão em que o pedido foi feito, formato) e se traduz o resultado.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from interiores_api import visao
from interiores_api.config import Config
from interiores_api.esquemas import (
    Cena3D,
    EstadoIa,
    GrupoTinta,
    InfoRascunho,
    InfoRender,
    ItemHistorico,
    Lata,
    MedidaEstimada,
    ModeloAberturaResumo,
    ModeloProprioResumo,
    Mudanca,
    NovoModeloAbertura,
    NovoModeloProprio,
    NovoProjeto,
    PedidoRender,
    PedidoRenderPavimento,
    Preferencias,
    ProjetoCompleto,
    QuantidadesAcabamento,
    ReferenciaResumo,
    RendersApagados,
    ResultadoEdicao,
    ResumoProjeto,
    ResumoVersao,
    SuperficieTinta,
    Tinta,
    Versoes,
    Vista,
)
from interiores_api.fila import Fila
from interiores_api.permissoes import Quem
from interiores_banco import arquivos, rascunho, referencias, renders, repositorio
from interiores_banco import tabelas as t
from interiores_banco import versoes as volta
from interiores_banco.mapear import Conteudo
from interiores_cad.movel import desenhar_movel
from interiores_cad.pdf import pdf_em_bytes
from interiores_cad.tela import ElevacaoTela, elevacoes
from interiores_core import revestimentos
from interiores_core import tinta as calculo_tinta
from interiores_core.carregar import ProjetoCarregado
from interiores_core.catalogo_aberturas import ABERTURAS_JANELA, FOLHAS_PORTA
from interiores_core.edicao import Alteracao, Edicao, diferencas, renomear_projeto
from interiores_core.edicao_moveis import EdicaoMoveis
from interiores_core.edicao_variacoes import validar_variacao
from interiores_core.geometria import pavimento_abaixo
from interiores_core.medidas import medidas_estimadas
from interiores_core.modelo import DadosComodo, Janela, Movel, Porta, Projeto, Variacao
from interiores_core.modelos_proprios import abertura_do_modelo, modelo_da_abertura, modelo_do_movel
from interiores_core.referencias import (
    AnaliseFoto,
    CorDaFoto,
    cores_da_paleta,
    sugestoes,
    variacao_da_foto,
)
from interiores_core.regras import checar
from interiores_core.tela import (
    PavimentoTela,
    PlanejadoTela,
    pavimento_para_tela,
    planejado_para_tela,
)
from interiores_core.validacao import ORDEM_SEVERIDADE, Problema, validar
from interiores_relatorios.foto import paleta as paleta_da_foto
from interiores_relatorios.foto import tipo_da_foto
from interiores_relatorios.lista_corte import montar_planilha as planilha_corte
from interiores_relatorios.tinta import cores_das_variacoes
from interiores_relatorios.tinta import montar_planilha as planilha_tinta
from interiores_render.cena import (
    VISTAS_PAVIMENTO,
    montar_cena,
    montar_cena_casa,
    montar_cena_pavimento,
    vistas_do_comodo,
)
from interiores_render.gerar import IMAGENS_POR_RENDER, QUALIDADES

log = structlog.get_logger("interiores.api")

Operacao = Callable[[Projeto], Edicao]
OperacaoMoveis = Callable[[Projeto, DadosComodo | None, dict[str, object]], EdicaoMoveis]


def _completo(conteudo: Conteudo, versao: int) -> ProjetoCompleto:
    return ProjetoCompleto(
        versao=versao,
        projeto=conteudo.projeto,
        comodos=conteudo.comodos,
        variacoes=conteudo.variacoes,
    )


def _mudancas(alteracoes: list[Alteracao]) -> list[Mudanca]:
    return [Mudanca(caminho=a.caminho, antes=a.antes, depois=a.depois) for a in alteracoes]


def _info(r: t.Render) -> InfoRender:
    agora = datetime.now(UTC)
    decorrido = ((r.fim or agora) - r.inicio).total_seconds() if r.inicio is not None else None
    restante: float | None = None
    if r.status == "na_fila":
        restante = r.estimativa_s
    elif r.status == "rodando" and decorrido is not None:
        if r.progresso >= 0.05:  # ritmo real do Blender
            restante = decorrido * (1 - r.progresso) / r.progresso
        elif r.estimativa_s is not None:
            restante = max(r.estimativa_s - decorrido, 0.0)
    elif r.status == "pronto":
        restante = 0.0
    nomes = [n for n in (r.arquivos or []) if n.endswith(".png")] if r.status == "pronto" else []
    return InfoRender(
        id=r.id,
        escopo="pavimento" if r.escopo == "pavimento" else "comodo",
        comodo=r.comodo,
        variacao=r.variacao,
        qualidade=r.qualidade,
        vistas=list(r.vistas),
        decorar=r.decorar,
        status=r.status,
        progresso=r.progresso,
        imagem_atual=r.imagem_atual,
        imagens=r.imagens,
        estimativa_s=r.estimativa_s,
        restante_s=round(restante, 1) if restante is not None else None,
        decorrido_s=round(decorrido, 1) if decorrido is not None else None,
        duracao_s=r.duracao_s,
        em_cache=r.em_cache,
        versao_projeto=r.versao_projeto,
        criado_em=r.criado_em.isoformat(),
        erro=r.erro.partition("\nTraceback")[0] if r.erro else None,  # o resto é para o log
        imagens_url=[f"/renders/{r.id}/imagens/{n}" for n in nomes],
        modelo_url=f"/renders/{r.id}/modelo" if _modelo(r) else None,
    )


def _modelo(r: t.Render) -> str | None:
    """Nome do .glb de um render pronto (``None`` se ainda não tem)."""
    if r.status != "pronto":
        return None
    return next((n for n in (r.arquivos or []) if n.endswith(".glb")), None)


@dataclass
class Servico:
    sessao: Session
    config: Config
    quem: Quem
    fila: Fila | None = None

    # ------------------------------------------------------------ leitura

    def listar(self) -> list[ResumoProjeto]:
        """Os projetos da pessoa e os que outros dividiram com ela."""
        eu = self.quem.usuario
        linhas = self.sessao.execute(
            select(t.Projeto, t.ProjetoPessoa.pode_editar, t.Usuario.nome)
            .outerjoin(
                t.ProjetoPessoa,
                (t.ProjetoPessoa.projeto_id == t.Projeto.id)
                & (t.ProjetoPessoa.usuario_id == eu.id),
            )
            .outerjoin(t.Usuario, t.Usuario.id == t.Projeto.dono_id)
            .where((t.Projeto.dono_id == eu.id) | t.ProjetoPessoa.usuario_id.is_not(None))
            .order_by(t.Projeto.codigo)
        )
        return [
            ResumoProjeto(
                codigo=p.codigo,
                versao=p.versao,
                imovel=p.imovel_tipo,
                apelido=p.endereco_apelido,
                rascunho=p.rascunho_desde is not None,
                acesso="dono" if p.dono_id == eu.id else "edicao" if edita else "leitura",
                dono=None if p.dono_id == eu.id else dono,
            )
            for p, edita, dono in linhas
        ]

    def ler(self, codigo: str) -> ProjetoCompleto:
        conteudo, versao = repositorio.ler(self.sessao, codigo)
        return _completo(conteudo, versao)

    def versao(self, codigo: str, versao: int) -> ProjetoCompleto:
        return _completo(repositorio.snapshot(self.sessao, codigo, versao), versao)

    def versoes(self, codigo: str) -> Versoes:
        """Lista de versões e para onde o desfazer e o refazer levariam agora."""
        lista = repositorio.versoes(self.sessao, codigo)
        ops = {v.versao: v.operacao for v in lista}
        atual = lista[0].versao
        resumos = []
        for v in lista:
            lida = volta.ler_operacao(v.operacao)
            resumos.append(
                ResumoVersao(
                    versao=v.versao,
                    quando=v.quando.isoformat(),
                    operacao=v.operacao,
                    tipo=lida[0] if lida else None,
                    para=lida[1] if lida else None,
                    alteracoes=v.alteracoes,
                    caminhos=v.caminhos,
                )
            )
        aberto = rascunho.estado(self.sessao, codigo)
        if aberto is None:
            desfazer, refazer = volta.alvo_desfazer(ops, atual), volta.alvo_refazer(ops, atual)
            info = None
        else:
            # no rascunho: um passo para trás/frente; sem passos, o desfazer das versões
            desfazer = atual - 1 if aberto.passos > 0 else volta.alvo_desfazer(ops, atual)
            refazer = atual + 1 if aberto.refazer else None
            info = InfoRascunho(desde=aberto.desde, passos=aberto.passos, refazer=aberto.refazer)
        return Versoes(
            atual=atual, desfazer=desfazer, refazer=refazer, versoes=resumos, rascunho=info
        )

    def geometria(self, codigo: str, pavimento: str) -> PavimentoTela:
        c, _ = repositorio.ler(self.sessao, codigo)
        pav = next((p for p in c.projeto.pavimentos if p.id == pavimento), None)
        if pav is None:
            raise KeyError(f"pavimento '{pavimento}' não existe")
        return pavimento_para_tela(pav, c.comodos, pavimento_abaixo(c.projeto, pav))

    def planejado(self, codigo: str, comodo: str, id_: str) -> PlanejadoTela:
        """Vista de frente do móvel planejado (versão atual, rascunho incluído)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        dados = c.comodos.get(comodo)
        movel = next((m for m in dados.moveis if m.id == id_), None) if dados else None
        if movel is None:
            raise KeyError(f"móvel '{id_}' não existe em '{comodo}'")
        return planejado_para_tela(movel)

    def preferencias(self) -> Preferencias:
        linhas = self.sessao.scalars(
            select(t.Preferencia).where(t.Preferencia.usuario_id == self.quem.usuario.id)
        )
        return Preferencias.model_validate({p.chave: p.valor for p in linhas})

    def salvar_preferencias(self, novas: Preferencias) -> Preferencias:
        for chave, valor in novas.model_dump(mode="json", exclude_unset=True).items():
            nova = insert(t.Preferencia).values(
                usuario_id=self.quem.usuario.id, chave=chave, valor=valor
            )
            self.sessao.execute(
                nova.on_conflict_do_update(
                    index_elements=["usuario_id", "chave"], set_={"valor": valor}
                )
            )
        self.sessao.flush()
        return self.preferencias()

    def problemas(self, codigo: str) -> list[Problema]:
        """Validação estrutural + checagens de uso (passagem, cama, portas...)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        regras = tomllib.loads(c.regras_toml) if c.regras_toml else {}
        todos = validar(c.projeto, c.comodos) + checar(c.projeto, c.comodos, regras)
        return sorted(todos, key=lambda p: ORDEM_SEVERIDADE[p.severidade])

    def _id(self, codigo: str) -> int:
        id_ = self.sessao.scalar(select(t.Projeto.id).where(t.Projeto.codigo == codigo))
        if id_ is None:
            raise repositorio.ProjetoInexistenteError(f"projeto '{codigo}' não está no banco")
        return id_

    def estimadas(self, codigo: str) -> list[MedidaEstimada]:
        """A lista "falta medir": toda medida ainda com origem estimada."""
        linhas = self.sessao.scalars(
            select(t.Medida)
            .where(t.Medida.projeto_id == self._id(codigo), t.Medida.origem == "estimada")
            .order_by(t.Medida.caminho)
        )
        return [
            MedidaEstimada(
                caminho=m.caminho,
                pavimento=m.pavimento,
                comodo=m.comodo,
                entidade=m.entidade,
                entidade_codigo=m.entidade_codigo,
                campo=m.campo,
                valor=m.valor,
                obs=m.obs,
            )
            for m in linhas
        ]

    def historico(self, codigo: str, desde: int = 0) -> list[ItemHistorico]:
        projeto_id = self._id(codigo)
        atual = self.sessao.scalar(select(t.Projeto.versao).where(t.Projeto.id == projeto_id))
        linhas = self.sessao.scalars(
            select(t.Historico)
            .where(
                t.Historico.projeto_id == projeto_id,
                t.Historico.versao > desde,
                t.Historico.versao <= (atual or 0),  # sem os passos de rascunho desfeitos
            )
            .order_by(t.Historico.versao, t.Historico.id)
        )
        return [
            ItemHistorico(
                versao=h.versao,
                quando=h.quando.isoformat(),
                fonte=h.fonte,
                operacao=h.operacao,
                caminho=h.caminho,
                antes=h.antes,
                depois=h.depois,
            )
            for h in linhas
        ]

    # ------------------------------------------------------------ escrita

    def _gravar(
        self,
        conteudo: Conteudo,
        operacao: str,
        versao: int | None,
        alteracoes: list[Alteracao] | None = None,
        em_rascunho: bool = True,
    ) -> int:
        """Grava a versão nova. Pela tela, toda edição é um passo de rascunho (só vai para
        ``projetos/`` ao salvar o rascunho); ``em_rascunho=False`` grava direto."""
        codigo = conteudo.projeto.projeto
        gravado = repositorio.gravar(
            self.sessao,
            conteudo,
            fonte="api",
            operacao=operacao,
            versao_esperada=versao,
            alteracoes=alteracoes,
            rascunho=em_rascunho,
        )
        aberto = rascunho.estado(self.sessao, codigo) is not None
        if self.config.exportar and gravado.alteracoes and not aberto:
            arquivos.exportar(self.sessao, codigo, self.config.pasta_projetos / codigo)
        log.info(
            "projeto gravado",
            projeto=codigo,
            operacao=operacao,
            versao=gravado.versao,
            alteracoes=len(gravado.alteracoes),
        )
        return gravado.versao

    def criar(self, novo: NovoProjeto) -> ProjetoCompleto:
        if novo.codigo in repositorio.codigos(self.sessao):
            raise ValueError(f"já existe um projeto '{novo.codigo}'")
        projeto = Projeto.model_validate(
            {
                "schema_version": 1,
                "projeto": novo.codigo,
                "imovel": {"tipo": novo.imovel, "endereco_apelido": novo.apelido},
                "pavimentos": [novo.pavimento.model_dump(mode="json", exclude_none=True)],
            }
        )
        conteudo = Conteudo(projeto)
        versao = self._gravar(conteudo, "criar_projeto", versao=0)
        linha = self.sessao.scalars(select(t.Projeto).where(t.Projeto.codigo == novo.codigo)).one()
        linha.dono_id = self.quem.usuario.id
        return _completo(conteudo, versao)

    def exigir_acabamentos(self, campos: Mapping[str, Any]) -> None:
        """Piso, cerâmica e forro chegam pela mesma rota do cômodo, mas são outra função."""
        if any(campos.get(c) is not None for c in ("revestimento_piso", "revestimentos", "forro")):
            self.quem.exigir("pisos")

    def _leio(self, codigo: str) -> None:
        """Para o projeto que vem no corpo do pedido: o porteiro só confere o do endereço."""
        self.quem.acesso(codigo)

    def editar(
        self,
        codigo: str,
        versao: int,
        nome: str,
        operacao: Operacao,
        remover_comodos: list[str] | None = None,
    ) -> ResultadoEdicao:
        """Aplica uma edição do core em cima da ``versao`` que o pedido viu.

        ``remover_comodos`` tira também o mobiliário e as variações desses cômodos,
        que não fazem parte do ``Projeto`` (orquestração, não regra).
        """
        atual, na_base = repositorio.ler(self.sessao, codigo)
        if versao != na_base:
            raise repositorio.ConflitoDeVersaoError(codigo, versao, na_base)
        ed = operacao(atual.projeto)
        comodos, variacoes = dict(atual.comodos), dict(atual.variacoes)
        for c in remover_comodos or []:
            comodos.pop(c, None)
            variacoes.pop(c, None)
        novo = Conteudo(ed.projeto, comodos, variacoes, atual.regras_toml)
        # removendo cômodo o mobiliário também muda: a diferença é recalculada inteira
        alteracoes = None if remover_comodos else repositorio.do_projeto(ed.alteracoes)
        nova_versao = self._gravar(novo, nome, versao, alteracoes)
        return ResultadoEdicao(
            versao=nova_versao,
            alteracoes=_mudancas(repositorio.do_projeto(ed.alteracoes)),
            novos=ed.novos,
            problemas=ed.problemas,
        )

    def editar_moveis(
        self, codigo: str, versao: int, comodo: str, nome: str, operacao: OperacaoMoveis
    ) -> ResultadoEdicao:
        """Edição do mobiliário de ``comodo`` (``comodos/<id>.json``) sobre a ``versao``."""
        atual, na_base = repositorio.ler(self.sessao, codigo)
        if versao != na_base:
            raise repositorio.ConflitoDeVersaoError(codigo, versao, na_base)
        regras = tomllib.loads(atual.regras_toml) if atual.regras_toml else {}
        ed = operacao(atual.projeto, atual.comodos.get(comodo), regras)
        comodos = {**atual.comodos, comodo: ed.dados}
        novo = Conteudo(atual.projeto, comodos, atual.variacoes, atual.regras_toml)
        nova_versao = self._gravar(novo, nome, versao, ed.alteracoes)
        return ResultadoEdicao(
            versao=nova_versao,
            alteracoes=_mudancas(ed.alteracoes),
            novos=ed.novos,
            problemas=ed.problemas,
        )

    # ------------------------------------------------------------ modelos próprios

    def modelos_proprios(self) -> list[ModeloProprioResumo]:
        linhas = self.sessao.scalars(
            select(t.ModeloProprio)
            .where(t.ModeloProprio.dono_id == self.quem.usuario.id)
            .order_by(t.ModeloProprio.nome)
        )
        return [_resumo_modelo(m) for m in linhas]

    def modelo_proprio(self, codigo: str) -> t.ModeloProprio:
        m = self.sessao.scalar(
            select(t.ModeloProprio).where(
                t.ModeloProprio.codigo == codigo, t.ModeloProprio.dono_id == self.quem.usuario.id
            )
        )
        if m is None:
            raise KeyError(f"modelo próprio '{codigo}' não existe")
        return m

    def criar_modelo_proprio(self, pedido: NovoModeloProprio) -> ModeloProprioResumo:
        """Guarda o móvel (como está agora, rascunho incluído) como modelo próprio."""
        self._leio(pedido.projeto)
        c, _ = repositorio.ler(self.sessao, pedido.projeto)
        dados = c.comodos.get(pedido.comodo)
        movel = next((m for m in dados.moveis if m.id == pedido.movel), None) if dados else None
        if movel is None:
            raise KeyError(f"móvel '{pedido.movel}' não existe em '{pedido.comodo}'")
        base = slug_modelo(pedido.nome)
        existentes = {m.codigo for m in self.modelos_proprios()}
        codigo, n = base, 2
        while codigo in existentes:
            codigo, n = f"{base}-{n}", n + 1
        linha = t.ModeloProprio(
            dono_id=self.quem.usuario.id,
            codigo=codigo,
            nome=pedido.nome.strip(),
            tipo=movel.tipo,
            dados=modelo_do_movel(movel),
        )
        self.sessao.add(linha)
        self.sessao.flush()
        return _resumo_modelo(linha)

    def apagar_modelo_proprio(self, codigo: str) -> None:
        self.sessao.delete(self.modelo_proprio(codigo))
        self.sessao.flush()

    # ------------------------------------------------------------ modelos de porta/janela

    def modelos_aberturas(self) -> list[ModeloAberturaResumo]:
        linhas = self.sessao.scalars(
            select(t.ModeloAbertura)
            .where(t.ModeloAbertura.dono_id == self.quem.usuario.id)
            .order_by(t.ModeloAbertura.tipo, t.ModeloAbertura.nome)
        )
        return [_resumo_modelo_abertura(m) for m in linhas]

    def modelo_abertura(self, codigo: str) -> t.ModeloAbertura:
        m = self.sessao.scalar(
            select(t.ModeloAbertura).where(
                t.ModeloAbertura.codigo == codigo, t.ModeloAbertura.dono_id == self.quem.usuario.id
            )
        )
        if m is None:
            raise KeyError(f"modelo de porta/janela '{codigo}' não existe")
        return m

    def criar_modelo_abertura(self, pedido: NovoModeloAbertura) -> ModeloAberturaResumo:
        """Guarda a porta/janela (como está agora, rascunho incluído) como modelo próprio."""
        self._leio(pedido.projeto)
        c, _ = repositorio.ler(self.sessao, pedido.projeto)
        pav = next((p for p in c.projeto.pavimentos if p.id == pedido.pavimento), None)
        if pav is None:
            raise KeyError(f"pavimento '{pedido.pavimento}' não existe")
        a = next((x for x in pav.aberturas if x.id == pedido.abertura), None)
        if a is None:
            raise KeyError(f"porta/janela '{pedido.abertura}' não existe em '{pav.id}'")
        base = slug_modelo(pedido.nome)
        existentes = {m.codigo for m in self.modelos_aberturas()}
        codigo, n = base, 2
        while codigo in existentes:
            codigo, n = f"{base}-{n}", n + 1
        linha = t.ModeloAbertura(
            dono_id=self.quem.usuario.id,
            codigo=codigo,
            nome=pedido.nome.strip(),
            tipo=a.tipo,
            dados=modelo_da_abertura(a),
        )
        self.sessao.add(linha)
        self.sessao.flush()
        return _resumo_modelo_abertura(linha)

    def apagar_modelo_abertura(self, codigo: str) -> None:
        self.sessao.delete(self.modelo_abertura(codigo))
        self.sessao.flush()

    def abertura_de_modelo(self, codigo: str, **lugar: Any) -> dict[str, Any]:
        """A porta/janela nova (dict), igual ao modelo, no lugar pedido."""
        return abertura_do_modelo(self.modelo_abertura(codigo).dados, **lugar)

    # ------------------------------------------------------------ fotos de referência

    def _comodo(self, codigo: str, comodo: str) -> tuple[Conteudo, str]:
        """O conteúdo do projeto e o tipo do cômodo (erro se o cômodo não existe)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        pav = c.projeto.pavimento_do_comodo(comodo)
        if pav is None:
            raise KeyError(f"cômodo '{comodo}' não existe no projeto")
        com = pav.comodo(comodo)
        assert com is not None
        return c, com.tipo

    def _resumo_referencia(self, r: t.Referencia, c: Conteudo) -> ReferenciaResumo:
        paleta = [CorDaFoto.model_validate(x) for x in r.paleta]
        analise = AnaliseFoto.model_validate(r.analise) if r.analise else None
        dados = c.comodos.get(r.comodo)
        moveis = dados.moveis if dados else []
        cores = analise.cores if analise else cores_da_paleta(paleta)
        nome = Path(r.nome).stem
        variacao = variacao_da_foto(
            r.comodo, f"Como a foto {nome}", cores, analise.moveis if analise else (), moveis,
            descricao=(f"{analise.estilo}: {analise.descricao}" if analise
                       else f"Cores tiradas da foto {r.nome}"),
        )  # fmt: skip
        return ReferenciaResumo(
            id=r.id, comodo=r.comodo, nome=r.nome, tipo=r.tipo, tamanho=r.tamanho,
            paleta=paleta, analise=analise, analisada_em=r.analisada_em, variacao=variacao,
            sugestoes=sugestoes(moveis, analise) if analise else [],
        )  # fmt: skip

    def referencias(self, codigo: str, comodo: str) -> list[ReferenciaResumo]:
        c, _ = self._comodo(codigo, comodo)
        return [
            self._resumo_referencia(r, c) for r in referencias.listar(self.sessao, codigo, comodo)
        ]

    def subir_referencia(
        self, codigo: str, comodo: str, nome: str, dados: bytes
    ) -> ReferenciaResumo:
        """Guarda a foto (a mesma foto de novo não duplica) e copia para ``referencias/``."""
        c, _ = self._comodo(codigo, comodo)
        referencias.conferir_tamanho(dados)  # antes de abrir a imagem
        tipo = tipo_da_foto(dados)  # erro (422) se não for JPEG/PNG/WebP
        paleta = [x.model_dump() for x in paleta_da_foto(dados)]
        r, nova = referencias.guardar(self.sessao, codigo, comodo, nome, dados, tipo, paleta)
        if nova and self.config.exportar:
            referencias.gravar_arquivo(self.config.pasta_projetos / codigo, r)
        log.info("foto de referência", projeto=codigo, comodo=comodo, nome=r.nome, nova=nova)
        return self._resumo_referencia(r, c)

    def referencia(self, codigo: str, id_: int) -> t.Referencia:
        return referencias.obter(self.sessao, codigo, id_)

    def apagar_referencia(self, codigo: str, id_: int) -> None:
        r = referencias.obter(self.sessao, codigo, id_)
        if self.config.exportar:
            referencias.apagar_arquivo(self.config.pasta_projetos / codigo, r)
        referencias.apagar(self.sessao, r)

    def analisar_referencia(self, codigo: str, id_: int, cliente: Any = None) -> ReferenciaResumo:
        """Pede a análise à IA de visão (serviço externo, custa por foto) e guarda."""
        r = referencias.obter(self.sessao, codigo, id_)
        c, tipo = self._comodo(codigo, r.comodo)
        analise = visao.analisar(
            r.dados, tipo, self.config.ia_chave, self.config.ia_modelo, cliente=cliente
        )
        referencias.salvar_analise(self.sessao, r, analise.model_dump(mode="json"))
        return self._resumo_referencia(r, c)

    def estado_ia(self) -> EstadoIa:
        return EstadoIa(visao=bool(self.config.ia_chave), modelo=self.config.ia_modelo)

    # ------------------------------------------------------------ variações

    def variacoes(self, codigo: str, comodo: str) -> dict[str, Variacao]:
        c, _ = repositorio.ler(self.sessao, codigo)
        if c.projeto.pavimento_do_comodo(comodo) is None:
            raise KeyError(f"cômodo '{comodo}' não existe no projeto")
        return dict(sorted(c.variacoes.get(comodo, {}).items()))

    def salvar_variacao(
        self, codigo: str, versao: int, comodo: str, nome: str, dados: dict[str, object] | None
    ) -> ResultadoEdicao:
        """Cria/substitui (``dados``) ou apaga (``None``) a variação ``nome`` do cômodo."""
        atual, na_base = repositorio.ler(self.sessao, codigo)
        if versao != na_base:
            raise repositorio.ConflitoDeVersaoError(codigo, versao, na_base)
        do_comodo = dict(atual.variacoes.get(comodo, {}))
        if dados is None:
            if nome not in do_comodo:
                raise KeyError(f"variação '{nome}' não existe em '{comodo}'")
            del do_comodo[nome]
        else:
            do_comodo[nome] = validar_variacao(atual.projeto, comodo, nome, dados)
        variacoes = {k: v for k, v in atual.variacoes.items() if k != comodo}
        if do_comodo:
            variacoes[comodo] = do_comodo
        novo = Conteudo(atual.projeto, atual.comodos, variacoes, atual.regras_toml)
        operacao = "remover_variacao" if dados is None else "salvar_variacao"
        nova_versao = self._gravar(novo, operacao, versao)
        hist = self.historico(codigo, versao)
        return ResultadoEdicao(
            versao=nova_versao,
            alteracoes=[Mudanca(caminho=h.caminho, antes=h.antes, depois=h.depois) for h in hist],
            novos=[],
            problemas=[],
        )

    # ------------------------------------------------------------ render (fila)

    def pedir_render(self, codigo: str, comodo: str, pedido: PedidoRender) -> InfoRender:
        """Põe o render na fila (ou devolve o mesmo pedido, se já estiver na fila)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        if c.projeto.pavimento_do_comodo(comodo) is None:
            raise KeyError(f"cômodo '{comodo}' não existe no projeto")
        if pedido.variacao != "base" and pedido.variacao not in c.variacoes.get(comodo, {}):
            raise KeyError(f"variação '{pedido.variacao}' não existe em '{comodo}'")
        disponiveis = {v.nome for v in self._vistas(c, comodo)}
        fora = [v for v in pedido.vistas if v not in disponiveis]
        if fora:
            raise ValueError(
                f"vista(s) {', '.join(fora)} não existem em '{comodo}' "
                f"({', '.join(sorted(disponiveis))})"
            )
        if self.fila is None:
            raise RuntimeError("fila de render não configurada")
        vistas = list(dict.fromkeys(pedido.vistas))  # sem repetidas, na ordem pedida
        r, novo = renders.pedir(
            self.sessao, codigo, comodo, pedido.variacao, pedido.qualidade,
            QUALIDADES[pedido.qualidade], vistas, decorar=pedido.decorar,
        )  # fmt: skip
        if novo:
            self.sessao.commit()  # o worker precisa enxergar o pedido
            self.fila.enfileirar(r.id)
            log.info("render na fila", render=r.id, projeto=codigo, comodo=comodo)
        return _info(r)

    def pedir_render_pavimento(
        self, codigo: str, pavimento: str, pedido: PedidoRenderPavimento
    ) -> InfoRender:
        """Põe na fila o modelo 3D do pavimento inteiro (casa com corte no teto)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        pav = next((p for p in c.projeto.pavimentos if p.id == pavimento), None)
        if pav is None:
            raise KeyError(f"pavimento '{pavimento}' não existe no projeto")
        if not pav.comodos:
            raise ValueError(f"pavimento '{pavimento}' não tem cômodos")
        fora = [v for v in pedido.vistas if v not in VISTAS_PAVIMENTO]
        if fora:
            raise ValueError(
                f"vista(s) {', '.join(fora)} não existem no pavimento "
                f"({', '.join(VISTAS_PAVIMENTO)})"
            )
        if self.fila is None:
            raise RuntimeError("fila de render não configurada")
        vistas = list(dict.fromkeys(pedido.vistas))
        r, novo = renders.pedir(
            self.sessao, codigo, pavimento, "base", pedido.qualidade,
            QUALIDADES[pedido.qualidade], vistas, escopo="pavimento",
        )  # fmt: skip
        if novo:
            self.sessao.commit()
            self.fila.enfileirar(r.id)
            log.info("render na fila", render=r.id, projeto=codigo, pavimento=pavimento)
        return _info(r)

    def estimativas(self, imagens: int = IMAGENS_POR_RENDER) -> dict[str, float]:
        """Segundos estimados por qualidade, pelo histórico desta máquina."""
        return {
            q: renders.estimar_s(self.sessao, *tamanho, imagens)
            for q, tamanho in QUALIDADES.items()
        }

    def cena_casa(self, codigo: str) -> Cena3D:
        """Os andares empilhados, cada um na cota do piso dele (versão atual)."""
        c, versao = repositorio.ler(self.sessao, codigo)
        carregado = ProjetoCarregado(
            pasta=Path(), projeto=c.projeto, dados_comodos=c.comodos, variacoes=c.variacoes
        )
        cena = montar_cena_casa(carregado)
        campos = ("prismas", "caixas", "malhas", "acoes", "materiais", "aviso", "andares")
        return Cena3D.model_validate({"versao": versao, **{k: cena[k] for k in campos}})

    def cena(self, codigo: str, comodo: str | None = None, pavimento: str | None = None) -> Cena3D:
        """Cena 3D ao vivo do cômodo (ou do pavimento inteiro), na versão atual. Cores
        padrão: a tela pinta a variação por cima."""
        c, versao = repositorio.ler(self.sessao, codigo)
        carregado = ProjetoCarregado(
            pasta=Path(), projeto=c.projeto, dados_comodos=c.comodos, variacoes=c.variacoes
        )
        if pavimento is not None:
            pav = next((p for p in c.projeto.pavimentos if p.id == pavimento), None)
            if pav is not None and not pav.comodos:  # andar novo, ainda sem cômodos: 3D vazio
                return Cena3D(versao=versao, prismas=[], caixas=[], materiais={})
            cena = montar_cena_pavimento(carregado, pavimento, vistas=())
        else:
            assert comodo is not None
            cena = montar_cena(carregado, comodo, vistas=())
        campos = ("prismas", "caixas", "malhas", "acoes", "materiais", "aviso")
        return Cena3D.model_validate({"versao": versao, **{k: cena[k] for k in campos}})

    def carregado(self, codigo: str) -> tuple[ProjetoCarregado, int]:
        c, versao = repositorio.ler(self.sessao, codigo)
        return ProjetoCarregado(
            pasta=Path(),
            projeto=c.projeto,
            dados_comodos=c.comodos,
            variacoes=c.variacoes,
            regras=tomllib.loads(c.regras_toml) if c.regras_toml else {},
            hash_entrada=c.hash,
        ), versao

    def tinta(self, codigo: str, pavimento: str, variacoes: dict[str, str]) -> Tinta:
        """Tinta do pavimento (versão atual, rascunho incluído) com as cores da variação
        escolhida em cada cômodo (os outros: cor padrão)."""
        carregado, versao = self.carregado(codigo)
        pav = next((p for p in carregado.projeto.pavimentos if p.id == pavimento), None)
        if pav is None:
            raise KeyError(f"pavimento '{pavimento}' não existe")
        r = calculo_tinta.calcular(pav, cores_das_variacoes(carregado, variacoes), carregado.regras)
        return Tinta(
            versao=versao,
            preliminar=bool(carregado.estimadas_pavimento(pavimento)),
            grupos=[
                GrupoTinta(
                    tinta=g.tinta,
                    cor=g.cor,
                    area_m2=g.area_m2,
                    litros=g.litros,
                    latas=[Lata(litros=t, quantidade=n) for t, n in g.latas.items()],
                )
                for g in r.grupos
            ],
            superficies=[
                SuperficieTinta(
                    comodo=s.comodo,
                    nome=s.nome,
                    tinta=s.tinta,
                    cor=s.cor,
                    area_m2=round(s.area_m2, 2),
                    litros=litros,
                )
                for s, litros in zip(r.superficies, r.litros_por_superficie, strict=True)
            ],
            parametros=asdict(r.parametros),
        )

    def acabamentos(self, codigo: str, pavimento: str) -> QuantidadesAcabamento:
        carregado, versao = self.carregado(codigo)
        pav = next((p for p in carregado.projeto.pavimentos if p.id == pavimento), None)
        if pav is None:
            raise KeyError(f"pavimento '{pavimento}' não existe")
        q = revestimentos.quantidades(pav, carregado.regras)
        return QuantidadesAcabamento(
            versao=versao,
            preliminar=bool(carregado.estimadas_pavimento(pavimento)),
            itens=q.itens,
            compras=q.compras,
        )

    def planejado_arquivo(self, codigo: str, comodo: str, id_: str, formato: str) -> bytes:
        """Desenho técnico (``pdf``/``dxf``) ou lista de corte (``xlsx``) do móvel planejado
        ou da bancada, os mesmos do ``interiores planejado gerar``, em memória."""
        carregado, _ = self.carregado(codigo)
        if formato == "xlsx":
            buffer = BytesIO()
            planilha_corte(carregado, comodo, id_).save(buffer)
            return buffer.getvalue()
        desenho = desenhar_movel(carregado, comodo, id_)
        if formato == "pdf":
            return pdf_em_bytes(desenho)
        texto = StringIO()
        desenho.doc.write(texto)
        return texto.getvalue().encode("utf-8")

    def tinta_xlsx(self, codigo: str, pavimento: str, variacoes: dict[str, str]) -> bytes:
        """A planilha de tinta (mesma do ``make tinta``), em memória, para baixar."""
        carregado, _ = self.carregado(codigo)
        buffer = BytesIO()
        planilha_tinta(carregado, pavimento, variacoes).save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _vistas(c: Conteudo, comodo: str) -> list[Vista]:
        carregado = ProjetoCarregado(
            pasta=Path(), projeto=c.projeto, dados_comodos=c.comodos, variacoes=c.variacoes
        )
        return [Vista(**v) for v in vistas_do_comodo(carregado, comodo)]

    def vistas(self, codigo: str, comodo: str) -> list[Vista]:
        """Câmeras que fazem sentido no cômodo (porta, cama, cantos...)."""
        c, _ = repositorio.ler(self.sessao, codigo)
        if c.projeto.pavimento_do_comodo(comodo) is None:
            raise KeyError(f"cômodo '{comodo}' não existe no projeto")
        return self._vistas(c, comodo)

    def elevacoes(self, codigo: str, comodo: str) -> list[ElevacaoTela]:
        """As paredes do cômodo vistas de frente (versão atual, rascunho incluído)."""
        carregado, _ = self.carregado(codigo)
        return elevacoes(carregado, comodo)

    def renders(
        self, codigo: str, comodo: str | None, pavimento: str | None = None
    ) -> list[InfoRender]:
        self._id(codigo)
        return [_info(r) for r in renders.listar(self.sessao, codigo, comodo, pavimento)]

    def render(self, id_: int) -> InfoRender:
        return _info(renders.obter(self.sessao, id_))

    def cancelar_render(self, id_: int) -> InfoRender:
        """Cancela o render na fila (nem começa) ou rodando (o worker para o Blender)."""
        r = renders.obter(self.sessao, id_)
        renders.cancelar(self.sessao, r)
        log.info("render cancelado", render=id_)
        return _info(r)

    def apagar_renders_comodo(self, codigo: str, comodo: str) -> RendersApagados:
        """Apaga todos os renders do cômodo (todas as variações); os que estão na fila
        ou rodando ficam."""
        self._id(codigo)
        apagados = em_andamento = 0
        for r in renders.do_comodo(self.sessao, codigo, comodo):
            if r.status in renders.ATIVOS:
                em_andamento += 1
                continue
            self.apagar_render(r.id)
            apagados += 1
        return RendersApagados(apagados=apagados, em_andamento=em_andamento)

    def apagar_render(self, id_: int) -> None:
        """Tira o render da lista e apaga do disco os arquivos que só ele mostrava.

        Renders da mesma variação dividem a pasta: o que outro render pronto ainda
        mostra fica. Sem nenhum render na pasta, saem também os arquivos de cache
        (``render.json``, ``cena.json``) e a pasta, se ficar vazia.
        """
        r = renders.obter(self.sessao, id_)
        livres = renders.apagar(self.sessao, r)
        if r.pasta is None:
            return
        pasta = Path(r.pasta)
        nomes = list(livres)
        if not renders.pasta_em_uso(self.sessao, r.pasta):
            nomes += ["render.json", "cena.json"]
        for nome in nomes:
            if Path(nome).name != nome:  # só arquivos da própria pasta
                continue
            (pasta / nome).unlink(missing_ok=True)
        if pasta.is_dir() and not any(pasta.iterdir()):
            pasta.rmdir()
        log.info("render apagado", render=id_, arquivos=nomes)

    def imagem_render(self, id_: int, nome: str) -> Path:
        """Arquivo de imagem de um render pronto (só os nomes conhecidos)."""
        r = renders.obter(self.sessao, id_)
        validos = [n for n in (r.arquivos or []) if n.endswith(".png")]
        if nome not in validos or r.status != "pronto" or r.pasta is None:
            raise KeyError(f"imagem '{nome}' não existe no render {id_}")
        arq = Path(r.pasta) / nome
        if not arq.is_file():
            raise KeyError(f"imagem '{nome}' do render {id_} não está mais em disco")
        return arq

    def modelo_render(self, id_: int) -> Path:
        """O .glb (modelo 3D do cômodo ou do pavimento) de um render pronto, para o visor."""
        r = renders.obter(self.sessao, id_)
        nome = _modelo(r)
        if nome is None or r.pasta is None:
            raise KeyError(f"o render {id_} não tem modelo 3D pronto")
        arq = Path(r.pasta) / nome
        if not arq.is_file():
            raise KeyError(f"o modelo 3D do render {id_} não está mais em disco")
        return arq

    # ------------------------------------------------------------ projeto inteiro

    def voltar(
        self, codigo: str, versao: int, tipo: volta.Tipo, para: int | None = None
    ) -> ResultadoEdicao:
        """Desfaz, refaz ou volta para a versão ``para`` gravando o conteúdo dela como
        versão nova (nada é apagado). O código do projeto atual é mantido.

        Com rascunho aberto, desfazer/refazer andam um passo no rascunho (o passo
        desfeito fica para o refazer até a próxima edição); voltar para uma versão do
        histórico pede para salvar ou descartar antes.
        """
        atual, na_base = repositorio.ler(self.sessao, codigo)
        if versao != na_base:
            raise repositorio.ConflitoDeVersaoError(codigo, versao, na_base)
        aberto = rascunho.estado(self.sessao, codigo)
        if aberto is not None:
            if tipo == "reverter":
                raise ValueError(
                    "há mudanças não salvas: salve ou descarte o rascunho antes de voltar "
                    "para uma versão do histórico"
                )
            if tipo == "desfazer" and aberto.passos > 0:
                return self._passo(
                    codigo, atual, rascunho.desfazer_passo(self.sessao, codigo, versao)
                )
            if tipo == "refazer":
                if not aberto.refazer:
                    raise ValueError("nada para refazer")
                return self._passo(
                    codigo, atual, rascunho.refazer_passo(self.sessao, codigo, versao)
                )
            rascunho.descartar(self.sessao, codigo, versao)  # rascunho vazio: fecha e segue
        if tipo == "reverter":
            if para is None or para == na_base:
                raise ValueError("escolha uma versão diferente da atual para voltar")
        else:
            ops = repositorio.operacoes(self.sessao, codigo)
            alvo = volta.alvo_desfazer if tipo == "desfazer" else volta.alvo_refazer
            para = alvo(ops, na_base)
            if para is None:
                raise ValueError(f"nada para {tipo}")
        antigo = repositorio.snapshot(self.sessao, codigo, para)
        projeto = antigo.projeto.model_copy(update={"projeto": codigo})  # sobrevive a renomear
        novo = Conteudo(projeto, antigo.comodos, antigo.variacoes, antigo.regras_toml)
        if novo.hash == atual.hash:
            raise ValueError(f"a versão {para} é igual à atual: nada para {tipo}")
        nova_versao = self._gravar(novo, volta.operacao(tipo, para), versao, em_rascunho=False)
        hist = self.historico(codigo, versao)
        probs = sorted(
            validar(novo.projeto, novo.comodos), key=lambda p: ORDEM_SEVERIDADE[p.severidade]
        )
        return ResultadoEdicao(
            versao=nova_versao,
            alteracoes=[Mudanca(caminho=h.caminho, antes=h.antes, depois=h.depois) for h in hist],
            novos=[],
            problemas=probs,
        )

    def _passo(self, codigo: str, antes: Conteudo, nova_versao: int) -> ResultadoEdicao:
        """Resultado de andar um passo no rascunho (o que mudou e os problemas)."""
        depois, _ = repositorio.ler(self.sessao, codigo)
        mudancas = list(diferencas(antes.como_dict(), depois.como_dict()))
        probs = sorted(
            validar(depois.projeto, depois.comodos), key=lambda p: ORDEM_SEVERIDADE[p.severidade]
        )
        log.info("passo de rascunho", projeto=codigo, versao=nova_versao)
        return ResultadoEdicao(
            versao=nova_versao, alteracoes=_mudancas(mudancas), novos=[], problemas=probs
        )

    def salvar_rascunho(self, codigo: str, versao: int) -> ResultadoEdicao:
        """Fecha o rascunho (cada passo vira uma versão) e exporta ``projetos/<codigo>``."""
        atual, _ = repositorio.ler(self.sessao, codigo)
        nova = rascunho.salvar(self.sessao, codigo, versao)
        if self.config.exportar:
            arquivos.exportar(self.sessao, codigo, self.config.pasta_projetos / codigo)
        log.info("rascunho salvo", projeto=codigo, versao=nova)
        return self._passo(codigo, atual, nova)

    def descartar_rascunho(self, codigo: str, versao: int) -> ResultadoEdicao:
        """Volta para a versão salva e apaga os passos do rascunho."""
        atual, _ = repositorio.ler(self.sessao, codigo)
        nova = rascunho.descartar(self.sessao, codigo, versao)
        log.info("rascunho descartado", projeto=codigo, versao=nova)
        return self._passo(codigo, atual, nova)

    def renomear(self, codigo: str, versao: int, novo: str) -> ResultadoEdicao:
        """Troca o código; a pasta ``projetos/<codigo>`` (com as referências) vai junto."""
        if rascunho.estado(self.sessao, codigo) is not None:
            raise ValueError(
                "há mudanças não salvas: salve ou descarte o rascunho antes de renomear"
            )
        atual, na_base = repositorio.ler(self.sessao, codigo)
        if versao != na_base:
            raise repositorio.ConflitoDeVersaoError(codigo, versao, na_base)
        ed = renomear_projeto(atual.projeto, novo)
        conteudo = Conteudo(ed.projeto, atual.comodos, atual.variacoes, atual.regras_toml)
        alteracoes = repositorio.do_projeto(ed.alteracoes)
        gravado = repositorio.renomear(self.sessao, codigo, conteudo, versao, alteracoes)
        velha, nova = self.config.pasta_projetos / codigo, self.config.pasta_projetos / novo
        if self.config.exportar:
            if velha.is_dir() and not nova.exists():
                velha.rename(nova)
            arquivos.exportar(self.sessao, novo, nova)
        log.info("projeto renomeado", de=codigo, para=novo, versao=gravado.versao)
        return ResultadoEdicao(
            versao=gravado.versao, alteracoes=_mudancas(alteracoes), novos=ed.novos,
            problemas=ed.problemas,
        )  # fmt: skip

    def apagar(self, codigo: str, versao: int, confirmar: str) -> str | None:
        """Apaga do banco. A pasta não é apagada: vai para ``projetos/_apagados/``
        (pode ter fotos e croquis que não estão no banco). Devolve o novo caminho."""
        if confirmar != codigo:
            raise ValueError(f"para apagar, confirme repetindo o código: confirmar={codigo}")
        repositorio.apagar(self.sessao, codigo, versao)
        pasta = self.config.pasta_projetos / codigo
        destino = None
        if pasta.is_dir():
            carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
            destino = self.config.pasta_projetos / "_apagados" / f"{codigo}-{carimbo}"
            destino.parent.mkdir(parents=True, exist_ok=True)
            pasta.rename(destino)
        log.info("projeto apagado", projeto=codigo, pasta_movida_para=str(destino))
        return str(destino) if destino else None


def _resumo_modelo_abertura(m: t.ModeloAbertura) -> ModeloAberturaResumo:
    lugar = {"id": "x", "parede": "x", "distancia_inicio": {"valor": 0, "origem": "projeto"}}
    if m.tipo == "porta":
        a: Porta | Janela = Porta.model_validate(
            {**m.dados, **lugar, "de": "a", "para": "b", "abre_para": "b"}
        )
    else:
        a = Janela.model_validate({**m.dados, **lugar})
    partes: list[str] = []
    if isinstance(a, Porta):
        partes.append(FOLHAS_PORTA.get(a.folha, a.folha))
        if a.estilo and a.estilo != "lisa":
            partes.append(a.estilo)
    else:
        partes.append(ABERTURAS_JANELA.get(a.abertura or "correr", a.abertura or "correr"))
        if a.folhas:
            partes.append(f"{a.folhas} folhas")
        if a.veneziana:
            partes.append("com veneziana")
    if a.guarnicao:
        partes.append(f"guarnição {a.guarnicao.valor} mm")
    return ModeloAberturaResumo(
        codigo=m.codigo,
        nome=m.nome,
        tipo=a.tipo,
        largura=a.largura.valor,
        altura=a.altura.valor,
        peitoril=a.peitoril.valor if isinstance(a, Janela) else None,
        folha=a.folha if isinstance(a, Porta) else None,
        descricao=" · ".join(partes),
        # a posição postiça (distancia_inicio) não conta
        estimadas=len(medidas_estimadas(a)),
    )


def slug_modelo(nome: str) -> str:
    """Código do modelo pelo nome: minúsculas, sem acento, hífens."""
    import unicodedata

    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or "modelo")[:60]


def _resumo_modelo(m: t.ModeloProprio) -> ModeloProprioResumo:
    movel = Movel.model_validate({**m.dados, "id": "x", "centro": [0, 0]})
    return ModeloProprioResumo(
        codigo=m.codigo,
        nome=m.nome,
        tipo=m.tipo,
        largura=movel.largura.valor,
        profundidade=movel.profundidade.valor,
        altura=movel.altura.valor,
        planejado=movel.construcao is not None,
        estimadas=len(medidas_estimadas(movel)),
    )
