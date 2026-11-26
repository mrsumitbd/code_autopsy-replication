#!/bin/bash
# CodeAutopsy relabel, step 2 (CPU): carry the captured attribute states over to the new
# generation labels (attrprobe realign), then rerun the learnability probe. One task per model.
#   sbatch --dependency=afterok:<relabel job> scripts/narval/codeautopsy_realign.sbatch
#SBATCH --job-name=rg5-codeautopsy-realign
#SBATCH --array=0-4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
MODELS=(qwen25-coder-7b deepseek-coder-6.7b codellama-7b starcoder2-7b llama31-8b)
MODEL="${MODEL:-${MODELS[$SLURM_ARRAY_TASK_ID]}}"
OLD="$RG5_WORK/pool/attrprobe"
NEW="$RG5_WORK/pool/attrprobe_v2"
python -m rg5.rq1.attrprobe realign --model "$MODEL" --old-labels "$OLD/labels.jsonl" \
    --labels "$NEW/labels.jsonl" --old-dir "$OLD" --out "$NEW"
python -m rg5.rq1.attrprobe probe --model "$MODEL" --out "$NEW"
