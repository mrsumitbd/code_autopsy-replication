# CodeAutopsy: schema of the released tables

Every table is a Hugging Face configuration stored as `data/<table>/<split>.parquet` (splits `train`, `validation`, `test`). Tables join on `repo` (= `repositories.full_name`), `target_id` and `gen_key`:

```mermaid
erDiagram
  repositories ||--o{ targets : repo
  targets ||--o{ pairs : pair_of
  targets ||--o{ generations : target_id
  pairs ||--o{ generations : target_id
  targets ||--o{ labels : target_id
  generations ||--o{ cases : gen_key
  generations ||--o{ gen_labels : gen_key
  generations ||--o{ states : gen_key
  generations ||--o{ attr_states : gen_key
```

Float16 arrays, one per model, are on Hugging Face only (`states/<model>.npy`, `attr_states/<model>.npy`; rows x layers x width); `shard_row` in the `states` and `attr_states` tables is the row in the array. `release/sample_states/` in this repository holds a small sample of both.

## repositories

One row per repository, pinned to a snapshot commit.

Key: `full_name`. Rows: test 130, train 883, validation 38.

| Column | Type | Description |
|---|---|---|
| `repo_id` | string | GitHub repository id |
| `full_name` | string | owner/name on GitHub; joins to `repo` in every other table |
| `snapshot_sha` | string | commit at which the repository was snapshotted and its suite run |
| `snapshot_date` | string | date of that commit (UTC) |
| `python` | string | Python version of the offline environment |
| `tests` | string | tests collected in the canonical run |
| `passed` | string | tests that passed in the canonical run |
| `skipped` | string | tests skipped in the canonical run |
| `seconds` | string | suite runtime in the canonical run (s) |
| `n_functions` | string | module-level functions in the repository |
| `n_methods` | string | methods in the repository |
| `n_classes` | string | classes in the repository |
| `py_files` | string | Python files |
| `test_file_count` | string | test files |
| `stars` | string | GitHub stars at collection |
| `contributors` | string | GitHub contributors at collection |
| `license_spdx` | string | SPDX licence id (NOASSERTION resolved by reading the licence file) |
| `created_at` | string | repository creation date on GitHub (UTC) |
| `split` | string | train, dev or test (dev is the `validation` split on Hugging Face) |
| `source` | string | study, or pilot for the pilot repositories (training split) |

## targets

One row per target: a function, method or class covered by passing tests.

Key: `target_id`. Rows: test 901, train 4,982, validation 279.

| Column | Type | Description |
|---|---|---|
| `target_id` | string | target id |
| `repo` | string | repository (`repositories.full_name`) |
| `snapshot_sha` | string | repository snapshot |
| `file` | string | path of the target's file in the repository |
| `qualname` | string | qualified name (Class.method for methods) |
| `kind` | string | function, method or class |
| `granularity` | string | function (functions and methods) or class |
| `start_line` | int64 | first line of the target in the file (1-based) |
| `end_line` | int64 | last line of the target in the file |
| `indent` | string | indentation of the target's first line |
| `has_docstring` | bool | whether the reference has a docstring |
| `n_lines` | int64 | lines of the reference |
| `n_deps` | int64 | names of the repository the reference uses |
| `deps` | json | those names (json) |
| `covering_tests` | json | pytest node ids of the tests that execute the target and pass (json) |
| `skeleton` | string | signature and docstring given to the model |
| `ground_truth` | string | reference implementation |
| `context` | string | the target's file with the target cut out |
| `stratum` | string | sampling stratum: granularity x dependencies (few or many) |

## pairs

One row per counterfactual copy of a target. It has every column of `targets` (with its own `target_id`) plus the columns below.

Key: `target_id`. Rows: test 1,168, train 6,733, validation 386.

| Column | Type | Description |
|---|---|---|
| `target_id` | string | target id |
| `repo` | string | repository (`repositories.full_name`) |
| `snapshot_sha` | string | repository snapshot |
| `file` | string | path of the target's file in the repository |
| `qualname` | string | qualified name (Class.method for methods) |
| `kind` | string | function, method or class |
| `granularity` | string | function (functions and methods) or class |
| `start_line` | int64 | first line of the target in the file (1-based) |
| `end_line` | int64 | last line of the target in the file |
| `indent` | string | indentation of the target's first line |
| `has_docstring` | bool | whether the reference has a docstring |
| `n_lines` | int64 | lines of the reference |
| `n_deps` | int64 | names of the repository the reference uses |
| `deps` | json | those names (json) |
| `covering_tests` | json | pytest node ids of the tests that execute the target and pass (json) |
| `skeleton` | string | signature and docstring given to the model |
| `ground_truth` | string | reference implementation |
| `context` | string | the target's file with the target cut out |
| `stratum` | string | sampling stratum: granularity x dependencies (few or many) |
| `pair_of` | string | `target_id` of the original target |
| `edit` | string | remove (definition deleted), rename (consistent rename) or distractor (look-alike copy inserted) |
| `name` | string | the edited name |
| `new_name` | string | new identifier (rename) or look-alike name (distractor) |
| `def_span` | json | line span of the edited definition in the file (json) |
| `answer_name` | string | the name the reference uses after the edit |
| `answer_in_prompt` | bool | whether that name is defined in the prompt after the edit |
| `diff_ok` | bool | the edit changed nothing else in the prompt |
| `test_ok` | bool | renames: the covering tests pass on the renamed repository |
| `rename_files` | double | renames: files changed by the rename |

## generations

One row per generation of a target or pair by one model, with its test outcome.

Key: `gen_key`. Rows: test 10,345, train 58,572, validation 3,325.

| Column | Type | Description |
|---|---|---|
| `gen_key` | string | hash of model, revision, prompt and decoding settings |
| `target_id` | string | `targets.target_id` or `pairs.target_id` |
| `repo` | string | repository |
| `model` | string | model key |
| `hf_id` | string | Hugging Face model id |
| `revision` | string | pinned model revision |
| `condition` | string | none (plain generation) |
| `decoding` | json | decoding settings (json): greedy, max_new_tokens, seed |
| `max_new_tokens_effective` | double | token budget after fitting the prompt into the context |
| `context_scale` | double | fraction of the context budget used (1.0) |
| `prompt_format` | string | chat or fim (fill-in-the-middle) |
| `backend` | string | vllm |
| `prompt` | string | the exact prompt text |
| `prompt_tokens` | double | prompt length in tokens |
| `completion` | string | raw model output |
| `token_ids` | json | generated token ids (json) |
| `finish_reason` | string | stop or length |
| `granularity` | string | target granularity |
| `kind` | string | target kind |
| `n_deps` | int64 | target dependencies |
| `has_docstring` | bool | target has a docstring |
| `n_tests` | int64 | covering tests run |
| `truncated` | bool | the completion was cut off inside the code |
| `repetition_loop` | bool | the completion repeats itself |
| `test_seconds` | double | test runtime (s) |
| `generated` | string | code extracted from the completion and spliced into the file |
| `outcome` | string | pass, test_fail, syntax_error, timeout or no_target |
| `pytest_exit` | double | pytest exit code |
| `n_failed` | double | failing tests |
| `failed_test` | string | first failing test |
| `exception` | string | exception type of the first failure |
| `message` | string | exception message |
| `in_generated_code` | bool | the traceback passes through the generated code |
| `raised_in_generated` | bool | the exception is raised in the generated code |
| `traceback` | string | traceback of the first failure |
| `fim_per_method` | bool | class targets with fill-in-the-middle: generated method by method |
| `parts` | json | per-method parts of such generations (json) |

## cases

One row per located failure case of a failing generation.

Key: `(model, gen_key, char_start)`. Rows: test 3,151, train 17,586, validation 963.

| Column | Type | Description |
|---|---|---|
| `model` | string | model key |
| `target_id` | string | target |
| `gen_key` | string | the failing generation (`generations.gen_key`) |
| `repo` | string | repository |
| `granularity` | string | target granularity |
| `track` | string | token (failure blamed on a generated token) or divergence (first token where the generation departs from the reference) |
| `error_class` | string | name, call, value or syntax (token track) |
| `exception` | string | exception type |
| `message` | string | exception message |
| `kind` | string | finer kind of the blamed expression (attr, call, operand, ...) |
| `raised_in_generated` | bool | the exception is raised in the generated code |
| `has_carets` | bool | the traceback marks the failing expression |
| `token_text` | string | text of the decision token |
| `line_text` | string | the failing line |
| `line_index` | int64 | its index in the generated code (0-based) |
| `n_lines` | int64 | lines of the generated code |
| `part` | double | part index for per-method generations |
| `char_start` | int64 | character span of the decision token in the completion |
| `char_end` | int64 | end of that span |
| `control` | json | the matched control token from a passing generation (json) |
| `outside_generated` | bool | the exception is raised outside the generated code |
| `control_key` | string | identifier of the matched control |

## labels

One row per decided attribute read `base.attr` in a target's reference code.

Key: `(target_id, line_index, col_start)`. Rows: test 6,478, train 38,285, validation 2,302.

| Column | Type | Description |
|---|---|---|
| `target_id` | string | target |
| `repo` | string | repository |
| `attr` | string | attribute name |
| `base_kind` | string | self, class, repo_module or stdlib |
| `label` | int64 | 1 exists, 0 missing, in the program formed by the code and the repository |
| `line_index` | int64 | line in the reference (0-based) |
| `col_start` | int64 | column span of the attribute name |
| `col_end` | int64 | end of that span |
| `site` | string | where it is defined: same_file, other_file or stdlib |
| `in_prompt` | bool | the definition is visible in the prompt |
| `lookalikes` | int64 | names in scope within a small edit distance |

## gen_labels

One row per decided attribute read in a training-split generation.

Key: `(gen_key, part, char_start)`. Rows: train 153,701.

| Column | Type | Description |
|---|---|---|
| `model` | string | model key |
| `gen_key` | string | generation |
| `target_id` | string | target |
| `repo` | string | repository |
| `outcome` | string | test outcome of the generation |
| `exception` | string | its exception type |
| `error_message` | string | its exception message (first 200 characters) |
| `attr` | string | attribute name |
| `base_kind` | string | self, class, repo_module or stdlib |
| `label` | int64 | 1 exists, 0 missing |
| `line_index` | int64 | line in the generated code (0-based) |
| `col_start` | int64 | column span in that line |
| `col_end` | int64 | end of that span |
| `part` | double | part index for per-method generations |
| `char_start` | int64 | character span in the completion |
| `char_end` | int64 | end of that span |

## states

One row per stored decision or control token; the vector is row `shard_row` of `states/<model>.npy` (float16, layers x width).

Key: `(model, shard_row)`. Rows: test 6,036, train 35,016, validation 1,869.

| Column | Type | Description |
|---|---|---|
| `model` | string | model key |
| `shard_row` | int64 | row in `states/<model>.npy` |
| `replay` | string | replay run |
| `case` | int64 | case number within the replay |
| `exception` | string | exception of the case |
| `track` | string | token or divergence |
| `error_class` | string | name, call, value or syntax |
| `role` | string | error (decision token) or control |
| `gen_key` | string | generation the token belongs to |
| `part` | double | part index for per-method generations |
| `char_start` | int64 | character span in the completion |
| `char_end` | int64 | end of that span |
| `token_text` | string | text of the expression |
| `kind` | string | finer kind of the expression |
| `token_index` | int64 | index of the token in the generation |
| `token_id` | int64 | token id |
| `token` | string | decoded token |
| `seq_agreement` | double | share of the generation's positions where the replay's top token is the generated one |
| `lens_logprob` | json | logit-lens log-probability of the token at every layer (json) |
| `lens_rank` | json | logit-lens rank of the token at every layer (json) |
| `first_top1_layer` | double | first layer at which the token is the logit-lens top token |
| `dla_attn` | json | direct logit attribution of each layer's attention (json) |
| `dla_mlp` | json | direct logit attribution of each layer's MLP (json) |
| `top_heads` | json | attention heads with the largest attribution: [value, layer, head] (json) |
| `final_logprob` | double | log-probability of the token at the output |
| `final_top1` | int64 | the replay's top token id at the output |
| `replay_agrees` | bool | the replay's top token is the generated token |
| `top_token_layers` | json | logit-lens top token id at every layer (json) |
| `repo` | string | repository |

## attr_states

One row per stored state before a labelled attribute read in a training-split generation; the vector is row `shard_row` of `attr_states/<model>.npy`.

Key: `(model, shard_row)`. Rows: train 153,634.

| Column | Type | Description |
|---|---|---|
| `model` | string | model key |
| `shard_row` | int64 | row in `attr_states/<model>.npy` |
| `replay` | string | attrprobe |
| `gen_key` | string | generation |
| `repo` | string | repository |
| `target_id` | string | target |
| `attr` | string | attribute name |
| `base_kind` | string | self, class, repo_module or stdlib |
| `label` | int64 | 1 exists, 0 missing |
| `outcome` | string | test outcome of the generation |
| `token_index` | int64 | index of the attribute's first token in the generation |
| `token` | string | that token |
| `logprob` | double | log-probability the model gave that token |
| `top1` | bool | the token was the model's top choice |

