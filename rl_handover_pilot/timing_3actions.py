"""Nested three-action timing policy search, reusing only identical full trajectories."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

import external
import pilot

OUT = pilot.OUT / "three_actions"
OUT.mkdir(exist_ok=True)
IDS = ["fire", "scenario", "seed", "sigma", "actual"]
METRICS = ["interruption", "value", "longest", "early", "changed", "planned"]


def digits(index):
    return [index // 3 ** i % 3 for i in range(4)]


def complexity(index):
    a, b, c, d = digits(index)
    return int((a, b) != (c, d)) + int((a, c) != (b, d))


def tickets(stage, rules):
    if stage != "external":
        yield from pilot.jobs_for(stage, rules)
        return
    for row in external.select_scenes().itertuples():
        for sigma in (300, 600):
            groups = {}
            for rule in sorted(set(rules)):
                groups.setdefault(pilot.canonical(rule, sigma), []).append(rule)
            for seed in (631, 709):
                for actual, aliases in groups.items():
                    yield row.name, row.event_rank, seed * 100 + row.event_rank, sigma, actual, aliases


def evaluate(stage, rules, workers):
    jobs = list(tickets(stage, rules))
    cache = pd.read_csv(pilot.OUT / f"{stage}_rollouts.csv").drop_duplicates(IDS)
    seen = set(cache[IDS].itertuples(index=False, name=None))
    todo, planned = [], []
    for scenario, fire, seed, sigma, actual, aliases in jobs:
        key = (fire, scenario, seed, sigma, actual)
        planned.extend((*key, alias) for alias in aliases)
        if key not in seen:
            todo.append((scenario, fire, seed, sigma, actual, aliases[:1]))
    worker = external.rollout if stage == "external" else pilot.one
    print(stage, "new", len(todo), "previously simulated", len(jobs) - len(todo), flush=True)
    if todo:
        rows = []
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for i, result in enumerate(pool.map(worker, todo, chunksize=2)):
                rows.extend(result)
                if (i + 1) % 100 == 0:
                    print(stage, i + 1, "/", len(todo), flush=True)
        cache = pd.concat([cache, pd.DataFrame(rows)], ignore_index=True)
    data = pd.DataFrame(planned, columns=IDS + ["rule"]).merge(cache[IDS + METRICS],
            on=IDS, how="left", validate="many_to_one")
    assert data[METRICS].notna().all().all()
    data.to_csv(OUT / f"{stage}_rollouts.csv", index=False)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["train", "test", "stress", "external"])
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    if args.stage == "train":
        ordered = sorted(range(81), key=lambda n: (complexity(n), n))
        all_rules = [f"R{n:02d}" for n in ordered]
        data = evaluate("train", pilot.TIMING_CONTROL + all_rules, args.workers)
        simple = pilot.fit(data, pilot.TIMING_CONTROL)
        one = pilot.fit(data, pilot.TIMING_CONTROL + [f"R{n:02d}" for n in ordered if complexity(n) <= 1])
        best = pilot.fit(data, pilot.TIMING_CONTROL + all_rules)
        sel = {"agent": best, "control": simple, "one_factor": one}
        (OUT / "frozen_selection.json").write_text(json.dumps(sel, indent=2))
        print(sel, flush=True)
        return
    sel = json.loads((OUT / "frozen_selection.json").read_text())
    data = evaluate(args.stage, [*sel.values(), pilot.BASE], args.workers)
    rows = []
    for ref in [sel["control"], sel["one_factor"], pilot.BASE]:
        for sigma in ["all", *map(str, sorted(data.sigma.unique()))]:
            rows += pilot.paired(data, sel["agent"], ref, "timing", args.stage, sigma)
    pd.DataFrame(rows).drop_duplicates().to_csv(OUT / f"{args.stage}_effects.csv", index=False)


if __name__ == "__main__":
    main()
