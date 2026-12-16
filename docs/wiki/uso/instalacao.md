<!--
title: Instalação
description: Preparar o ambiente
published: true
date: 2026-11-18T00:00:00.000Z
tags: uso
editor: markdown
dateCreated: 2026-11-18T00:00:00.000Z
-->

# Instalação

## ⚠️ Primeiro: instale o `uv` (obrigatório)

> **Sem o [uv](https://docs.astral.sh/uv/) o projeto não funciona.** Ele instala o Python
> 3.12 e as bibliotecas, roda a CLI, os testes, o `make` e os hooks de commit
> (`uv run ...`). Dependências novas entram com `uv add`, nunca com `pip`.
{.is-warning}

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # Linux/macOS, sem sudo (~/.local/bin)
uv --version                                     # num terminal novo
```

Se der `uv: comando não encontrado`, ponha `export PATH="$HOME/.local/bin:$PATH"` no
`~/.bashrc` e abra outro terminal.

## Depois

Também são necessários Docker e Docker Compose.

```bash
git clone https://github.com/Yuki-Hub98/interiores.git
cd interiores
cp .env.example .env
make setup             # dependências, pre-commit, exclui .relatorios/ e .mrs/ do git
make blender-imagem    # Blender 4.5 LTS no Docker (~2 GB), só para o render 3D
make wiki              # esta documentação em http://localhost:3000
```

Depois do primeiro `make dev`, crie a sua conta de admin: `uv run interiores conta admin seu-login`.

Sem Docker funcionam: validação, desenhos (CAD), móveis, planejados e planilhas. O Docker
é necessário para o render (a menos que o Blender esteja instalado: defina
`INTERIORES_BLENDER=/caminho/do/blender`) e para a infraestrutura (`make up`: Postgres,
Redis, MinIO e a wiki).

## Variáveis de ambiente (`.env`)

| Variável | Para quê |
|---|---|
| `POSTGRES_*`, `REDIS_PORT`, `MINIO_*` | infraestrutura da futura API |
| `WIKI_PORT` | porta da wiki (padrão 3000) |
| `INTERIORES_BLENDER` | executável do Blender local (opcional) |
| `INTERIORES_BLENDER_IMAGEM` | imagem Docker do Blender (padrão `interiores-blender:4.5.16`) |
| `ANTHROPIC_API_KEY` | liga a análise de foto de referência por IA (API da Claude: serviço externo, custa por foto, ~US$ 0,03–0,06); sem ela, só a paleta |
| `INTERIORES_IA_MODELO` | modelo da IA de visão (padrão `claude-opus-5-5`) |
