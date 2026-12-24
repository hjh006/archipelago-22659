"""Regression probes for the rubric itself. Run as python3 -B -m tests.gate_regression."""
from pathlib import Path
import shutil
import tempfile

from verify import grade, integrity
from .engine import ROOT


def check(label, change):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        answer = Path(tmp)/"answer"
        shutil.copytree(ROOT/"solution", answer)
        change(answer)
        result = grade(answer, "probe")
        print(label, "score", result["total"], "exit", result["exit_code"],
              "reasons", result["blockers"], "mutations", len(result["unit_tests"]["killed"]))
        return result


def inherited(folder):
    path = folder/"planner.py"
    parent = path.read_text(encoding="utf-8").replace("class Planner:", "class Parent:")
    path.write_text(parent+"\n\nclass Planner(Parent):\n    pass\n", encoding="utf-8")


def empty_tests(folder):
    (folder/"test_candidate.py").write_text(
        "import unittest\n\nclass Empty(unittest.TestCase):\n    def test_noop(self):\n        pass\n",
        encoding="utf-8")


def empty_design(folder):
    (folder/"DESIGN.md").write_text("   \n\t  \n", encoding="utf-8")


def no_mutation(folder):
    (folder/"test_candidate.py").write_text(
        "import unittest\nfrom table import Table\n\n\nclass Probe(unittest.TestCase):\n"
        "    def test_empty(self):\n        self.assertEqual(Table().read(-1, 7), [])\n",
        encoding="utf-8")


def main():
    integrity()
    parent = check("inherited interface", inherited)
    if not parent["inspection"]["documented_interface"] or parent["scores"]["code_quality"] != 15:
        raise RuntimeError("callable inherited interface was not recognized")
    nop = check("pass only", empty_tests)
    if not nop["exit_code"] or "test suite failed or empty" not in nop["blockers"]:
        raise RuntimeError("pass-only answer accepted")
    blank = check("blank design", empty_design)
    if not blank["exit_code"] or "empty design" not in blank["blockers"]:
        raise RuntimeError("blank design accepted")
    weak = check("real empty-table assertion, automated checks only", no_mutation)
    if weak["unit_tests"]["killed"] or not weak["unit_tests"]["passed"] or weak["exit_code"]:
        raise RuntimeError("nonempty no-kill probe failed, inspect the performance gates")
    print("Manual coverage review still required for the one-assertion probe.")
    integrity()
    print("grader regressions OK")


if __name__ == "__main__":
    main()
