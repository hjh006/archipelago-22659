"""Independent arithmetic audit of captured evidence and additional traces."""
from __future__ import annotations

import hashlib
import json
import statistics
import sys

sys.dont_write_bytecode = True
from tests.cases import random_trace
from tests.engine import ROOT, implementation, run_case

EVIDENCE = ROOT / "evidence"
FIELDS = ("short_ns", "wide_ns", "apply_ns", "index_ns", "index_entries",
          "total_ns", "short_touches", "wide_touches")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inspect_pair(data, label, log=None):
    kinds = [kind for epoch in data["epochs"] for kind, _ in epoch["queries"]]
    require(kinds.count("short") == 192 and kinds.count("wide") == 4, "workload size")
    require(data["seed"] == 734571 and len(data["epochs"]) == 5, "seed/epochs")
    require(data["order_including_warmup"] == [[label, "starter"], ["starter", label]]*4,
            "order does not alternate")
    for name in ("starter", label):
        rounds = data["rounds"][name]
        require(len(rounds) == 7, "round count")
        for k, row in enumerate(rounds, 1):
            require(len(row["updates"]) == 5 and len(row["reads"]) == 196, "trace length")
            for j, field in enumerate(("apply_ns", "index_ns", "index_entries")):
                require(row[field] == sum(u[j] for u in row["updates"]), field)
            require(row["total_ns"] == row["apply_ns"]+row["short_ns"]+row["wide_ns"], "total")
            for kind in ("short", "wide"):
                subset = [r for r, mode in zip(row["reads"], kinds) if mode == kind]
                require(sum(x[0] for x in subset) == row[kind+"_ns"], "timings")
                require(sum(x[1] for x in subset) == row[kind+"_touches"], "touches")
                for _, count, code in subset:
                    ids = data["opened_dictionary"][code]
                    require(len(ids) == count == len(set(ids)), "opened IDs")
            if log is not None:
                line = " ".join(map(str, (k, name, *(row[f] for f in FIELDS))))
                require(line in log, "raw output and JSON differ")
        for f in FIELDS:
            xs = [r[f] for r in rounds]
            mid = statistics.median(xs)
            require(data["stats"][name][f] ==
                    {"min": min(xs), "max": max(xs), "median": mid,
                     "mad": statistics.median(abs(x-mid) for x in xs)}, f)
        peak = data["peaks_bytes"][name]
        require(peak > 0 and (log is None or f"peak_bytes {name} {peak}" in log), "peak")
    for f, bound in {"short_ns": .125, "short_touches": .03, "wide_ns": 2.5, "total_ns": .85}.items():
        ratio = data["stats"][label][f]["median"]/data["stats"]["starter"][f]["median"]
        require(data["ratios"][f] == ratio and data["gates"][f] == (ratio <= bound), "ratio")


def main():
    report = json.loads((EVIDENCE/"report.json").read_text(encoding="utf-8"))
    require(not report["exit_code"], "captured acceptance failed")
    for name, file, raw in (("solution", "bench_results.json", "bench.txt"),
                            ("trial", "bench_trial.json", "bench_trial.txt")):
        captured = json.loads((EVIDENCE/file).read_text(encoding="utf-8"))
        inspect_pair(captured, name, (EVIDENCE/raw).read_text(encoding="utf-8").splitlines())
        inspect_pair(report["submissions"][name]["performance"], name)
        print(name, "two captured paired runs: 7 rounds per participant, 196 reads and 5 updates each: OK")
    for name, row in report["submissions"].items():
        require(len(row["cases"]) == 13 and len(row["margins"]) == 5, "functional count")
        require(sum(len(c["steps"]) for c in row["cases"]) == 925, "functional trace")
        require(not any(c["exit_code"] for c in row["cases"]+row["margins"]), "correctness")
        require(row["total"] == sum(row["scores"].values()), "score sum")
        require(bool(row["exit_code"]) == (name == "starter"), "acceptance")
    for name, row in report["negative_controls"].items():
        first = next(c for c in row["cases"] if c["exit_code"])
        step = first["steps"][first["first_divergence"]["step"]]
        require(step["exit_code"] and row["performance_points"] == 0, "negative control")
        print(name, "first failed case", first["case"], "step", step["index"])
    for file in ("table.py", "test_smoke.py"):
        require(len({hashlib.sha256((ROOT/name/file).read_bytes()).digest()
                     for name in ("starter", "solution", "trial")}) == 1, "fixed file changed")
    for name in ("starter", "solution", "trial"):
        count = 0
        with implementation(ROOT/name) as table:
            for seed in range(88000, 88128):
                result = run_case(table, str(seed), "supplement", random_trace(seed))
                require(not result["exit_code"], f"generated case failed {name} seed={seed}")
                count += len(result["steps"])
        print(name, "supplemental seeds 88000..88127", count, "actions OK")
    print("audit OK")


if __name__ == "__main__":
    main()
