# Blender LTS headless para os renders (CLAUDE.md §10). Versões fixadas por ARG.
# Uso: make blender-imagem  ·  o orquestrador roda: docker run --rm interiores-blender:<versão> ...
ARG DEBIAN_TAG=bookworm-20251117-slim
FROM debian:${DEBIAN_TAG}

ARG BLENDER_SERIE=4.5
ARG BLENDER_VERSION=4.5.16

COPY docker/instalar-blender.sh /tmp/
RUN sh /tmp/instalar-blender.sh "${BLENDER_SERIE}" "${BLENDER_VERSION}"

ENV HOME=/tmp
WORKDIR /trabalho
ENTRYPOINT ["blender", "--background", "--factory-startup"]
