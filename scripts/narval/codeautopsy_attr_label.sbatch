#!/bin/bash
# CodeAutopsy learnability check, step 1 (CPU): static "exists / missing" labels for every
# attribute read in the training-split (pool) generations, with the RQ2c rules
# (rg5.rq1.attrprobe label). Repo .py files are extracted from the tars to $SLURM_TMPDIR.
# Writes $RG5_WORK/pool/attrprobe/labels.jsonl.
#   sbatch scripts/narval/codeautopsy_attr_label.sbatch
#SBATCH --job-name=rg5-codeautopsy-attrlabel
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
TMP="${SLURM_TMPDIR:-/tmp}/rg5-attr"
mkdir -p "$TMP/src"
echo "target_id,outcome,exception" > "$TMP/excluded.csv"
python - study/targets_pool.jsonl <<'PY' | sort -u > "$TMP/repos.txt"
import json, sys
for ln in open(sys.argv[1]):
    if ln.strip():
        print(json.loads(ln)["repo"].replace("/", "__"))
PY
while read -r R; do
    T="$RG5_WORK/study/src/$R.tar"
    [ -f "$T" ] || { echo "missing tar $R"; continue; }
    mkdir -p "$TMP/src/$R"
    tar -xf "$T" -C "$TMP/src/$R" --strip-components=1 --wildcards --no-anchored '*.py' 2>/dev/null || true
done < "$TMP/repos.txt"
echo "extracted $(ls "$TMP/src" | wc -l) repos"
python -m rg5.rq1.attrprobe label --evals "$RG5_WORK/pool/evals/pool.jsonl" \
    --targets study/targets_pool.jsonl --gens "$RG5_WORK/pool/generations" --src "$TMP/src" \
    --excluded "$TMP/excluded.csv" --out "$RG5_WORK/pool/attrprobe"
