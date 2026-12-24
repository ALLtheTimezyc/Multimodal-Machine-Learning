#!/usr/bin/env bash
# Run the language server and the application in two separate terminals.
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="${LUMEN_GPU:-${CUDA_VISIBLE_DEVICES-0}}"
if [[ -z $CUDA_VISIBLE_DEVICES || $CUDA_VISIBLE_DEVICES == *,* || $CUDA_VISIBLE_DEVICES == -1 ]]; then
    echo '请在调度器分配的可见设备中指定单张 H100。' >&2
    exit 2
fi
export LUMEN_DEVICE=cuda LUMEN_PROFILE=pro
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
export LUMEN_MODELS="${LUMEN_MODELS:-$PWD/data/models}"
export LUMEN_VLM_DIR="${LUMEN_VLM_DIR:-$LUMEN_MODELS/Qwen/Qwen2.5-VL-7B-Instruct}"
export LUMEN_LLM_MODEL=Qwen3-32B-AWQ
export LUMEN_AI_CLASSIFY="${LUMEN_AI_CLASSIFY:-1}" LUMEN_RERANK="${LUMEN_RERANK:-1}"
port="${LUMEN_TEXT_PORT:-18766}"
export LUMEN_LLM_URL="http://127.0.0.1:$port/v1"
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy
cmd="${1:-help}"
if [ "$#" -gt 0 ]; then shift; fi
case "$cmd" in
    llm)
        model="$LUMEN_MODELS/Qwen/$LUMEN_LLM_MODEL"
        test -s "$model/config.json" || { echo "缺少 $model" >&2; exit 1; }
        VLLM_PY="${VLLM_PY:-$PWD/data/runtime/vllm-env/bin/python}"
        test -x "$VLLM_PY" || { echo '请先安装 vLLM 独立环境或指定 VLLM_PY。' >&2; exit 1; }
        export VLLM_USE_V1=0
        exec "$VLLM_PY" -m vllm.entrypoints.openai.api_server \
          --model "$model" --served-model-name "$LUMEN_LLM_MODEL" \
          --host 127.0.0.1 --port "$port" --tensor-parallel-size 1 \
          --dtype half --quantization awq_marlin --enforce-eager \
          --max-model-len 16384 --max-num-seqs 4 \
          --gpu-memory-utilization "${LUMEN_VLLM_FRACTION:-0.37}" \
          --disable-log-requests --disable-frontend-multiprocessing "$@"
        ;;
    web|benchmark|ask|organize_papers|add_paper)
        python - <<'PY'
import os, requests
from pathlib import Path
if not (Path(os.environ["LUMEN_VLM_DIR"]) / "config.json").is_file():
    raise SystemExit("缺少视觉模型，请先运行 python scripts/prepare_qwen.py")
with requests.Session() as s:
    s.trust_env=False
    try:
        r=s.get(os.environ["LUMEN_LLM_URL"] + "/models",timeout=8,allow_redirects=False)
        r.raise_for_status()
        names={x["id"] for x in r.json()["data"]}
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise SystemExit("请先启动本机 vLLM，等待 /v1/models 就绪。") from exc
    if os.environ["LUMEN_LLM_MODEL"] not in names:
        raise SystemExit("本机模型名称与 Qwen3-32B-AWQ 不一致。")
PY
        if [[ "$cmd" == web ]]; then
            exec python main.py serve --profile pro --port "${LUMEN_WEB_PORT:-18765}" "$@"
        fi
        exec python main.py "$cmd" --profile pro "$@"
        ;;
    *) echo 'bash scripts/h100.sh {llm|web|benchmark|ask|organize_papers|add_paper} ...' >&2; exit 2 ;;
esac
