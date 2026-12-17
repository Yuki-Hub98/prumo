# API e worker do deploy (deploy/docker-compose.yml). Alvos: api | worker.
FROM python:3.12.16-slim-bookworm AS pacotes
RUN pip install --no-cache-dir uv==0.13.9
ENV UV_PROJECT_ENVIRONMENT=/app UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /fonte
COPY pyproject.toml uv.lock README.md ./
COPY packages packages
COPY services services
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12.16-slim-bookworm AS base
# as pastas nascem com o dono certo: o volume novo copia isso
RUN useradd --uid 1000 --create-home prumo \
 && mkdir -p /dados/projetos /dados/out && chown -R prumo:prumo /dados
ENV PATH=/app/bin:$PATH PYTHONUNBUFFERED=1 INTERIORES_PROJETOS=projetos INTERIORES_SAIDA=/dados/out
WORKDIR /dados

FROM base AS worker
ARG BLENDER_SERIE=4.5
ARG BLENDER_VERSION=4.5.16
COPY docker/instalar-blender.sh /tmp/
RUN sh /tmp/instalar-blender.sh "${BLENDER_SERIE}" "${BLENDER_VERSION}"
# saída linha a linha: sem isso o Blender junta tudo em blocos e o progresso da tela pula
RUN printf '#!/bin/sh\nexec stdbuf -oL /usr/local/bin/blender "$@"\n' > /usr/local/bin/blender-prumo \
 && chmod +x /usr/local/bin/blender-prumo
ENV INTERIORES_BLENDER=/usr/local/bin/blender-prumo
COPY --from=pacotes /app /app
USER prumo
CMD ["interiores-worker"]

FROM base AS api
COPY --from=pacotes /app /app
USER prumo
ENV API_HOST=0.0.0.0 API_PORT=8010
CMD ["interiores-api"]
