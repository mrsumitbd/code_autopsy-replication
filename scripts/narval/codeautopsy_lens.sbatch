#!/bin/bash
# CodeAutopsy tuned lenses: the RQ2a recipe (rg5.rq2.lens train, all train repos, 4,000
# steps, 200 validation windows) without the repositories dropped in the licence review,
# so every released lens is trained on released code only. One task per model.
#   sbatch scripts/narval/codeautopsy_lens.sbatch
#SBATCH --job-name=rg5-codeautopsy-lens
#SBATCH --array=0-4
#SBATCH --gpus-per-node=a100:1
#SBATCH --cpus-per-task=6
#SBATCH --mem=64G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
MODELS=(qwen25-coder-7b deepseek-coder-6.7b codellama-7b starcoder2-7b llama31-8b)
MODEL="${MODEL:-${MODELS[$SLURM_ARRAY_TASK_ID]}}"
python -m rg5.rq2.lens train --model "$MODEL" --src "$RG5_WORK/study/src" \
    --out "${OUT:-$RG5_WORK/release_lens}" --steps 4000 --val-windows 200 --train-repos 2000 \
    --exclude study/noassertion_review.csv
