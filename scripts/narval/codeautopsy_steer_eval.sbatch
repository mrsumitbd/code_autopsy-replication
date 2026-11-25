#!/bin/bash
# Evaluate every arm of the steering demo (codeautopsy_steer_demo.sbatch) against the
# pairs' covering tests, one task per repository; rows go to $RG5_WORK/pool/demo_evals.
#   T=study/demo_pairs_test.jsonl; N=$(python -c "import json;print(len({json.loads(l)['repo'] for l in open('$T')}))")
#   sbatch --array=0-$((N-1))%100 scripts/narval/codeautopsy_steer_eval.sbatch
# then: python -m rg5.study.evaluate collect --root $RG5_WORK/study --eval-dir $RG5_WORK/pool/demo_evals \
#           --targets study/demo_pairs_test.jsonl --gens $RG5_WORK/pool/demo/*/ --out $RG5_WORK/pool/demo_evals.jsonl
#SBATCH --job-name=rg5-codeautopsy-steer-eval
#SBATCH --cpus-per-task=2
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -uo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY all_proxy ALL_PROXY
python -m rg5.study.evaluate run --root "$RG5_WORK/study" --eval-dir "$RG5_WORK/pool/demo_evals" \
    --targets study/demo_pairs_test.jsonl --gens "$RG5_WORK"/pool/demo/*/ --index "$SLURM_ARRAY_TASK_ID"
