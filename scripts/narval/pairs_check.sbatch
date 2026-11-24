#!/bin/bash
# CodeAutopsy rename pairs: run each pair's covering tests on the renamed repository
# (rg5.data.pairs check). One task per repo with rename pairs:
#   P=study/pairs_pool.jsonl; N=$(python -c "import json;print(len({r['repo'] for r in map(json.loads,open('$P')) if r['edit']=='rename'}))")
#   sbatch --array=0-$((N-1))%100 --export=ALL,PAIRS=$P scripts/narval/pairs_check.sbatch
# then: python -m rg5.data.pairs collect --pairs $P --out study/pairs_pool_checked.jsonl
#SBATCH --job-name=rg5-pairs-check
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -uo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY all_proxy ALL_PROXY
python -m rg5.data.pairs check --root "$RG5_WORK/study" --pairs "$PAIRS" --index "$SLURM_ARRAY_TASK_ID"
