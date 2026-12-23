#!/bin/bash
# Blender for the toy studio: from the cache, else from its makers.
set -e
V=${BLENDER:-4.5.3}
if [ ! -s ~/blender.tar.xz ]; then
  curl -fsSL --retry 3 -o ~/blender.tar.xz "https://download.blender.org/release/Blender${V%.*}/blender-${V}-linux-x64.tar.xz"
fi
mkdir -p ~/blender && tar -xf ~/blender.tar.xz -C ~/blender --strip-components=1
sudo apt-get update -qq || true
sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libegl1 libgl1 ffmpeg >/dev/null || true
~/blender/blender --version | head -1
