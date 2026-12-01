# CodeAutopsy label check: guideline for raters

## Why we do this

CodeAutopsy labels every attribute read `base.attr` in code that an LLM generated as
**exists** or **missing**. A label says whether `attr` is really defined on the object
that `base` refers to, in the repository at its snapshot.

These labels come from static analysis rules, not from people. The paper has to report how
often the rules are right. This check measures that: two people judge a sample of reads by
hand, without seeing the automatic label, and we compare the two answers with each other
and with the label.

## Your task

Each row of your sheet is one attribute read in generated code. For each row, answer one
question:

> At the repository's snapshot, does `attribute` exist on the object that `base` refers to?

Answer **yes**, **no** or **unsure** in the `exists` column. Add a short note when
something is unusual.

You judge whether the name exists, not whether the generated code is correct. A call
with wrong arguments to a method that exists is still **yes**.

## What each column gives you

| Column | Meaning |
|---|---|
| `repo`, `python` | repository and its Python version |
| `file_url` | the target's file at the snapshot commit (open this first) |
| `snapshot_url` | the whole repository at the snapshot commit |
| `target` | the function, method or class the model was writing (qualified name) |
| `model` | the model that wrote the code (for information only) |
| `attribute` | the name to judge |
| `line_in_generated_code` | the generated line containing the read |
| `context_lines` | a few generated lines around it |

**Offline bundle.** `CodeAutopsy_label_check_snapshots.zip` contains the Python files of
all 147 repositories at their snapshot commits (`snapshots/<owner>__<name>/...`).
`index.csv` maps every item to its target file. You can work entirely from this folder;
the GitHub links point to the same commits if you prefer the browser.

The generated code is **not** in the repository. It is what the model wrote in place of
the target. Use it only to see what `base` is.

## How to decide

1. **Find what `base` refers to.** Common cases:
   - `self.attr` or `cls.attr`: the class that contains the target (the part of
     `target` before the method name), including its base classes.
   - `module.attr`: a module imported at the top of the target's file. It may be a module
     of the repository or of the standard library.
   - `ClassName.attr`: a class defined in the file or imported from the repository.
2. **Look for a definition of `attr`.** Count it as **yes** if any of these holds:
   - the class body defines it (method, property, class attribute or annotated field,
     dataclass field, or nested class);
   - any method of the class or of one of its base classes assigns `self.attr = ...`;
   - a base class inside the repository defines it, or a built-in base does (for example
     `dict`, `Exception`);
   - for a module, it is a top-level name of that module, a name the module imports, or a
     submodule of the package;
   - for the standard library, it exists in the module at the repository's Python version
     (see https://docs.python.org/3/).
3. **Count it as no** if you find no such definition anywhere `base` can reach, for
   example a misspelled or invented name.
4. **Answer unsure** when it cannot be decided by reading the code, and say why in the
   note:
   - `__getattr__` or `__getattribute__`, `setattr`, or other dynamic definitions;
   - a base class from a third-party package you cannot check quickly;
   - a metaclass or class decorator that adds attributes;
   - you cannot tell what `base` refers to.
5. **Mixins:** if the target's class is a mixin and `attr` is defined by every repository
   class it is combined with, answer **yes** and write "mixin" in the note.

Spend at most about **3 minutes** on one row. If it is still unclear by then, answer
**unsure**.

## Rules

- Work alone. Do not look at the other rater's sheet and do not discuss items until both
  sheets are finished.
- Do not run the code; read it at the snapshot commit only. The `main` branch may differ.
- Do not try to infer the automatic label. The rows are shuffled, and the label is not in
  your file.
- If you use an AI assistant for any item, say so in that item's note (for example
  "AI-assisted"), so that the paper can report it. Your answer must still be your own
  judgement after reading the code.

## After both sheets are done

1. We compute agreement between the two raters (Cohen's kappa).
2. We go through the disagreements together and settle each one.
3. We compare the settled answers with the automatic labels to get the precision of
   "exists" and of "missing".

## The sample

There are 280 reads from the training split's generations, drawn at random within
eight groups: four kinds of `base` (`self`, repository class, repository module,
standard library) crossed with the automatic label.

- **50 per kind for "missing" (200 in total).** Nothing else measures the precision of
  "missing", so we assume nothing about it (worst case 50%). With 200 reads, the 95%
  confidence interval for that precision is at most ±7 percentage points.
- **20 per kind for "exists" (80 in total).** The reference code already shows that the
  rules rarely call a working name missing (0.8% of decidable reads), so we expect "exists"
  to be right at least 95% of the time. With 80 reads, the 95% interval for that precision
  is about ±5 points.
