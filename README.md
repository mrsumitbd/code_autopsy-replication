# CodeAutopsy: replication package

This package contains the code that builds CodeAutopsy, a dataset of code-generation
decisions made by five open-weight LLMs on real-world open-source Python projects, the
released tables, and scripts that recompute every number reported in the paper.

## Data

| Part | Where | Size |
|---|---|---|
| All tables, one Parquet file per record type and split, and `manifest.json` (counts and SHA-256 of every file) | `release/` in this repository (four files over 50 MB are in Git LFS) | 0.9 GB |
| A sample of the float16 state arrays: 10 decision/control tokens and 20 attribute reads per model | `release/sample_states/` | 38 MB |
| The full state arrays (`states/`, `attr_states/`) and the tuned lenses (`lenses/`) | Hugging Face only: too large for GitHub | 57 GB |
| Everything above in one place | Hugging Face dataset `mrahman2025/CodeAutopsy`, DOI [10.57967/hf/12055](https://doi.org/10.57967/hf/12055) | 58 GB |

- **`SCHEMA.md`** describes every table: its key, row counts per split, and each column's
  type and meaning, with a diagram of how the tables join. `reproduce/schema.py`
  regenerates it from the Parquet files.
- **`notebooks/01_tables.ipynb`** loads the tables and follows one target through the
  dataset: repository, reference code, generations and test outcomes, the located failure
  and its control, counterfactual pairs and static labels.
- **`notebooks/02_states.ipynb`** opens the sample arrays: array shapes, the per-layer
  logit-lens and attribution readings of a decision token and its control, and the
  stored residual vectors.

The notebooks are saved with their outputs, so they can be read without running them.

The state arrays can also be recomputed exactly from the released prompts, generated
token ids and pinned model revisions with the replay step of the pipeline
(`rg5.rq1.replay`, `rg5.rq1.attrprobe capture`; GPU).

Load a table directly from Hugging Face, or download a copy:

```python
# pip install datasets
from datasets import load_dataset

targets = load_dataset("mrahman2025/CodeAutopsy", "targets", split="test")
```

```bash
pip install -U huggingface_hub
hf download mrahman2025/CodeAutopsy --repo-type dataset --local-dir codeautopsy \
    --include "data/*" "manifest.json"            # drop --include for the arrays as well
```

## Reproducing the numbers in the paper

Setup (Python 3.11 or later, CPU only):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-reproduce.lock
pip install -e . --no-deps
```

Then, with the tables in `release/` (or a download as above):

```bash
python reproduce/paper_numbers.py --data release
```

This prints every number of the paper's tables and text next to the value in the paper
(OK or DIFF) and takes a few minutes on a laptop: counts, the repository funnel and
characterisation tables, outcomes and located cases, pair pass rates,
static labels, replay fidelity, lens quality, the label check (agreement and
precision), pair validity and the steering example. The inputs that are not in the
release are in this repository: `study/`, `pilot/`, `label-check/` and `reproduce/inputs/`
(per-candidate summary, pair checks, label statistics, lens metrics, and the steering
example's generations and test outcomes).

The learnability check needs the attribute-state arrays (37 GB; download everything):

```bash
bash reproduce/learnability.sh codeautopsy probe_out     # about 1 hour and 64 GB per model
python reproduce/paper_numbers.py --data codeautopsy --probe-dir probe_out
```

### Label check

`label-check/` holds the human check of the generation labels: the guideline given to the
raters, the stratified sample (`label_sample.py`), both raters' blind answers, the
adjudicated answers, and the automatic labels of the sampled reads under the first and
the fixed labelling rules (`label_check_key.csv`, `label_check_key_v2.csv`).
`agreement.py` computes Cohen's kappa with stratified bootstrap intervals and
`final_precision.py` the precision of each label with Wilson intervals;
`reproduce/paper_numbers.py` runs both.

## Layout

```
src/rg5/
  data/repo_list.py   freeze the build-passing repositories of PyRepo Snapshots 2026
  data/split.py       repository-level train / dev / test split
  data/envs.py        offline environments (Apptainer + packed venv), per-test coverage,
                      candidate extraction
  data/targets.py     candidate targets (functions, methods, classes) from the coverage map
  data/sample.py      stratified target sampling (--split pool|dev|test)
  data/oracle.py      oracle check: the reference code must pass its covering tests
  data/pairs.py       counterfactual pairs (remove, rename, distractor) and the rename
                      test check
  data/labels.py      static "exists / missing" labels on the reference code
  data/export.py      the release: Parquet per record type and split, float16 state
                      arrays, dataset card, manifest with checksums
  models.py           the five models with pinned revisions (models.lock.json)
  prompts.py          prompt formats (chat, fill-in-the-middle)
  generate.py         greedy generation (vLLM), keyed and resumable
  evaluate.py         splice a generation into its repository and run its covering tests
  study/evaluate.py   evaluation over a targets file, one array task per repository
  study/rq1.py        outcome taxonomy of the evaluated generations
  rq1/locate.py       decision tokens behind failures, with matched control tokens
  rq1/replay.py       teacher-forced replay: residual stream at every layer, logit lens
  rq1/attrprobe.py    labels, states and probe at attribute reads (learnability check)
  rq2/lens.py         tuned lenses
scripts/narval/       Slurm scripts (Alliance Canada "Narval"; A100 GPUs)
study/                repository list, split, build recipes, environment failures,
                      licence review, oracle exclusions, sampling manifests
pilot/repos.csv       pilot repositories (part of the training split)
models.lock.json      pinned model revisions
tests/                unit tests (CPU): `pytest`
release/              the released tables (Git LFS) and a sample of the state arrays
SCHEMA.md             schema of every table
notebooks/            notebooks that load and show the tables and the sample states
reproduce/            paper_numbers.py, learnability.sh and their inputs
label-check/          human check of the generation labels
requirements-reproduce.lock   pinned dependencies for reproduce/
```

Some modules import helpers from analysis modules that are also included
(`rq1/early.py`, `rq2/patching.py`, `rq2/report.py`, `study/mechanism.py`, and others).
`generate.py` also has optional context-augmented and steered generation modes
(`--contexts`, `--steer`; `rq3/`, `rq4/`). These modes are not used to build the dataset.

## Requirements

- Python 3.11+, `pip install -e '.[dev]'` for the CPU parts and tests.
- For the GPU steps: `pip install -e '.[gpu]'` (torch, transformers, nnsight) and vLLM.
- Apptainer for the offline environments, and a Slurm cluster. The scripts target
  Alliance Canada's Narval (`scripts/narval/env.sh` loads its modules). Submit each script
  with your own allocation: `sbatch --account=<your-account> ...`.
- `uv` for resolving dependencies inside the environments (path in `RG5_UV`).

Set up once, on a login node:

```bash
bash scripts/narval/setup_venv.sh        # venv with the cluster's wheels
bash scripts/narval/download_models.sh   # models at the revisions in models.lock.json
```

## Pipeline

All paths below are relative to `$RG5_WORK` (default `$SCRATCH/rg5`).

1. **Repositories and split**
   ```bash
   python -m rg5.data.repo_list --out data/frozen
   python -m rg5.data.split --frozen data/frozen --pilot pilot/repos.csv --out study
   ```
   The committed `study/repos.csv` and `study/split_manifest.json` are the result.
   `study/noassertion_review.csv` records the manual licence review of repositories whose
   licence GitHub reports as NOASSERTION.

2. **Offline environments and candidates.** See the docstring of `rg5.data.envs`.
   Fetching runs on the login node and building on compute nodes:
   ```bash
   python -m rg5.data.envs bases
   python -m rg5.data.envs fetch --jobs 4
   sbatch --array=0-$((N-1))%100 --export=ALL,LIST=<frozen list> scripts/narval/study_envs.sbatch
   ```
   Failures, with their step and cause, are in `study/env_failures.csv`.

3. **Targets.** Training split (with the pilot repositories), 1,250 per stratum:
   ```bash
   python -m rg5.data.sample --split pool --quota 1250 --candidates $RG5_WORK/study/candidates \
       --include <earlier sample to keep, optional> --name pool --out study
   sbatch --array=0-$((N-1))%100 --export=ALL,TARGETS=study/targets_pool.jsonl scripts/narval/study_oracle.sbatch
   python -m rg5.data.oracle collect --targets study/targets_pool.jsonl --out study/oracle_pool
   ```
   Rerun the sampling with `--exclude study/oracle_pool/excluded.csv` until every target
   passes. The dev and test targets are drawn with `--split dev|test` (250 and 75 per
   stratum).

4. **Counterfactual pairs**
   ```bash
   python -m rg5.data.pairs build --targets study/targets_pool.jsonl --src $RG5_WORK/study/src \
       --out study/pairs_pool.jsonl
   sbatch --array=0-$((N-1))%100 --export=ALL,PAIRS=study/pairs_pool.jsonl scripts/narval/pairs_check.sbatch
   python -m rg5.data.pairs collect --pairs study/pairs_pool.jsonl --out study/pairs_pool_checked.jsonl
   ```

5. **Generation and evaluation.** Five models, greedy decoding:
   ```bash
   sbatch --export=ALL,TARGETS="study/targets_pool.jsonl",GEN_OUT=$RG5_WORK/pool/generations scripts/narval/generate.sbatch
   sbatch --array=0-$((N-1))%100 --export=ALL,TARGETS=study/targets_pool.jsonl,GEN_OUT=$RG5_WORK/pool/generations \
       scripts/narval/study_eval.sbatch
   ```
   Do the same for the pair files. Rename pairs are evaluated on the renamed repository
   automatically.

6. **Failure cases, labels and internal states**
   ```bash
   python -m rg5.study.rq1 outcomes --evals $RG5_WORK/pool/evals/pool.jsonl \
       --targets study/targets_pool.jsonl --gens $RG5_WORK/pool/generations --out $RG5_WORK/pool/rq1
   python -m rg5.rq1.locate --evals $RG5_WORK/pool/evals/pool.jsonl --targets study/targets_pool.jsonl \
       --gens $RG5_WORK/pool/generations --out $RG5_WORK/pool/cases
   python -m rg5.data.labels --targets study/targets_pool.jsonl --src $RG5_WORK/study/src \
       --out study/labels_pool.jsonl
   sbatch --export=ALL,CASES=$RG5_WORK/pool/cases/cases.jsonl,GENS=$RG5_WORK/pool/generations,OUT=$RG5_WORK/pool/replay \
       scripts/narval/rq1_replay.sbatch
   ```

7. **Tuned lenses and learnability check**
   ```bash
   sbatch scripts/narval/codeautopsy_lens.sbatch
   sbatch scripts/narval/codeautopsy_attr_label.sbatch    # then:
   sbatch scripts/narval/codeautopsy_attr_probe.sbatch
   ```

8. **Harness example** (steering on the test split, judged by the tests)
   ```bash
   sbatch scripts/narval/codeautopsy_steer_demo.sbatch     # 4 arms: control and 1, 2, 4 class gaps
   sbatch --array=0-$((N-1))%100 scripts/narval/codeautopsy_steer_eval.sbatch
   ```

9. **Export**
   ```bash
   sbatch scripts/narval/codeautopsy_export.sbatch
   ```
   This writes `$RG5_WORK/release/codeautopsy` in the Hugging Face layout:
   `data/<record type>/<split>.parquet`, `states/<model>.npy`, `README.md`, and
   `manifest.json` with counts and SHA-256 checksums.

## Licences

The code in this package is released under the MIT licence (`LICENSE`). Each repository's code is redistributed under its own licence, which the
`repositories` configuration of the dataset lists.
