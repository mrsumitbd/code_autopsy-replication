"""Agreement between the two raters and precision of the automatic labels.

    python agreement.py label_check_rater_A_annotated.xlsx \
        label_check_rater_B_annotated.xlsx label_check_key.csv > agreement.json

Cohen's kappa over yes / no / unsure, and over the items both raters decided (yes / no);
linearly weighted kappa treating no < unsure < yes as ordinal; 95% CIs for each from a
bootstrap over items stratified by sampling stratum (base kind x automatic label, 2,000
resamples).
Precision of each automatic label on the items where both raters gave the same yes / no
answer, with Wilson 95% intervals, overall and per base kind.
"""
import collections, csv, json, math, sys

import openpyxl


def load(path):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    out = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        out[int(r[0])] = (str(r[10]).strip().lower() if r[10] else None)
    return out


def kappa(pairs, cats):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca = collections.Counter(a for a, _ in pairs)
    cb = collections.Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in cats) / n / n
    return {"n": n, "observed": round(po, 4), "expected": round(pe, 4),
            "kappa": round((po - pe) / (1 - pe), 4)}


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"n": n, "correct": k, "precision": round(p, 4), "ci95": [round(c - h, 4), round(c + h, 4)]}


def weighted_kappa(pairs, order=("no", "unsure", "yes")):
    """Cohen's kappa with linear disagreement weights |i - j| / (k - 1)."""
    k, n = len(order), len(pairs)
    idx = {c: i for i, c in enumerate(order)}
    ca = collections.Counter(a for a, _ in pairs)
    cb = collections.Counter(b for _, b in pairs)
    do = sum(abs(idx[a] - idx[b]) for a, b in pairs) / (k - 1) / n
    de = sum(ca[x] * cb[y] * abs(idx[x] - idx[y]) for x in order for y in order) / (k - 1) / n / n
    return {"n": n, "kappa": round(1 - do / de, 4)}


def boot_ci(items, strata, stat, n_boot=2000, seed=0):
    import random
    rng = random.Random(seed)
    by = collections.defaultdict(list)
    for i in items:
        by[strata[i]].append(i)
    vals = []
    for _ in range(n_boot):
        pick = [rng.choice(v) for v in by.values() for _ in v]
        try:
            vals.append(stat(pick))
        except ZeroDivisionError:
            pass
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)]


a, b, key_path = sys.argv[1:4]
A, B = load(a), load(b)
key = {int(r["item"]): (int(r["automatic_label"]), r["base_kind"]) for r in csv.DictReader(open(key_path))}
items = sorted(key)
res = {"kappa_3cat": kappa([(A[i], B[i]) for i in items], ["yes", "no", "unsure"]),
       "kappa_decided": kappa([(A[i], B[i]) for i in items if "unsure" not in (A[i], B[i])], ["yes", "no"]),
       "weighted_kappa_ordinal": weighted_kappa([(A[i], B[i]) for i in items]),
       "pairs": {f"{x}/{y}": n for (x, y), n in collections.Counter((A[i], B[i]) for i in items).items()}}
agree = [i for i in items if A[i] == B[i] and A[i] in ("yes", "no")]
for lab, ans, name in ((0, "no", "missing"), (1, "yes", "exists")):
    its = [i for i in agree if key[i][0] == lab]
    res[name] = {"all": wilson(sum(A[i] == ans for i in its), len(its))}
    for bk in ("self", "class", "repo_module", "stdlib"):
        it2 = [i for i in its if key[i][1] == bk]
        res[name][bk] = wilson(sum(A[i] == ans for i in it2), len(it2))
strata = {i: (key[i][1], key[i][0]) for i in items}
res["kappa_3cat"]["ci95"] = boot_ci(items, strata, lambda its: kappa(
    [(A[i], B[i]) for i in its], ["yes", "no", "unsure"])["kappa"])
dec = [i for i in items if "unsure" not in (A[i], B[i])]
res["kappa_decided"]["ci95"] = boot_ci(dec, strata, lambda its: kappa(
    [(A[i], B[i]) for i in its], ["yes", "no"])["kappa"])
res["weighted_kappa_ordinal"]["ci95"] = boot_ci(items, strata, lambda its: weighted_kappa(
    [(A[i], B[i]) for i in its])["kappa"])
res["disagreements"] = [i for i in items if A[i] != B[i]]
print(json.dumps(res, indent=1))
