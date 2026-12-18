#!/usr/bin/env bash
# Downloads the Italian Piper voices (~170 MB) used when PEPPER_TTS_ENGINE=piper.
set -euo pipefail
cd "$(dirname "$0")"
base=https://huggingface.co/rhasspy/piper-voices/resolve/main/it/it_IT
for v in serena/high/it_IT-serena-high paola/medium/it_IT-paola-medium; do
  for ext in onnx onnx.json; do
    f="$(basename "$v").$ext"
    [ -f "$f" ] || curl -fL -o "$f" "$base/$v.$ext"
  done
done
ls -lh
