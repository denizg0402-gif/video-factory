#!/bin/bash
# ffmpeg and ffprobe for the machines that make or check a video: there already, else the package mirror (two tries), else the
# ready-made build that yt-dlp publishes on GitHub (other servers, so one broken mirror never costs a day).
both() { command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null && ffmpeg -hide_banner -filters 2>/dev/null | grep -q " subtitles "; }
for i in 1 2; do
  both && break
  [ -n "$NO_MIRROR" ] && break       # (the self test takes the second way, so we know that it works)
  timeout 200 sudo apt-get update -qq -o Acquire::Retries=3 -o Acquire::http::Timeout=30 || true
  timeout 300 sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1 || { echo "package mirror: try $i failed"; sleep 10; }
done
if ! both; then
  D=$(mktemp -d)
  timeout 400 curl -fsSL --retry 3 -o "$D/f.tar.xz" https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz \
    && tar xJf "$D/f.tar.xz" -C "$D" && sudo cp "$D"/ffmpeg-*/bin/ffmpeg "$D"/ffmpeg-*/bin/ffprobe /usr/local/bin/ && hash -r
  rm -rf "$D"
fi
both && { ffmpeg -version | head -1; exit 0; }
echo "::error title=No ffmpeg::neither the package mirror nor GitHub delivered it"; exit 1
