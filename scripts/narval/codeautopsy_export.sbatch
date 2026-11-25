#!/bin/bash
# CodeAutopsy release: collect the pair evaluations, then export every split to a Hugging
# Face dataset folder (rg5.data.export). Run after the pool/pair evaluations finish.
#   sbatch scripts/narval/codeautopsy_export.sbatch
#SBATCH --job-name=rg5-codeautopsy-export
#SBATCH --cpus-per-task=4
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
W=$RG5_WORK
OUT=${OUT:-$W/release/codeautopsy}
mkdir -p $W/pool/evals
python -m rg5.study.evaluate collect --root $W/study --targets study/targets_pool.jsonl \
    --gens $W/pool/generations --out $W/pool/evals/pool.jsonl
for s in pool test dev; do
    python -m rg5.study.evaluate collect --root $W/study --targets study/pairs_${s}_checked.jsonl \
        --gens $W/pool/generations --out $W/pool/evals/pairs_${s}.jsonl
done
rm -rf "$OUT"
python -m rg5.data.export --repos study/repos.csv --pilot pilot/repos.csv \
    --licence study/noassertion_review.csv \
    --targets study/targets_pool.jsonl --targets study/targets_test_release.jsonl \
    --targets study/targets_dev_release.jsonl \
    --pairs study/pairs_pool_checked.jsonl --pairs study/pairs_test_checked.jsonl \
    --pairs study/pairs_dev_checked.jsonl \
    --gens $W/pool/generations --gens $W/study/generations \
    --evals $W/pool/evals/pool.jsonl --evals $W/study/evals/test.jsonl --evals $W/study/evals/dev.jsonl \
    --evals $W/pool/evals/pairs_pool.jsonl --evals $W/pool/evals/pairs_test.jsonl \
    --evals $W/pool/evals/pairs_dev.jsonl \
    --table cases=$W/pool/cases/cases.jsonl --table cases=$W/rq1/test/cases.jsonl \
    --table cases=$W/rq1/dev/cases.jsonl \
    --table labels=study/labels_pool.jsonl --table labels=study/labels_test_release.jsonl \
    --table labels=study/labels_dev_release.jsonl \
    --replay $W/pool/replay --replay $W/rq1/test/replay --replay $W/rq1/dev/replay \
    --table gen_labels=$W/pool/attrprobe/labels.jsonl --attr $W/pool/attrprobe \
    --reqs $W/study/envs \
    --candidates $W/study/candidates --out "$OUT"
du -sh "$OUT"; ls "$OUT" "$OUT"/data
