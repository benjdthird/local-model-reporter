#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR="${MODEL_DIR:-./models/nemotron-bolt}"
PORT="${PORT:-8080}"
DOWNLOAD=0
WITH_DRAFTER=0

for arg in "$@"; do
  case "$arg" in
    --download) DOWNLOAD=1 ;;
    --with-drafter) WITH_DRAFTER=1 ;;
  esac
done

mkdir -p "$MODEL_DIR"
MODEL_FILE="$MODEL_DIR/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
MMPROJ_FILE="$MODEL_DIR/mmproj-NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
DRAFTER_FILE="$MODEL_DIR/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr.gguf"

if [[ "$DOWNLOAD" -eq 1 ]]; then
  hf download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF \
    NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf \
    --local-dir "$MODEL_DIR"

  if [[ "$WITH_DRAFTER" -eq 1 ]]; then
    hf download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF \
      mmproj-NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf \
      --local-dir "$MODEL_DIR"
    hf download nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr-GGUF \
      NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr.gguf \
      --local-dir "$MODEL_DIR"
  fi
fi

ARGS=(
  --model "$MODEL_FILE"
  --alias "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB"
  --host 127.0.0.1
  --port "$PORT"
  --batch-size 2048
  --ubatch-size 512
  --parallel 1
  -ngl 999
  --cache-type-k q8_0
  --cache-type-v q8_0
  --temp 1.0
  --top-p 0.95
  --flash-attn on
  --jinja
)

if [[ "$WITH_DRAFTER" -eq 1 && -f "$DRAFTER_FILE" ]]; then
  ARGS+=(--ctx-size 98304 --spec-type draft-dflash --spec-draft-n-max 6 --spec-draft-model "$DRAFTER_FILE" --spec-draft-ngl 999)
  [[ -f "$MMPROJ_FILE" ]] && ARGS+=(--mmproj "$MMPROJ_FILE")
else
  ARGS+=(--ctx-size 24576)
fi

exec llama-server "${ARGS[@]}"
