#!/bin/bash
# CodeAutopsy relabel after a labelling-rule change (CPU only). Task 0: reference-code labels
# for the three release target files (old ones kept as *_v1.jsonl). Task 1: generation labels
# into $RG5_WORK/pool/attrprobe_v2 (same steps as codeautopsy_attr_label.sbatch).
# Then run codeautopsy_realign.sbatch.
#   sbatch scripts/narval/codeautopsy_relabel.sbatch
#SBATCH --job-name=rg5-codeautopsy-relabel
#SBATCH --array=0-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
if [ "$SLURM_ARRAY_TASK_ID" = 0 ]; then
    for s in pool test_release dev_release; do
        T=study/targets_$s.jsonl
        L=study/labels_$s.jsonl
        [ -f "${L%.jsonl}_v1.jsonl" ] || cp "$L" "${L%.jsonl}_v1.jsonl"
        [ -f "${L%.jsonl}.stats_v1.json" ] || cp "${L%.jsonl}.stats.json" "${L%.jsonl}.stats_v1.json"
        python -m rg5.data.labels --targets "$T" --src "$RG5_WORK/study/src" --out "$L"
    done
    exit 0
fi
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
    --excluded "$TMP/excluded.csv" --out "$RG5_WORK/pool/attrprobe_v2"
