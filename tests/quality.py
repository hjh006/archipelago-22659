"""File, style and regression checks against disposable copies only."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .engine import ROOT, implementation

FILES = {"planner.py", "table.py", "test_smoke.py", "test_candidate.py", "DESIGN.md"}
HARNESS = """
import ast, dis, inspect, io, json, sys, textwrap, unittest


def obvious_noop(test):
    name = getattr(test, "_testMethodName", "")
    fn = getattr(test, "_testFunc", None) or getattr(test, name, None)
    if fn is None or not hasattr(fn, "__code__"):
        return False  # Unknown custom loader or callable. Review it separately.
    skip = {"CACHE", "COPY_FREE_VARS", "NOP", "RESUME", "LOAD_CONST",
            "RETURN_CONST", "RETURN_VALUE", "EXTENDED_ARG"}
    if all(i.opname in skip for i in dis.get_instructions(fn)):
        return True
    try:
        body = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0].body
    except (OSError, TypeError, SyntaxError, AttributeError, IndexError):
        return False
    for stmt in body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, (ast.Expr, ast.Return)):
            value = stmt.value
            if value is None or isinstance(value, ast.Constant):
                continue
            if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                    and value.func.attr in {"assertTrue", "assertFalse", "assertEqual",
                                            "assertIs", "assertIsNone", "assertIsNotNone"}
                    and not value.keywords and all(isinstance(a, ast.Constant) for a in value.args)):
                continue
        if isinstance(stmt, ast.Assert) and isinstance(stmt.test, ast.Constant):
            continue
        return False
    return True


class Evidence(unittest.TextTestResult):
    count = 0

    def addSuccess(self, test):
        if not obvious_noop(test):
            self.count += 1
        super().addSuccess(test)


suite = unittest.defaultTestLoader.discover(".", pattern=sys.argv[1])
r = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Evidence).run(suite)
print(json.dumps({"ran": r.testsRun, "nontrivial_successes": r.count, "failed": len(r.failures), "errors": len(r.errors),
                  "skipped": len(r.skipped), "ok": r.wasSuccessful()}, sort_keys=True))
sys.exit(0 if r.wasSuccessful() and r.testsRun > len(r.skipped) else 1)
"""

# Alter a disposable copy of the fixed layer. The candidate tests alone must
# distinguish the fault; an import error or a crash does not earn credit.
MUTATIONS = {
    "right_inclusion": ("hi + int(right)", "hi"),
    "drop_tombstones": ("if start <= key < stop and", "if value is not None and start <= key < stop and"),
    "ignore_later_updates": ("removed, added = tuple(removed), tuple(added)",
                             "if self._data:\n            return\n        removed, added = tuple(removed), tuple(added)"),
    "always_open": ("for sid in self._planner.overlap(start, stop):", "for sid in self._data:"),
}


def inspection(folder):
    names = {p.relative_to(folder).as_posix() for p in folder.rglob("*")
             if p.is_symlink() or not p.is_file() or p.suffix != ".pyc" or p.parent.name != "__pycache__"}
    names.discard("__pycache__")
    required = FILES - {"test_candidate.py", "DESIGN.md"} if folder == ROOT/"starter" else FILES
    exact = names == required and all((folder/f).is_file() and not (folder/f).is_symlink()
                                      for f in required)
    if not exact:
        raise ValueError("working copy does not match the required file set")
    fixed = ("table.py", "test_smoke.py")
    if any((folder/f).read_bytes() != (ROOT/"starter"/f).read_bytes() for f in fixed):
        raise ValueError("read-only file changed")
    code = (folder/"planner.py").read_text(encoding="utf-8")
    scoped = required == FILES and code != (ROOT/"starter/planner.py").read_text(encoding="utf-8")
    clean = True
    for f in required:
        if f.endswith(".py"):
            body = (folder/f).read_text(encoding="utf-8")
            compile(body, f, "exec")
            clean &= body.endswith("\n") and all(line == line.rstrip() and "\t" not in line
                                                  for line in body.splitlines())
    # Python protocol lookup includes inherited methods and dynamically bound callables.
    with implementation(folder) as table:
        instance = table.Planner()
        usable = all(callable(getattr(instance, method, None)) for method in ("update", "overlap"))
    design = (folder/"DESIGN.md").read_text(encoding="utf-8-sig").strip() if required == FILES else ""
    present = any(c.isalnum() for c in design)
    return {"scope": scoped, "style": clean, "interface_callable": usable,
            "design_present": present,
            "documented_interface": scoped and usable and present and len(design) >= 80}


def unit(folder, pattern, mutation=None):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        dst = Path(tmp)
        for name in FILES:
            if (folder/name).is_file():
                shutil.copyfile(folder/name, dst/name)
        if mutation:
            file = dst/"table.py"
            before, after = MUTATIONS[mutation]
            body = file.read_text(encoding="utf-8")
            if body.count(before) != 1:
                raise RuntimeError("mutation anchor mismatch")
            file.write_text(body.replace(before, after), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", "-c", HARNESS, pattern], cwd=dst,
                                capture_output=True, text=True, timeout=15)
    result_row = json.loads(result.stdout.strip().splitlines()[-1])
    result_row["exit_code"] = result.returncode
    return result_row


def test_evidence(folder):
    all_tests = unit(folder, "test*.py")
    if folder == ROOT/"starter":
        return {"suite": all_tests, "passed": all_tests["exit_code"] == 0, "killed": []}
    answer = unit(folder, "test_candidate.py")
    passed = all_tests["exit_code"] == answer["exit_code"] == 0 and answer["nontrivial_successes"] > 0
    flaws = {name: unit(folder, "test_candidate.py", name) for name in MUTATIONS} if passed else {}
    killed = [name for name, row in flaws.items() if row["exit_code"] == 1 and row["failed"] > 0]
    return {"suite": all_tests, "candidate": answer, "mutants": flaws, "passed": passed,
            "killed": killed}
