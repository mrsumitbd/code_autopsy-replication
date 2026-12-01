"""Write SCHEMA.md, the schema of the released tables, from the Parquet files.

    python reproduce/schema.py --data release > SCHEMA.md

Column types and row counts come from the files; the descriptions are below. Columns that
hold lists or objects are stored as JSON strings (type "json").
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq

TABLES = {
    "repositories": ("One row per repository, pinned to a snapshot commit.", "full_name", {
        "repo_id": "GitHub repository id",
        "full_name": "owner/name on GitHub; joins to `repo` in every other table",
        "snapshot_sha": "commit at which the repository was snapshotted and its suite run",
        "snapshot_date": "date of that commit (UTC)",
        "python": "Python version of the offline environment",
        "tests": "tests collected in the canonical run",
        "passed": "tests that passed in the canonical run",
        "skipped": "tests skipped in the canonical run",
        "seconds": "suite runtime in the canonical run (s)",
        "n_functions": "module-level functions in the repository",
        "n_methods": "methods in the repository",
        "n_classes": "classes in the repository",
        "py_files": "Python files",
        "test_file_count": "test files",
        "stars": "GitHub stars at collection",
        "contributors": "GitHub contributors at collection",
        "license_spdx": "SPDX licence id (NOASSERTION resolved by reading the licence file)",
        "created_at": "repository creation date on GitHub (UTC)",
        "split": "train, dev or test (dev is the `validation` split on Hugging Face)",
        "source": "study, or pilot for the pilot repositories (training split)",
    }),
    "targets": ("One row per target: a function, method or class covered by passing tests.",
                "target_id", {
        "target_id": "target id",
        "repo": "repository (`repositories.full_name`)",
        "snapshot_sha": "repository snapshot",
        "file": "path of the target's file in the repository",
        "qualname": "qualified name (Class.method for methods)",
        "kind": "function, method or class",
        "granularity": "function (functions and methods) or class",
        "start_line": "first line of the target in the file (1-based)",
        "end_line": "last line of the target in the file",
        "indent": "indentation of the target's first line",
        "has_docstring": "whether the reference has a docstring",
        "n_lines": "lines of the reference",
        "n_deps": "names of the repository the reference uses",
        "deps": "those names (json)",
        "covering_tests": "pytest node ids of the tests that execute the target and pass (json)",
        "skeleton": "signature and docstring given to the model",
        "ground_truth": "reference implementation",
        "context": "the target's file with the target cut out",
        "stratum": "sampling stratum: granularity x dependencies (few or many)",
    }),
    "pairs": ("One row per counterfactual copy of a target. It has every column of `targets` "
              "(with its own `target_id`) plus the columns below.", "target_id", {
        "pair_of": "`target_id` of the original target",
        "edit": "remove (definition deleted), rename (consistent rename) or distractor "
                "(look-alike copy inserted)",
        "name": "the edited name",
        "new_name": "new identifier (rename) or look-alike name (distractor)",
        "def_span": "line span of the edited definition in the file (json)",
        "answer_name": "the name the reference uses after the edit",
        "answer_in_prompt": "whether that name is defined in the prompt after the edit",
        "diff_ok": "the edit changed nothing else in the prompt",
        "test_ok": "renames: the covering tests pass on the renamed repository",
        "rename_files": "renames: files changed by the rename",
    }),
    "generations": ("One row per generation of a target or pair by one model, with its test "
                    "outcome.", "gen_key", {
        "gen_key": "hash of model, revision, prompt and decoding settings",
        "target_id": "`targets.target_id` or `pairs.target_id`",
        "repo": "repository",
        "model": "model key",
        "hf_id": "Hugging Face model id",
        "revision": "pinned model revision",
        "condition": "none (plain generation)",
        "decoding": "decoding settings (json): greedy, max_new_tokens, seed",
        "max_new_tokens_effective": "token budget after fitting the prompt into the context",
        "context_scale": "fraction of the context budget used (1.0)",
        "prompt_format": "chat or fim (fill-in-the-middle)",
        "backend": "vllm",
        "prompt": "the exact prompt text",
        "prompt_tokens": "prompt length in tokens",
        "completion": "raw model output",
        "token_ids": "generated token ids (json)",
        "finish_reason": "stop or length",
        "granularity": "target granularity",
        "kind": "target kind",
        "n_deps": "target dependencies",
        "has_docstring": "target has a docstring",
        "n_tests": "covering tests run",
        "truncated": "the completion was cut off inside the code",
        "repetition_loop": "the completion repeats itself",
        "test_seconds": "test runtime (s)",
        "generated": "code extracted from the completion and spliced into the file",
        "outcome": "pass, test_fail, syntax_error, timeout or no_target",
        "pytest_exit": "pytest exit code",
        "n_failed": "failing tests",
        "failed_test": "first failing test",
        "exception": "exception type of the first failure",
        "message": "exception message",
        "in_generated_code": "the traceback passes through the generated code",
        "raised_in_generated": "the exception is raised in the generated code",
        "traceback": "traceback of the first failure",
        "fim_per_method": "class targets with fill-in-the-middle: generated method by method",
        "parts": "per-method parts of such generations (json)",
    }),
    "cases": ("One row per located failure case of a failing generation.",
              "(model, gen_key, char_start)", {
        "model": "model key",
        "target_id": "target",
        "gen_key": "the failing generation (`generations.gen_key`)",
        "repo": "repository",
        "granularity": "target granularity",
        "track": "token (failure blamed on a generated token) or divergence (first token "
                 "where the generation departs from the reference)",
        "error_class": "name, call, value or syntax (token track)",
        "exception": "exception type",
        "message": "exception message",
        "kind": "finer kind of the blamed expression (attr, call, operand, ...)",
        "raised_in_generated": "the exception is raised in the generated code",
        "has_carets": "the traceback marks the failing expression",
        "token_text": "text of the decision token",
        "line_text": "the failing line",
        "line_index": "its index in the generated code (0-based)",
        "n_lines": "lines of the generated code",
        "part": "part index for per-method generations",
        "char_start": "character span of the decision token in the completion",
        "char_end": "end of that span",
        "control": "the matched control token from a passing generation (json)",
        "outside_generated": "the exception is raised outside the generated code",
        "control_key": "identifier of the matched control",
    }),
    "labels": ("One row per decided attribute read `base.attr` in a target's reference code.",
               "(target_id, line_index, col_start)", {
        "target_id": "target",
        "repo": "repository",
        "attr": "attribute name",
        "base_kind": "self, class, repo_module or stdlib",
        "label": "1 exists, 0 missing, in the program formed by the code and the repository",
        "line_index": "line in the reference (0-based)",
        "col_start": "column span of the attribute name",
        "col_end": "end of that span",
        "site": "where it is defined: same_file, other_file or stdlib",
        "in_prompt": "the definition is visible in the prompt",
        "lookalikes": "names in scope within a small edit distance",
    }),
    "gen_labels": ("One row per decided attribute read in a training-split generation.",
                   "(gen_key, part, char_start)", {
        "model": "model key",
        "gen_key": "generation",
        "target_id": "target",
        "repo": "repository",
        "outcome": "test outcome of the generation",
        "exception": "its exception type",
        "error_message": "its exception message (first 200 characters)",
        "attr": "attribute name",
        "base_kind": "self, class, repo_module or stdlib",
        "label": "1 exists, 0 missing",
        "line_index": "line in the generated code (0-based)",
        "col_start": "column span in that line",
        "col_end": "end of that span",
        "part": "part index for per-method generations",
        "char_start": "character span in the completion",
        "char_end": "end of that span",
    }),
    "states": ("One row per stored decision or control token; the vector is row `shard_row` "
               "of `states/<model>.npy` (float16, layers x width).", "(model, shard_row)", {
        "model": "model key",
        "shard_row": "row in `states/<model>.npy`",
        "replay": "replay run",
        "case": "case number within the replay",
        "exception": "exception of the case",
        "track": "token or divergence",
        "error_class": "name, call, value or syntax",
        "role": "error (decision token) or control",
        "gen_key": "generation the token belongs to",
        "part": "part index for per-method generations",
        "char_start": "character span in the completion",
        "char_end": "end of that span",
        "token_text": "text of the expression",
        "kind": "finer kind of the expression",
        "token_index": "index of the token in the generation",
        "token_id": "token id",
        "token": "decoded token",
        "seq_agreement": "share of the generation's positions where the replay's top token "
                         "is the generated one",
        "lens_logprob": "logit-lens log-probability of the token at every layer (json)",
        "lens_rank": "logit-lens rank of the token at every layer (json)",
        "first_top1_layer": "first layer at which the token is the logit-lens top token",
        "dla_attn": "direct logit attribution of each layer's attention (json)",
        "dla_mlp": "direct logit attribution of each layer's MLP (json)",
        "top_heads": "attention heads with the largest attribution: [value, layer, head] (json)",
        "final_logprob": "log-probability of the token at the output",
        "final_top1": "the replay's top token id at the output",
        "replay_agrees": "the replay's top token is the generated token",
        "top_token_layers": "logit-lens top token id at every layer (json)",
        "repo": "repository",
    }),
    "attr_states": ("One row per stored state before a labelled attribute read in a "
                    "training-split generation; the vector is row `shard_row` of "
                    "`attr_states/<model>.npy`.", "(model, shard_row)", {
        "model": "model key",
        "shard_row": "row in `attr_states/<model>.npy`",
        "replay": "attrprobe",
        "gen_key": "generation",
        "repo": "repository",
        "target_id": "target",
        "attr": "attribute name",
        "base_kind": "self, class, repo_module or stdlib",
        "label": "1 exists, 0 missing",
        "outcome": "test outcome of the generation",
        "token_index": "index of the attribute's first token in the generation",
        "token": "that token",
        "logprob": "log-probability the model gave that token",
        "top1": "the token was the model's top choice",
    }),
}
JSON_COLS = {"deps", "covering_tests", "def_span", "decoding", "token_ids", "parts", "control",
             "lens_logprob", "lens_rank", "dla_attn", "dla_mlp", "top_heads", "top_token_layers"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    counts = json.loads((a.data / "manifest.json").read_text())["counts"]
    out = ["# CodeAutopsy: schema of the released tables", "",
           "Every table is a Hugging Face configuration stored as `data/<table>/<split>.parquet` "
           "(splits `train`, `validation`, `test`). Tables join on `repo` "
           "(= `repositories.full_name`), `target_id` and `gen_key`:", "", "```mermaid",
           "erDiagram", "  repositories ||--o{ targets : repo",
           "  targets ||--o{ pairs : pair_of", "  targets ||--o{ generations : target_id",
           "  pairs ||--o{ generations : target_id", "  targets ||--o{ labels : target_id",
           "  generations ||--o{ cases : gen_key", "  generations ||--o{ gen_labels : gen_key",
           "  generations ||--o{ states : gen_key", "  generations ||--o{ attr_states : gen_key",
           "```", "",
           "Float16 arrays, one per model, are on Hugging Face only (`states/<model>.npy`, "
           "`attr_states/<model>.npy`; rows x layers x width); `shard_row` in the `states` and "
           "`attr_states` tables is the row in the array. `release/sample_states/` in this "
           "repository holds a small sample of both.", ""]  # fmt: skip
    for name, (desc, key, cols) in TABLES.items():
        files = sorted((a.data / "data" / name).glob("*.parquet"))
        sch = pq.read_schema(files[0])
        rows = ", ".join(f"{s} {n:,}" for s, n in counts[name].items())
        out += [f"## {name}", "", desc, "", f"Key: `{key}`. Rows: {rows}.", "",
                "| Column | Type | Description |", "|---|---|---|"]  # fmt: skip
        for f in sch:
            t = "json" if f.name in JSON_COLS else str(f.type).replace("large_string", "string")
            out.append(f"| `{f.name}` | {t} | {cols.get(f.name, TABLES['targets'][2].get(f.name, ''))} |")
        out.append("")
    print("\n".join(out))


if __name__ == "__main__":
    main()
