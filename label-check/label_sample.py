"""Stratified sample of generation labels for a two-rater check (base kind x label)."""
import csv, json, random, sys, textwrap
labels, evals, targets, out = sys.argv[1:5]
PER = {0: 50, 1: 20}  # per base kind: missing 50 (4 x 50 = 200), exists 20 (4 x 20 = 80)
rows = [json.loads(l) for l in open(labels)]
ev = {}
for l in open(evals):
    e = json.loads(l)
    if e.get("generated"):
        ev[e["gen_key"]] = e["generated"]
tg = {}
for l in open(targets):
    t = json.loads(l)
    tg[t["target_id"]] = t
rng = random.Random(20261125)
cells = {}
for r in rows:
    if r["gen_key"] in ev and r["label"] in (0, 1):
        cells.setdefault((r["base_kind"], r["label"]), []).append(r)
pick = []
for k in sorted(cells):
    c = cells[k]
    rng.shuffle(c)
    pick += c[:PER[k[1]]]
rng.shuffle(pick)
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["item", "repo", "snapshot_url", "file", "target", "model", "attribute",
                "line_in_generated_code", "context_lines", "rater_exists (yes/no/unsure)",
                "rater_note", "_label", "_base_kind"])
    for i, r in enumerate(pick, 1):
        code = textwrap.dedent(ev[r["gen_key"]]).splitlines()
        li = r["line_index"]
        line = code[li] if li < len(code) else ""
        ctx = "\n".join(code[max(0, li - 3): li + 2])
        t = tg[r["target_id"]]
        w.writerow([i, r["repo"], f"https://github.com/{r['repo']}/tree/{t['snapshot_sha']}",
                    t["file"], t["qualname"], r["model"], r["attr"], line, ctx, "", "",
                    r["label"], r["base_kind"]])
print({k: min(len(v), PER[k[1]]) for k, v in sorted(cells.items())}, len(pick))
