"""Load trusted local candidates and replay them against a separate oracle."""
from __future__ import annotations

from contextlib import contextmanager
import importlib
import sys
from pathlib import Path

from . import oracle
from .cases import traces

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def implementation(folder, fault=None):
    original = {name: sys.modules.pop(name, None) for name in ("planner", "table")}
    sys.path.insert(0, str(folder))
    try:
        importlib.invalidate_caches()
        table = importlib.import_module("table")
        real = table.Planner
        if fault == "drop_enclosing":
            class Missing(real):
                def overlap(self, start, stop):
                    for sid in super().overlap(start, stop):
                        if self._spans[sid].lo >= start:
                            yield sid
            table.Planner = Missing
        elif fault == "stale_after_write":
            class Stale(real):
                def update(self, removed, added):
                    if self._spans:
                        return len(removed) + len(added)
                    return super().update(removed, added)
            table.Planner = Stale
        elif fault == "lose_latest":
            class Loser(real):
                def overlap(self, start, stop):
                    ids = list(super().overlap(start, stop))
                    return ids[:1]
            table.Planner = Loser
        elif fault is not None:
            raise ValueError("unknown control")
        yield table
    finally:
        sys.path.pop(0)
        for name, module in original.items():
            sys.modules.pop(name, None)
            if module is not None:
                sys.modules[name] = module


def convert(table, added):
    return tuple(table.Shard(table.Span(sid, a, b), v, rows) for sid, a, b, v, rows in added)


def run_case(table, name, group, ops):
    active, steps, first = {}, [], None
    model = table.Table()
    for index, (op, args) in enumerate(ops):
        row = {"index": index, "input": [op, args]}
        problem = None
        if op == "apply":
            removed, added = args
            valid = oracle.replace(active, removed, added)
            low, high = len(removed)+len(added), len(removed)+len(active)
            row["expected"] = {"status": "ok", "work_inclusive": [low, high]} if valid else {"status": "ValueError"}
            try:
                model.apply(removed, convert(table, added))
                work = model.rebuild_entries
                row["actual"] = {"status": "ok", "entries": work, "index_ns": model.rebuild_ns}
                if not valid or not low <= work <= high:
                    problem = "batch response or accounting"
            except Exception as error:
                row["actual"] = {"status": type(error).__name__}
                if valid or not isinstance(error, ValueError):
                    problem = "unexpected update exception"
        else:
            expected, needed = oracle.evaluate(active, args)
            row["expected"] = {"rows": expected, "must_open": sorted(needed)}
            try:
                actual = model.read(*args)
                opened = model.touched
                row["actual"] = {"rows": actual, "opened": opened}
                if actual != expected:
                    problem = "visible rows"
                elif not needed.issubset(opened):
                    problem = "missing overlapping shard"
                elif len(set(opened)) != len(opened) or set(opened) - active.keys():
                    problem = "duplicate or expired candidate"
            except Exception as error:
                row["actual"] = {"exception": type(error).__name__}
                problem = "query exception"
        row["exit_code"] = int(problem is not None)
        steps.append(row)
        if problem:
            first = {"step": index, "reason": problem}
            break
    return {"case": name, "group": group, "steps": steps,
            "first_divergence": first, "exit_code": int(first is not None)}


def replay(folder, fault=None):
    with implementation(folder, fault) as table:
        return [run_case(table, name, group, actions) for group, name, actions in traces()]
