#!/bin/bash
# Learnability check of the paper (Validation, "Learnability") from the released files:
# the linear probe on the stored residual stream before every labelled attribute read,
# repository-grouped folds, layer chosen inside each training fold (rg5.rq1.attrprobe probe).
# CPU only; about one hour and 64 GB of memory per model. On a Slurm cluster, wrap each
# model's two commands in a job (sbatch --cpus-per-task=8 --mem=64G --time=08:00:00).
#   bash reproduce/learnability.sh <release dir> <out dir> [model ...]
# then: python reproduce/paper_numbers.py --data <release dir> --probe-dir <out dir>
set -euo pipefail
DATA=$1; OUT=$2; shift 2
MODELS=("$@")
[ ${#MODELS[@]} -gt 0 ] || MODELS=(qwen25-coder-7b deepseek-coder-6.7b codellama-7b starcoder2-7b llama31-8b)
mkdir -p "$OUT"
for M in "${MODELS[@]}"; do
    python - "$DATA" "$OUT" "$M" <<'PY'
import json, os, sys
import pandas as pd
data, out, m = sys.argv[1:4]
t = pd.read_parquet(os.path.join(data, "data", "attr_states", "train.parquet"))
t = t[t.model == m].sort_values("shard_row")
assert (t.shard_row.to_numpy() == range(len(t))).all(), "rows must cover the array in order"
with open(os.path.join(out, f"{m}_attr.jsonl"), "w") as f:
    for r in t.to_dict("records"):
        f.write(json.dumps({k: r[k] for k in ("gen_key", "repo", "target_id", "attr", "base_kind",
                                              "label", "outcome", "token_index", "token",
                                              "logprob", "top1")}) + "\n")
dst = os.path.join(out, f"{m}_attr.npy")
if not os.path.exists(dst):
    os.symlink(os.path.abspath(os.path.join(data, "attr_states", f"{m}.npy")), dst)
PY
    python -m rg5.rq1.attrprobe probe --model "$M" --out "$OUT"
done
