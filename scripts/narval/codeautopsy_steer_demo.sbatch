#!/bin/bash
# CodeAutopsy harness demonstration: an internal intervention judged by the tests.
# Direction: difference in means of "missing" minus "exists" attribute reads (rg5.rq2.ablate
# directions) fitted on the TRAINING split's labelled states ($RG5_WORK/pool/attrprobe).
# Targets: every TEST-split definition-removed pair of a licence-confirmed repository.
# Arms (one array task each, same HF backend): `detect` never edits (the control);
# `ungated` pushes the state toward "exists" by alpha class gaps at every attribute-name
# decision, alpha in {1, 2, 4} (a dose-response, so no strength is tuned or picked).
# Then evaluate each arm with scripts/narval/study_eval.sbatch
# (TARGETS=study/demo_pairs_test.jsonl, GEN_OUT=$RG5_WORK/pool/demo/<arm>).
#   sbatch scripts/narval/codeautopsy_steer_demo.sbatch
#SBATCH --job-name=rg5-codeautopsy-steer
#SBATCH --array=0-3
#SBATCH --gpus-per-node=a100:1
#SBATCH --cpus-per-task=6
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=logs/%x-%A_%a.out

set -euo pipefail
cd "${RG5_ROOT:-$HOME/code_autopsy-replication}"
source scripts/narval/env.sh
MODEL="${MODEL:-qwen25-coder-7b}"
ARMS=(detect:0 ungated:1 ungated:2 ungated:4)
ARM="${ARMS[$SLURM_ARRAY_TASK_ID]%%:*}"; ALPHA="${ARMS[$SLURM_ARRAY_TASK_ID]##*:}"
D="$RG5_WORK/pool/steer"
# directions, folds and the target file (written once, by the task that gets there first)
if [ ! -f "$D/${MODEL}_repo_fold.json" ] && mkdir "$D.lock" 2>/dev/null; then
    python -m rg5.rq2.ablate directions --model "$MODEL" --attr "$RG5_WORK/pool/attrprobe" --out "$D"
    python -m rg5.rq4.steer folds --model "$MODEL" --attr "$RG5_WORK/pool/attrprobe" --dirs "$D"
    python - <<'PY'
import csv, json
drop = {r["repo"] for r in csv.DictReader(open("study/noassertion_review.csv")) if r["decision"] == "drop"}
rows = [json.loads(l) for l in open("study/pairs_test_checked.jsonl")]
rows = [r for r in rows if r["edit"] == "remove" and r["repo"] not in drop]
with open("study/demo_pairs_test.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print("demo pairs", len(rows))
PY
    rmdir "$D.lock"
fi
while [ -d "$D.lock" ] || [ ! -f "$D/${MODEL}_repo_fold.json" ]; do sleep 20; done
HF_ID=$(python -c "from rg5 import models; print(models.get('$MODEL').hf_id)")
mkdir -p "$SLURM_TMPDIR/hf/hub"
cp -rL "$HF_HOME/hub/models--${HF_ID//\//--}" "$SLURM_TMPDIR/hf/hub/" 2>/dev/null || true
export HF_HOME="$SLURM_TMPDIR/hf"
CFG=$(printf '{"arm":"%s","alpha":%s,"threshold":0,"gate":"none","dirs":"%s","seed":0}' "$ARM" "$ALPHA" "$D")
python -m rg5.generate --model "$MODEL" --backend steer --steer "$CFG" \
    --condition "demo_${ARM}_a${ALPHA}" --targets study/demo_pairs_test.jsonl \
    --out "$RG5_WORK/pool/demo/${ARM}_a${ALPHA}"
