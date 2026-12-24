"""Executable rubric and paired acceptance checks. Run only reviewed code."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import bench
from tests.engine import ROOT, implementation, replay
from tests.margins import interleaved, regressions
from tests.quality import inspection, test_evidence

GROUPS = ("limits", "overlap", "priority", "updates", "atomic", "replay")
CONTROLS = ("drop_enclosing", "stale_after_write", "lose_latest")
POINTS = {"short_ns": 10, "short_touches": 6, "wide_ns": 4, "total_ns": 5}


def integrity():
    for manifest in ("frozen.sha256", "grader.sha256"):
        for line in (ROOT/"evidence"/manifest).read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest() != digest:
                raise RuntimeError("frozen file changed: " + rel)


def summary(cases):
    failed = [case for case in cases if case["exit_code"]]
    first = None if not failed else {"case": failed[0]["case"], **failed[0]["first_divergence"]}
    return {"passed": len(cases)-len(failed), "count": len(cases), "first_divergence": first}


def grade(folder, name, pair=None):
    scope = inspection(folder)
    tests = test_evidence(folder)
    cases = replay(folder)
    info = summary(cases)
    groups = {g: any(c["group"] == g for c in cases) and
              all(not c["exit_code"] for c in cases if c["group"] == g) for g in GROUPS}
    with implementation(folder) as table:
        edges = regressions(table)
        isolation = interleaved(table)
    edge_points = sum(not case["exit_code"] for case in edges)
    reasons = []
    if not tests["passed"]:
        reasons.append("test suite failed or empty")
    if folder != ROOT/"starter" and not scope["design_present"]:
        reasons.append("empty design")
    if not scope["interface_callable"]:
        reasons.append("planner interface is not callable")
    if not scope["scope"]:
        reasons.append("not a completed submission")
    if not all(groups.values()) or edge_points != 5 or isolation["exit_code"]:
        reasons.append("functional mismatch")
    correct = not info["first_divergence"] and edge_points == 5 and not isolation["exit_code"]
    perf = None
    if correct and tests["passed"]:
        if name == "starter":
            # Original vs itself. Reuse the measured paired control for this identity.
            ratios = {k: 1.0 for k in POINTS}
            gates = {k: v <= bench.LIMITS[k] for k, v in ratios.items()}
            perf = {"ratios": ratios, "gates": gates, "stats": pair["stats"]["starter"]}
        else:
            try:
                perf = pair or bench.run(folder, name, echo=False)
            except AssertionError:
                correct = False
                reasons.append("load correctness check failed")
    perf_points = 0
    if correct and perf:
        perf_points = sum(POINTS[key] for key, met in perf["gates"].items() if met)
        if not all(perf["gates"].values()):
            reasons.append("scale threshold missed")
    ran = tests.get("candidate", {}).get("nontrivial_successes", 0)
    score = {"behavior": 5*sum(groups.values()), "performance": perf_points, "boundary": edge_points,
             "code_quality": 5*(int(not isolation["exit_code"]) + int(scope["documented_interface"]) +
                                int(groups["atomic"] and groups["updates"])),
             "test_quality": (3*len(tests["killed"]) + 3*int(ran >= 4)) if tests["passed"] else 0,
             "scope": 5*int(scope["scope"]), "style": 5*int(scope["style"])}
    total = sum(score.values())
    if total < 85:
        reasons.append("score below 85")
    return {"name": name, "cases": cases, "summary": info, "groups": groups, "margins": edges,
            "cross_table": isolation, "inspection": scope, "unit_tests": tests, "performance": perf,
            "scores": score, "total": total, "functional": correct, "blockers": reasons,
            "exit_code": int(bool(reasons))}


def describe(row):
    s = row["summary"]
    print(row["name"], f"cases={s['passed']}/{s['count']}", f"score={row['total']}/100",
          f"exit={row['exit_code']}", "blocks=" + (" | ".join(row["blockers"]) or "none"))
    print("points", *(f"{k}={v}" for k, v in row["scores"].items()))
    if row["performance"]:
        print("ratio", *(f"{k}={v:.6f}" for k, v in row["performance"]["ratios"].items()))
    if s["first_divergence"]:
        print("first", json.dumps(s["first_divergence"], sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", required=True, action="store_true")
    parser.add_argument("--trial", type=Path, help="path of a separate, trusted working copy")
    args = parser.parse_args()
    integrity()
    print("frozen starter and evaluator: OK")
    checks = {}
    pair = bench.run(ROOT/"solution", "solution", echo=False)
    for name in ("starter", "solution"):
        checks[name] = grade(ROOT/name, name, pair)
        describe(checks[name])
    ok = (checks["starter"]["functional"] and not checks["starter"]["performance"]["gates"]["short_touches"]
          and checks["solution"]["exit_code"] == 0)
    controls = {}
    for name in CONTROLS:
        cases = replay(ROOT/"solution", name)
        info = summary(cases)
        failed = info["first_divergence"] is not None
        controls[name] = {"cases": cases, "summary": info, "performance_points": 0,
                          "exit_code": int(failed)}
        ok &= failed
        print(name, f"blocked={info['count']-info['passed']}/{info['count']}",
              f"exit={int(failed)}", "first=" + json.dumps(info["first_divergence"], sort_keys=True))
    if args.trial is not None:
        try:
            trial = grade(args.trial.resolve(), "trial")
            describe(trial)
        except Exception as exc:
            trial = {"exit_code": 1, "blockers": ["invalid or unrunnable answer", type(exc).__name__],
                     "total": 0}
            print("trial blocked", type(exc).__name__)
        checks["trial"] = trial
        ok &= trial["exit_code"] == 0
    integrity()
    out = {"schema": 1, "submissions": checks, "negative_controls": controls,
           "exit_code": int(not ok)}
    (ROOT/"report.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"))+"\n",
                                    encoding="utf-8")
    print("report report.json", "exit=" + str(out["exit_code"]))
    return out["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
