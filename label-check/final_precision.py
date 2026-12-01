"""Precision of the automatic labels against the raters' final answers.

    python final_precision.py label_check_rater_A_annotated.xlsx \
        label_check_adjudicated.xlsx label_check_key_v2.csv > final_precision.json

Final answer per item: the adjudicated answer where the raters met (disagreements and
re-judged rows), else the answer both gave in the first round. label_check_key_v2.csv has the
label of each item under the first rules (old_label) and the fixed rules (new_label; empty
when the fixed rules leave the read undecided). Wilson 95% intervals.
"""
import csv, json, math, sys

import openpyxl


def answers(path, col):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    return {int(r[0]): str(r[col] or "").strip().lower() for r in list(ws.iter_rows(values_only=True))[1:]}


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"n": n, "correct": k, "precision": round(p, 4), "ci95": [round(c - h, 4), round(c + h, 4)]}


first, adj_path, key_path = sys.argv[1:4]
final = answers(first, 10) | answers(adj_path, 15)
key = {int(r["item"]): r for r in csv.DictReader(open(key_path))}
res = {"undecided": sum(final[i] not in ("yes", "no") for i in key)}
for rules, col in (("first_rules", "old_label"), ("fixed_rules", "new_label")):
    res[rules] = {}
    for lab, ans, name in (("0", "no", "missing"), ("1", "yes", "exists")):
        its = [i for i in key if key[i][col] == lab and final[i] in ("yes", "no")]
        res[rules][name] = {"all": wilson(sum(final[i] == ans for i in its), len(its))}
        for bk in ("self", "class", "repo_module", "stdlib"):
            it2 = [i for i in its if key[i]["base_kind"] == bk]
            res[rules][name][bk] = wilson(sum(final[i] == ans for i in it2), len(it2))
print(json.dumps(res, indent=1))
