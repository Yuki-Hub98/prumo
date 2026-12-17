#!/bin/sh
# Blender headless do site oficial, com o sha256 conferido, e as bibliotecas que ele pede mesmo
# sem tela (X11/GL são carregadas na inicialização). Uso: instalar-blender.sh <série> <versão>
set -eu
serie="$1"
versao="$2"
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl xz-utils \
  libx11-6 libxext6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 \
  libsm6 libice6 libgl1 libegl1 libglu1-mesa
rm -rf /var/lib/apt/lists/*

base="https://download.blender.org/release/Blender${serie}"
arquivo="blender-${versao}-linux-x64.tar.xz"
cd /tmp
curl -fsSLO "${base}/${arquivo}"
curl -fsSL "${base}/blender-${versao}.sha256" | grep " ${arquivo}\$" | sha256sum -c -
tar -xJf "${arquivo}" -C /opt
rm "${arquivo}"
ln -s "/opt/blender-${versao}-linux-x64/blender" /usr/local/bin/blender
