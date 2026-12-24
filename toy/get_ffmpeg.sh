#!/bin/bash
# ffmpeg for a drawing machine: there already, else the ready-made program from PyPI (seconds), else the package mirror (which was
# often slow in December 2026: two of twenty machines lost five minutes to it)
good() { command -v ffmpeg >/dev/null && ffmpeg -hide_banner -filters 2>/dev/null | grep -q " subtitles " && ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264rgb; }
if ! good; then
  timeout 150 pip install -q imageio-ffmpeg >/dev/null 2>&1 && F=$(python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())") && sudo ln -sf "$F" /usr/local/bin/ffmpeg && hash -r
fi
for i in 1 2; do
  good && break
  sudo rm -f /usr/local/bin/ffmpeg; hash -r
  timeout 100 sudo apt-get update -qq -o Acquire::Retries=2 -o Acquire::http::Timeout=20 || true
  timeout 240 sudo apt-get install -y -qq --no-install-recommends ffmpeg >/dev/null 2>&1 || sleep 5
done
good && { echo "ffmpeg: $(command -v ffmpeg) $(ffmpeg -version | head -1)"; exit 0; }
echo "no usable ffmpeg"; exit 1
