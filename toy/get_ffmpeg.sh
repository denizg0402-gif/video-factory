#!/bin/bash
# ffmpeg for a drawing machine: there already, from the package mirror, or the ready-made program from PyPI (slow mirrors must not cost the film)
command -v ffmpeg >/dev/null && { ffmpeg -version | head -1; exit 0; }
for i in 1 2; do
  timeout 100 sudo apt-get update -qq -o Acquire::Retries=2 -o Acquire::http::Timeout=20 || true
  timeout 240 sudo apt-get install -y -qq --no-install-recommends ffmpeg >/dev/null 2>&1 && break
  sleep 5
done
if ! command -v ffmpeg >/dev/null; then
  timeout 200 pip install -q imageio-ffmpeg && F=$(python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())") && sudo ln -sf "$F" /usr/local/bin/ffmpeg
fi
ffmpeg -version | head -1
