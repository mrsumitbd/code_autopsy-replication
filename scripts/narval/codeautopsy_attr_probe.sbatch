#!/bin/bash
# CodeAutopsy learnability check, step 2 (GPU): residual stream before every labelled
# attribute name in the pool generations (rg5.rq1.attrprobe capture), then the linear probe
# with repository-grouped folds and a shuffled-label control (attrprobe probe). One task
# per model. Run after codeautopsy_attr_label.sbatch.
#   sbatch scripts/narval/codeautopsy_attr_probe.sbatch
#SBATCH --job-name=rg5-codeautopsy-attrprobe
#SBATCH --array=0-4
#SBATCH --gpus-per-node=a100:1
#SBATCH --cpus-per-task=6
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
MODELS=(qwen25-coder-7b deepseek-coder-6.7b codellama-7b starcoder2-7b llama31-8b)
MODEL="${MODEL:-${MODELS[$SLURM_ARRAY_TASK_ID]}}"
OUT="$RG5_WORK/pool/attrprobe"
python -m rg5.rq1.attrprobe capture --model "$MODEL" --labels "$OUT/labels.jsonl" \
    --gens "$RG5_WORK/pool/generations" --out "$OUT"
python -m rg5.rq1.attrprobe probe --model "$MODEL" --out "$OUT"
