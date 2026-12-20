#!/usr/bin/env bash
set -euo pipefail
LLAMA_SERVER="${LLAMA_SERVER:-llama-server}"
MODEL_DIR="${MODEL_DIR:-$HOME/models}"
PORT="${ADIM_LLM_PORT:-7350}"
MODEL="${MODEL_FILE:-Qwen3.8-27B-UD-Q4_K_M.gguf}"
MMPROJ="${MMPROJ_FILE:-mmproj-F16.gguf}"
MTP="${MTP_FILE:-mtp-Qwen3.8-27B-Q4_0.gguf}"

ARGS=(-m "$MODEL_DIR/$MODEL" --mmproj "$MODEL_DIR/$MMPROJ"
      --host 127.0.0.1 --port "$PORT"
      -c 16384 -np 2 -ngl 999 --jinja --reasoning-format deepseek --metrics)
if [[ -f "$MODEL_DIR/$MTP" ]]; then
  ARGS+=(--spec-type draft-mtp -md "$MODEL_DIR/$MTP")
fi
exec "$LLAMA_SERVER" "${ARGS[@]}" "$@"
