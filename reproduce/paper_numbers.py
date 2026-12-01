"""Recompute the numbers reported in the CodeAutopsy paper from the released files.

    python reproduce/paper_numbers.py --data <release dir> [--probe-dir <dir>]

<release dir> is a local copy of the dataset (the `data/` tables and `manifest.json`; the
float16 arrays are not needed). `--probe-dir` points to the output of
reproduce/learnability.sh; without it the learnability check is skipped. The other inputs
are in this repository: study/ (repository list, split, environment failures, licence
review), pilot/repos.csv, reproduce/inputs/ (candidate summary, pair checks, label
statistics, lens metrics, steering demo) and label-check/.

Every number is printed next to the value in the paper, with OK or DIFF. The script exits
with status 1 if any number differs.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "reproduce" / "inputs"
MODELS = ["qwen25-coder-7b", "deepseek-coder-6.7b", "codellama-7b", "llama31-8b", "starcoder2-7b"]
SPLITS = {"train": "train", "validation": "dev", "test": "test"}

results: list[tuple[str, str, str]] = []


def check(name: str, got, paper) -> None:
    got, paper = str(got), str(paper)
    results.append((name, got, paper))
    print(f"{'OK  ' if got == paper else 'DIFF'} {name}: {got}" + ("" if got == paper else f" (paper: {paper})"))


def half_up(x: float, nd: int = 1) -> float:
    """Round half away from zero, as the paper does (Python's round() rounds half to even)."""
    from decimal import ROUND_HALF_UP, Decimal

    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def pct(x: float, nd: int = 1) -> str:
    return f"{half_up(100 * x, nd):.{nd}f}"


def table(data: Path, name: str, split: str | None = None) -> pd.DataFrame:
    files = sorted((data / "data" / name).glob("*.parquet"))
    if split:
        files = [f for f in files if f.stem == split]
    return pd.concat([pd.read_parquet(f).assign(_split=f.stem) for f in files], ignore_index=True)


def quartiles(s: pd.Series) -> list[int]:
    """Quartiles as Python's statistics.quantiles computes them (method "exclusive")."""
    import numpy as np

    q = np.percentile(s.astype(float), [25, 50, 75], method="weibull")
    return [int(half_up(float(x), 0)) for x in q]


def iqr(s: pd.Series) -> str:
    q1, q2, q3 = quartiles(s)
    return f"{q2} ({q1}-{q3})"


# ----------------------------------------------------------------------------- sections


def counts(data: Path) -> None:
    m = json.loads((data / "manifest.json").read_text())["counts"]
    tot = {k: sum(v.values()) for k, v in m.items() if k != "envs"}
    check("repositories", tot["repositories"], 1051)
    check("targets (train/validation/test)", [m["targets"][s] for s in SPLITS], [4982, 279, 901])
    check("pairs", tot["pairs"], 8287)
    check("generations", tot["generations"], 72242)
    check("cases", tot["cases"], 21700)
    check("reference labels", tot["labels"], 47065)
    check("generation labels", tot["gen_labels"], 153701)
    check("decision/control states", tot["states"], 42921)
    check("attribute states", tot["attr_states"], 153634)
    check("all states", tot["states"] + tot["attr_states"], 196555)


def funnel(data: Path) -> None:
    recipes = pd.read_csv(ROOT / "study" / "build_recipes.csv")  # every licensed repo in a split
    status = pd.read_csv(INPUTS / "env_status.csv")  # how far each repository's environment got
    fails = pd.read_csv(ROOT / "study" / "env_failures.csv")  # logged failures with their cause
    rel = table(data, "repositories")
    cands = pd.read_csv(INPUTS / "candidates.csv.gz")
    m = recipes.merge(status, on="full_name", how="left")
    truthy = {True, "True", "true", 1}
    m["ok_fetch"] = m.fetched.isin(truthy)
    m["ok_build"] = m.ok_fetch & m.built.isin(truthy)
    m["ok_suite"] = m.ok_build & m.suite_outcome.isin(["passed", "tests_failed"])
    m["ok_cand"] = m.full_name.isin(set(cands.repo))  # candidates were extracted
    col = ["train", "pilot", "dev", "test"]
    released = {"train": set(rel.full_name[(rel._split == "train") & (rel.source != "pilot")]),
                "pilot": set(rel.full_name[rel.source == "pilot"]),
                "dev": set(rel.full_name[rel._split == "validation"]),
                "test": set(rel.full_name[rel._split == "test"])}  # fmt: skip
    paper = {"Licensed, in split": [976, 23, 45, 150, 1194],
             "Dependencies fetched": [958, 23, 44, 149, 1174],
             "Environment built": [941, 23, 44, 148, 1156],
             "Suite ran": [903, 22, 42, 143, 1110],
             "With a candidate": [885, 22, 41, 141, 1089],
             "Licence confirmed": [861, 22, 38, 130, 1051]}  # fmt: skip
    for label, flag in (("Licensed, in split", None), ("Dependencies fetched", "ok_fetch"),
                        ("Environment built", "ok_build"), ("Suite ran", "ok_suite"),
                        ("With a candidate", "ok_cand")):  # fmt: skip
        n = [int((m.split == k).sum() if flag is None else m[flag][m.split == k].sum()) for k in col]
        check(f"funnel: {label}", n + [sum(n)], paper[label])
    n = [len(released[k]) for k in col]
    check("funnel: Licence confirmed", n + [sum(n)], paper["Licence confirmed"])
    lost = [int((~m.ok_fetch).sum()), int((m.ok_fetch & ~m.ok_build).sum()),
            int((m.ok_build & ~m.ok_suite).sum())]  # fmt: skip
    check("repositories lost while fetching, installing, running the suite", lost, [20, 18, 46])
    c = cands[cands.repo.isin(set().union(*released.values()))]
    per = [int(c.repo.isin(released[k]).sum()) for k in col]
    check("funnel: candidates", per + [sum(per)], [152144, 2743, 5260, 25235, 185382])
    k = c.kind.value_counts()
    check("candidates: functions, methods, classes",
          [int(k.get("function", 0)), int(k.get("method", 0)), int(k.get("class", 0))],
          [118056, 60439, 6887])  # fmt: skip
    check("candidates: lines, median (IQR)", iqr(c.n_lines), "15 (8-28)")
    check("candidates: dependencies, median (IQR)", iqr(c.n_deps), "2 (1-4)")
    check("candidates: covering tests, median (IQR)", iqr(c.n_tests), "7 (2-20)")
    check("candidates: with docstring (%)", int(half_up(100 * c.has_docstring.mean(), 0)), 51)
    by = c.groupby("repo").size()
    check("candidates per repository, median (IQR)", iqr(by), "79 (30-207)")
    check("failures with a logged cause", len(fails), 74)
    cause = fails.cause.value_counts()
    check("environment failures by cause",
          [int(cause.get(c, 0)) for c in ("timeout", "resolve_offline", "module_not_found",
                                          "coverage_clash", "system_lib", "git_url_dep",
                                          "pytest_plugin_or_args", "other")],
          [18, 15, 12, 8, 3, 3, 2, 13])  # fmt: skip
    lic = pd.read_csv(ROOT / "study" / "noassertion_review.csv")
    check("licence review: read, kept, dropped",
          [len(lic), int((lic.decision == "keep").sum()), int((lic.decision != "keep").sum())],
          [96, 58, 38])  # fmt: skip


def repositories(data: Path) -> None:
    rel = table(data, "repositories")
    cands = pd.read_csv(INPUTS / "candidates.csv.gz")
    cands = cands[cands.repo.isin(set(rel.full_name))]
    rows = {"Python files": ("py_files", [14, 30, 69, 68732]),
            "Functions": ("n_functions", [65, 153, 348, 337775]),
            "Methods": ("n_methods", [15, 71, 206, 228280]),
            "Classes": ("n_classes", [8, 25, 69, 70218]),
            "Tests": ("tests", [57, 175, 532, 581103]),
            "Test files": ("test_file_count", [4, 12, 29, 28277]),
            "Suite runtime (s)": ("seconds", [14, 28, 62, 69176])}  # fmt: skip
    for label, (colname, paper) in rows.items():
        s = rel[colname].astype(float)
        check(f"repositories: {label}", quartiles(s) + [int(round(s.sum()))], paper)
    s = cands.groupby("repo").size()
    check("repositories: Candidates", quartiles(s) + [int(s.sum())], [30, 79, 207, 185382])
    for colname, paper in (("stars", [79, 139, 374]), ("contributors", [2, 3, 6])):
        check(f"repositories: {colname}",
              quartiles(rel[colname]), paper)  # fmt: skip
    py = rel.python.astype(str).value_counts()
    check("Python versions (3.13, 3.12, 3.11, 3.10)",
          [int(py.get(v, 0)) for v in ("3.13", "3.12", "3.11", "3.10")], [627, 404, 13, 7])  # fmt: skip
    lic = rel.license_spdx.value_counts()
    top = [int(lic.get(x, 0)) for x in ("MIT", "Apache-2.0", "AGPL-3.0", "GPL-3.0")]
    check("licences (MIT, Apache-2.0, AGPL-3.0, GPL-3.0, other)", top + [len(rel) - sum(top)],
          [729, 221, 40, 30, 31])  # fmt: skip
    created = pd.to_datetime(rel.created_at, utc=True)
    check("created (first, last month)", [created.min().strftime("%Y-%m"), created.max().strftime("%Y-%m")],
          ["2026-01", "2026-09"])  # fmt: skip


def outcomes(data: Path) -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from rg5.pilot.additions import outcome, syntax_kinds
    from rg5.study.rq1 import GROUP, killed

    targets = table(data, "targets", "train")
    pairs = table(data, "pairs")
    gens = table(data, "generations", "train")
    tg = {t["target_id"]: t for t in targets.to_dict("records")}
    rows = gens[gens.target_id.isin(tg)].to_dict("records")
    for r in rows:
        for k in ("decoding", "parts", "fim_per_method"):
            if isinstance(r.get(k), str) and r[k][:1] in "[{":
                r[k] = json.loads(r[k])
        if isinstance(r.get("token_ids"), str):
            r["token_ids"] = json.loads(r["token_ids"])
        for k in ("truncated", "repetition_loop", "in_generated_code", "raised_in_generated"):
            r[k] = bool(r[k]) if r.get(k) is not None and r[k] == r[k] else None
    ev = [r for r in rows if isinstance(r.get("outcome"), str)]
    check("training generations (5 x 4,982 minus 1 not generated)", len(rows), 24909)
    check("training generations with an outcome", len(ev), 24908)
    gmap = {r["gen_key"]: r for r in rows}
    sk = syntax_kinds(ev, tg, gmap)
    df = pd.DataFrame([{"model": r["model"],
                        "group": GROUP["killed" if killed(r) else outcome(r, sk)]} for r in ev])
    tab = pd.crosstab(df.group, df.model)[MODELS]
    share = 100 * tab / 4982
    paper = {"pass": [29.3, 28.2, 22.8, 25.0, 22.4],
             "wrong behaviour": [27.5, 27.6, 26.7, 27.0, 25.8],
             "crash in generated code": [26.6, 29.2, 31.8, 30.8, 28.4],
             "interface mismatch": [13.1, 12.4, 13.3, 13.2, 12.3],
             "syntax": [0.8, 0.4, 0.8, 1.4, 2.1]}  # fmt: skip
    for g, p in paper.items():
        check(f"outcomes: {g} (%)", [half_up(float(x)) for x in share.loc[g]], p)
    nocode = share.reindex(["no code", "degenerate"]).fillna(0).sum()
    check("outcomes: no code, degenerate (%)", [half_up(float(x)) for x in nocode[MODELS]],
          [1.2, 0.8, 3.1, 1.1, 7.9])  # fmt: skip
    cases = table(data, "cases", "train")
    check("cases (training split)", len(cases), 17586)
    tok = cases[cases.track == "token"]
    check("cases: token / divergence", [len(tok), int((cases.track == "divergence").sum())], [7593, 9993])
    for cls, p in (("name", [660, 691, 817, 760, 805]), ("call", [265, 307, 301, 314, 272]),
                   ("value", [395, 450, 469, 455, 373]), ("syntax", [41, 21, 41, 67, 89])):  # fmt: skip
        n = tok[tok.error_class == cls].model.value_counts()
        check(f"cases: token {cls}", [int(n.get(m, 0)) for m in MODELS], p)
    n = cases[cases.track == "divergence"].model.value_counts()
    check("cases: divergence", [int(n.get(m, 0)) for m in MODELS], [2026, 1997, 2005, 2016, 1949])
    check("cases with a matched control", int(cases.control.notna().sum()), 17434)
    check("cases in dev, test", [len(table(data, "cases", "validation")), len(table(data, "cases", "test"))],
          [963, 3151])  # fmt: skip
    # pairs: pass rates on the originals and each edit
    allgens = table(data, "generations")
    with_pairs = set(pairs.pair_of)
    out = {}
    orig = allgens[allgens.target_id.isin(with_pairs)]
    out["original"] = orig
    for e in ("remove", "distractor", "rename"):
        ids = set(pairs.target_id[pairs.edit == e])
        out[e] = allgens[allgens.target_id.isin(ids)]
    check("pairs: targets with pairs", len(with_pairs), 3093)
    check("pairs: removals, distractors, renames",
          [int((pairs.edit == e).sum()) for e in ("remove", "distractor", "rename")], [3093, 3093, 2101])  # fmt: skip
    check("pair generations (remove, distractor, rename)",
          [len(out[e]) for e in ("remove", "distractor", "rename")], [15464, 15464, 10505])  # fmt: skip
    check("pass rate: original, removed, distractor, renamed (%)",
          [pct((out[e].outcome == "pass").sum() / len(out[e])) for e in ("original", "remove", "distractor", "rename")],
          ["22.1", "18.4", "21.6", "21.8"])  # fmt: skip


def labels(data: Path) -> None:
    st = Counter()
    for f in sorted((INPUTS / "labels").glob("*.stats.json")):
        st.update(json.loads(f.read_text()))
    check("reference labels: decided reads", st["decidable"], 47313)
    check("reference labels: wrong 'missing' (self, other)",
          [st["false_missing"], st["false_missing:self"], st["false_missing"] - st["false_missing:self"]],
          [248, 222, 26])  # fmt: skip
    check("reference labels: wrong 'missing' (%)", pct(st["false_missing"] / st["decidable"]), "0.5")
    lab = table(data, "labels")
    check("reference labels: released", len(lab), 47065)
    site = lab.site.value_counts(normalize=True)
    check("reference labels: same file, other file, stdlib (%)",
          [round(100 * site.get(s, 0)) for s in ("same_file", "other_file", "stdlib")], [75, 6, 18])  # fmt: skip
    gl = table(data, "gen_labels")
    miss = int((gl.label == 0).sum())
    check("generation labels: missing", [miss, pct(miss / len(gl))], [3876, "2.5"])


def replay(data: Path) -> None:
    s = table(data, "states", "train")
    seq = s.drop_duplicates(["model", "gen_key"]).groupby("model").seq_agreement.mean()
    check("replay agreement, generated positions (%, min-max)",
          [pct(seq.min(), 2), pct(seq.max(), 2)], ["99.66", "99.85"])  # fmt: skip
    tok = s.groupby("model").replay_agrees.mean()
    check("replay agreement, decision and control tokens (%, min-max)",
          [pct(tok.min()), pct(tok.max())], ["98.7", "99.2"])  # fmt: skip
    check("training-split states", len(s), 35016)


def lenses() -> None:
    paper = {"qwen25-coder-7b": [10.67, 2.03, 14.21, 2.87],
             "deepseek-coder-6.7b": [7.02, 1.19, 9.42, 2.13],
             "codellama-7b": [5.43, 1.09, 8.18, 2.08],
             "starcoder2-7b": [6.12, 1.20, 8.83, 1.98],
             "llama31-8b": [9.06, 1.67, 12.31, 2.82]}  # fmt: skip
    for m, p in paper.items():
        d = json.loads((INPUTS / "lenses" / f"{m}_lens.json").read_text())
        lo, tu = d["val_kl_logit_lens"], d["val_kl_tuned_lens"]
        k = d["n_layers"] // 3
        got = [sum(lo) / len(lo), sum(tu) / len(tu), sum(lo[:k]) / k, sum(tu[:k]) / k]
        check(f"lens KL {m} (all logit, all tuned, first third logit, tuned)",
              [f"{x:.2f}" for x in got], [f"{x:.2f}" for x in p])  # fmt: skip
        check(f"lens {m}: train/val repositories", [d["train_repos"], d["val_repos"]], [912, 40])


def label_check() -> None:
    lc = ROOT / "label-check"
    a = json.loads(subprocess.run([sys.executable, str(lc / "agreement.py"),
                                   str(lc / "label_check_rater_A_annotated.xlsx"),
                                   str(lc / "label_check_rater_B_annotated.xlsx"),
                                   str(lc / "label_check_key.csv")],
                                  capture_output=True, text=True, check=True).stdout)  # fmt: skip
    k3, kd = a["kappa_3cat"], a["kappa_decided"]
    check("label check: kappa over three answers [CI]", [f"{k3['kappa']:.2f}"] + [f"{x:.2f}" for x in k3["ci95"]],
          ["0.77", "0.70", "0.83"])  # fmt: skip
    check("label check: kappa on decided reads, n [CI]",
          [f"{kd['kappa']:.2f}", kd["n"]] + [f"{x:.2f}" for x in kd["ci95"]], ["0.88", 261, "0.82", "0.93"])  # fmt: skip
    w = a["weighted_kappa_ordinal"]
    check("label check: weighted kappa [CI]", [f"{w['kappa']:.2f}"] + [f"{x:.2f}" for x in w["ci95"]],
          ["0.82", "0.76", "0.87"])  # fmt: skip
    check("label check: disagreements", len(a["disagreements"]), 35)
    f = json.loads(subprocess.run([sys.executable, str(lc / "final_precision.py"),
                                   str(lc / "label_check_rater_A_annotated.xlsx"),
                                   str(lc / "label_check_adjudicated.xlsx"),
                                   str(lc / "label_check_key_v2.csv")],
                                  capture_output=True, text=True, check=True).stdout)  # fmt: skip
    o, n = f["first_rules"], f["fixed_rules"]
    check("label check, first rules: missing, exists correct",
          [f"{o['missing']['all']['correct']}/{o['missing']['all']['n']}",
           f"{o['exists']['all']['correct']}/{o['exists']['all']['n']}"], ["144/200", "77/80"])  # fmt: skip
    for name, paper in (("missing", ["144/159", "90.6", "85.0", "94.2"]),
                        ("exists", ["118/121", "97.5", "93.0", "99.2"])):  # fmt: skip
        x = n[name]["all"]
        check(f"label check, fixed rules: {name} precision [Wilson CI]",
              [f"{x['correct']}/{x['n']}", pct(x["precision"])] + [pct(c) for c in x["ci95"]], paper)  # fmt: skip


def pair_checks() -> None:
    p = pd.read_csv(INPUTS / "pairs_check.csv")
    r = p[(p.edit == "rename") & p.diff_ok.astype(str).str.lower().isin(["true", "1"])]
    check("renames: tested, rejected by the test check", [len(r), int((r.released == 0).sum())], [2143, 17])


def steering() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from scipy.stats import binomtest

    d = INPUTS / "steer_demo"
    ev = pd.read_json(d / "evals.jsonl.gz", lines=True)
    gens = pd.read_json(d / "generations.jsonl.gz", lines=True)
    arms = {"detect_a0": "control", "ungated_a1": "1", "ungated_a2": "2", "ungated_a4": "4"}
    ev["arm"] = ev.condition.str.removeprefix("demo_").map(arms)
    gens["arm"] = gens.condition.str.removeprefix("demo_").map(arms)
    passed = ev.pivot_table(index="target_id", columns="arm", values="outcome",
                            aggfunc=lambda s: (s == "pass").any())  # fmt: skip
    code = gens.pivot_table(index="target_id", columns="arm", values="completion", aggfunc="first")
    check("steering: targets", len(passed), 433)
    check("steering: control pass rate (%)", pct(passed["control"].mean()), "22.6")
    changed, fixed, broke, ps, names = [], [], [], [], []
    for a in ("1", "2", "4"):
        changed.append(int((code[a] != code["control"]).sum()))
        f = int((passed[a] & ~passed["control"]).sum())
        b = int((~passed[a] & passed["control"]).sum())
        fixed.append(f)
        broke.append(b)
        ps.append(binomtest(f, f + b, 0.5).pvalue if f + b else 1.0)
        ev_a = gens[gens.arm == a].steer_events
        names.append(int(sum(sum(1 for e in evs if e.get("changed")) for evs in ev_a)))
    check("steering: code changed (1, 2, 4 gaps)", changed, [161, 199, 261])
    check("steering: emitted name changed", names, [127, 250, 559])
    check("steering: fixed", fixed, [1, 2, 2])
    check("steering: broken", broke, [3, 2, 9])
    def fmt(x):  # half-up, as in the paper
        return f"{x + 1e-9:.2f}"

    check("steering: exact McNemar p", [fmt(x) for x in ps], ["0.63", "1.00", "0.07"])
    order = sorted(range(3), key=lambda i: ps[i])
    holm, run = [0.0] * 3, 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (3 - r) * ps[i]))
        holm[i] = run
    check("steering: Holm-adjusted p", [fmt(x) for x in holm], ["1.00", "1.00", "0.20"])


def learnability(probe_dir: Path) -> None:
    paper = {"qwen25-coder-7b": "0.88", "llama31-8b": "0.89", "deepseek-coder-6.7b": "0.90",
             "codellama-7b": "0.91", "starcoder2-7b": "0.92"}  # fmt: skip
    for m, p in paper.items():
        d = json.loads((probe_dir / f"{m}_attr_probe.json").read_text())
        check(f"probe AUROC {m}", f"{d['probe_auroc_nested']:.2f}", p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True, help="local copy of the release")
    ap.add_argument("--probe-dir", type=Path, help="output of reproduce/learnability.sh")
    a = ap.parse_args()
    for title, fn in (("Counts", lambda: counts(a.data)), ("Repository funnel", lambda: funnel(a.data)),
                      ("Repositories", lambda: repositories(a.data)), ("Outcomes and pairs", lambda: outcomes(a.data)),
                      ("Labels", lambda: labels(a.data)), ("Replay fidelity", lambda: replay(a.data)),
                      ("Lens quality", lenses), ("Label check", label_check), ("Pair validity", pair_checks),
                      ("Steering example", steering)):  # fmt: skip
        print(f"\n== {title}")
        fn()
    if a.probe_dir:
        print("\n== Learnability")
        learnability(a.probe_dir)
    bad = [r for r in results if r[1] != r[2]]
    print(f"\n{len(results) - len(bad)} of {len(results)} numbers match the paper.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
