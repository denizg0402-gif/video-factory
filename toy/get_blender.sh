#!/bin/bash
# Blender for the toy studio: from the cache, else from its makers. Every step has a time limit: a slow mirror must not cost the film.
set -e
V=${BLENDER:-4.5.3}
if [ ! -s ~/blender.tar.xz ]; then
  curl -fsSL --retry 4 --retry-all-errors --connect-timeout 20 --max-time 500 -o ~/blender.part "https://download.blender.org/release/Blender${V%.*}/blender-${V}-linux-x64.tar.xz"
  mv ~/blender.part ~/blender.tar.xz
fi
gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC -o ~/between.so "$(dirname "$0")/between.c" -lm || echo "no helper for the pictures between"
mkdir -p ~/blender && tar -xf ~/blender.tar.xz -C ~/blender --strip-components=1
if ~/blender/blender --version >/dev/null 2>&1; then ~/blender/blender --version | head -1; exit 0; fi   # everything it needs is there already
for i in 1 2 3; do
  timeout 100 sudo apt-get update -qq -o Acquire::Retries=2 -o Acquire::http::Timeout=20 || true
  timeout 200 sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libegl1 libgl1 >/dev/null || true
  if ~/blender/blender --version >/dev/null 2>&1; then break; fi
  sleep 10
done
~/blender/blender --version | head -1
