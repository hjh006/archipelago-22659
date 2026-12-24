"""Paired wall-clock benchmark and untimed peak-space measurement."""
from __future__ import annotations

import argparse
import gc
import json
import platform
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

sys.dont_write_bytecode = True
from tests import oracle
from tests.engine import ROOT, convert, implementation

SEED = 734571
N = 2048
LIMITS = {"short_ns": 0.125, "short_touches": 0.03, "wide_ns": 2.5, "total_ns": 0.85}
METRICS = ("short_ns", "wide_ns", "apply_ns", "index_ns", "index_entries",
           "total_ns", "short_touches", "wide_touches")


def workload(seed=SEED):
    """Five epochs. The four replacements change ranges, version and rows."""
    rng = random.Random(seed)
    cut = N*32
    base = [(f"p{i}", 32*i, 32*i+27, 1, ((32*i+23, "z"), (32*i, str(i))))
            for i in range(N)]
    base += [(f"m{i}", 1024*i-17, 1024*i+75, 9,
              ((1024*i, None), (1024*i+23, f"shadow-{i}"))) for i in range(64)]
    base += [("cover", -32, cut+64, 3, ((cut-1, "far"),))]
    rng.shuffle(base)
    epochs = []
    active = {}
    for epoch, count in enumerate([40, 38, 38, 38, 38]):
        if epoch == 0:
            removed, added = (), tuple(base)
        else:
            ids = rng.sample(range(N), 6)
            removed = tuple(f"p{i}" for i in ids)
            added = tuple((f"p{i}", 32*i+7, 32*i+42, 4+epoch,
                           ((32*i+32, f"moved-{epoch}"), (32*i+9, None))) for i in ids)
        if not oracle.replace(active, removed, added):
            raise RuntimeError("invalid load")
        queries = []
        for i in range(count):
            start = 32*ids[0]+32 if i == 0 and epoch else rng.randrange(-16, cut+10)
            q = (start, start+rng.randrange(2, 20), bool(i % 2), bool(i % 3))
            queries.append(("short", q, oracle.evaluate(active, q)))
        if epoch < 4:
            q = (-100, cut+200, True, True)
            queries.append(("wide", q, oracle.evaluate(active, q)))
        epochs.append((removed, added, queries, len(active)))
    return epochs


def prepare(table, load):
    return [(removed, convert(table, added), queries, live) for removed, added, queries, live in load]


def measure(table, prepared, ledger, memory=False):
    """Time only the entry points. Validate read results after each timer stops."""
    gc.collect()
    if memory:
        tracemalloc.start()
    try:
        model = table.Table()
        row = dict.fromkeys(METRICS, 0)
        row.update(updates=[], reads=[])
        peak = 0
        for epoch, (removed, added, queries, live) in enumerate(prepared):
            start = time.perf_counter_ns()
            model.apply(removed, added)
            elapsed = time.perf_counter_ns() - start
            if memory:
                peak = max(peak, tracemalloc.get_traced_memory()[1])
                tracemalloc.reset_peak()
            if not len(removed)+len(added) <= model.rebuild_entries <= len(removed)+live:
                raise AssertionError(f"work counter, epoch {epoch}")
            row["apply_ns"] += elapsed
            row["index_ns"] += model.rebuild_ns
            row["index_entries"] += model.rebuild_entries
            row["updates"].append([elapsed, model.rebuild_ns, model.rebuild_entries])
            for kind, query, (expected, needed) in queries:
                if memory:
                    tracemalloc.reset_peak()
                start = time.perf_counter_ns()
                result = model.read(*query)
                elapsed = time.perf_counter_ns() - start
                if memory:
                    peak = max(peak, tracemalloc.get_traced_memory()[1])
                if result != expected or not needed.issubset(model.touched):
                    raise AssertionError(f"read mismatch, epoch {epoch}, query {query}")
                count = len(model.touched)
                row[kind+"_ns"] += elapsed
                row[kind+"_touches"] += count
                if not memory:
                    code = ledger.setdefault(model.touched, len(ledger))
                    row["reads"].append([elapsed, count, code])
                del result
        row["total_ns"] = row["apply_ns"] + row["short_ns"] + row["wide_ns"]
        if memory:
            return peak
        return row
    finally:
        if memory:
            tracemalloc.stop()


def summarize(rows):
    out = {}
    for key in METRICS:
        values = [row[key] for row in rows]
        median = statistics.median(values)
        out[key] = {"median": median, "mad": statistics.median(abs(x-median) for x in values),
                    "min": min(values), "max": max(values)}
    return out


def run(folder, label, seed=SEED, echo=True):
    load = workload(seed)
    paths = {"starter": ROOT/"starter", label: folder}
    rows = {name: [] for name in paths}
    ledger, order = {}, []
    env = {"system": platform.system(), "arch": platform.machine(),
           "python": platform.python_version(), "implementation": platform.python_implementation(),
           "clock": "perf_counter_ns", "memory": "tracemalloc isolated pass bytes"}
    if echo:
        print(json.dumps(env, sort_keys=True))
        print(f"seed={seed} base={N} overlays=65 short=192 wide=4 warmup=1 pairs=7")
        print("round implementation", *METRICS)
    for k in range(8):
        pair = list(paths)[::1 if k % 2 else -1]
        order.append(pair)
        for name in pair:
            with implementation(paths[name]) as table:
                measured = measure(table, prepare(table, load), ledger)
            if k:
                rows[name].append(measured)
                if echo:
                    print(k, name, *(measured[key] for key in METRICS))
    peaks = {}
    for name, path in paths.items():
        with implementation(path) as table:
            peaks[name] = measure(table, prepare(table, load), {}, memory=True)
    stats = {name: summarize(items) for name, items in rows.items()}
    ratios = {key: stats[label][key]["median"]/stats["starter"][key]["median"]
              for key in LIMITS}
    gates = {key: ratios[key] <= bound for key, bound in LIMITS.items()}
    if echo:
        for name in paths:
            print("median", name, *(stats[name][key]["median"] for key in METRICS))
            print("MAD", name, *(stats[name][key]["mad"] for key in METRICS))
            print("peak_bytes", name, peaks[name])
        print("ratio", *(f"{k}={v:.6f}" for k, v in ratios.items()))
        print("gates", *(f"{k}={v}" for k, v in gates.items()))
    return {"environment": env, "seed": seed, "order_including_warmup": order,
            "epochs": [{"removed": gone, "added_count": len(added), "live": live,
                        "queries": [[kind, q] for kind, q, _ in queries]}
                       for gone, added, queries, live in load],
            "read_columns": ["elapsed_ns", "opened_count", "opened_dictionary_id"],
            "update_columns": ["apply_ns", "index_ns", "index_entries"],
            "opened_dictionary": list(ledger), "rounds": rows, "stats": stats,
            "peaks_bytes": peaks, "ratios": ratios, "limits": LIMITS, "gates": gates}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", type=Path, help="trusted, reviewed local answer directory")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    name = "trial" if args.trial else "solution"
    result = run(args.trial or ROOT/"solution", name, args.seed)
    target = ROOT / ("bench_trial.json" if args.trial else "bench_results.json")
    target.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    print("report", target.name)
    return int(not all(result["gates"].values()))


if __name__ == "__main__":
    sys.exit(main())
