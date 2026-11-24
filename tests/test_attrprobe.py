from pathlib import Path

from rg5.rq1.attrprobe import RepoIndex, label_target

BASE = """
import os
import json as js
from pkg import util


class Base:
    LIMIT = 3

    def helper(self):
        self.cache = {}


class Ext(SomethingExternal):
    pass


class Store(Base):
    def __init__(self):
        self.items = []

    def add(self, x):
        pass
"""


def _repo(tmp: Path) -> RepoIndex:
    (tmp / "pkg").mkdir()
    (tmp / "pkg" / "__init__.py").write_text("")
    (tmp / "pkg" / "util.py").write_text("def slugify(s):\n    return s\nVERSION = 1\n")
    (tmp / "mod.py").write_text(BASE)
    return RepoIndex(tmp)


def _labels(tmp, qualname, code):
    t = {"file": "mod.py", "qualname": qualname}
    return {(r["attr"]): (r["base_kind"], r["label"]) for r in label_target(_repo(tmp), t, code)}


def test_self_attributes_through_repo_base(tmp_path):
    code = (
        "def add(self, x):\n    self.items.append(x)\n    self.cache.clear()\n"
        "    self.LIMIT\n    self.missing_one()\n"
    )
    got = _labels(tmp_path, "Store.add", code)
    assert got["items"] == ("self", 1)
    assert got["cache"] == ("self", 1)  # assigned in a base-class method
    assert got["LIMIT"] == ("self", 1)
    assert got["missing_one"] == ("self", 0)
    assert got["append"][1] is None  # list attribute on an untyped value: unknown


def test_modules_and_external_bases(tmp_path):
    got = _labels(tmp_path, "f", "def f():\n    os.path\n    os.nope\n    util.slugify\n"
                  "    util.nothere\n    js.loads\n")  # fmt: skip
    assert got["path"] == ("stdlib", 1) and got["nope"] == ("stdlib", 0)
    assert got["slugify"] == ("repo_module", 1) and got["nothere"] == ("repo_module", 0)
    assert got["loads"] == ("stdlib", 1)


def test_unknown_when_base_is_external(tmp_path):
    (tmp_path / "x").mkdir()
    got = _labels(tmp_path, "Ext.go", "def go(self):\n    self.anything\n")
    assert got["anything"] == ("self", None)
