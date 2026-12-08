"""Test frozen policies on the added events in the previously missing zero-error regime."""
import json
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import external
import pilot

def main():
    original = json.loads((pilot.OUT / "frozen_comparators.json").read_text())
    three = json.loads((pilot.OUT / "three_actions/frozen_selection.json").read_text())
    rules = {pilot.BASE, *three.values()} | {r for d in original.values() for r in d.values()}
    groups = {}
    for rule in sorted(rules):
        groups.setdefault(pilot.canonical(rule, 0), []).append(rule)
    jobs = [(row.name, row.event_rank, seed * 100 + row.event_rank, 0, actual, aliases)
            for row in external.select_scenes().itertuples() for seed in (631, 709)
            for actual, aliases in groups.items()]
    print("clean external", len(jobs), flush=True)
    with (pilot.OUT / "external_clean_rollouts.csv").open("w") as out, ProcessPoolExecutor(max_workers=5) as pool:
        for i, rows in enumerate(pool.map(external.rollout, jobs, chunksize=2)):
            pd.DataFrame(rows).to_csv(out, index=False, header=i == 0)
            if (i + 1) % 100 == 0:
                out.flush()
                print(i + 1, "/", len(jobs), flush=True)

if __name__ == "__main__":
    main()
