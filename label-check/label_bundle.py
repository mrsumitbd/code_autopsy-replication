"""Offline bundle for the label check: every .py file of each sampled repository at its
snapshot (from the checkout tars), plus an index from item to the target file."""
import csv, os, sys, tarfile, zipfile
sample, src, out = sys.argv[1:4]
rows = list(csv.DictReader(open(sample)))
repos = sorted({r["repo"] for r in rows})
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for repo in repos:
        name = repo.replace("/", "__")
        tar = os.path.join(src, name + ".tar")
        if not os.path.exists(tar):
            print("missing", repo); continue
        with tarfile.open(tar) as tf:
            for m in tf.getmembers():
                if m.isfile() and m.name.endswith((".py", ".pyi")) and m.name.startswith(name + "/"):
                    f = tf.extractfile(m)
                    if f is not None and m.size < 2_000_000:
                        z.writestr("snapshots/" + m.name, f.read())
    idx = ["item,repo,target,target_file_in_bundle\n"]
    for r in sorted(rows, key=lambda r: int(r["item"])):
        idx.append(f'{r["item"]},{r["repo"]},{r["target"]},snapshots/{r["repo"].replace("/", "__")}/{r["file"]}\n')
    z.writestr("index.csv", "".join(idx))
    z.writestr("README.txt", "Each folder under snapshots/ holds the Python files of one repository at the "
               "snapshot commit used by CodeAutopsy. index.csv maps every item of the rating sheet "
               "to its target file. The generated code itself is in the rating sheet, not here.\n")
print("repos", len(repos))
