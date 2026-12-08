"""Evaluate frozen choices on additional non-overlapping 2024 FIRMS clusters."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import pilot


def nearby(a, b):
    mean_lat = np.deg2rad((a.lat + b.lat) / 2)
    km = 111 * np.hypot(a.lat - b.lat, (a.lon - b.lon) * np.cos(mean_lat))
    week = pd.Timedelta(days=7)
    return km < 50 and a.start <= b.end + week and b.start <= a.end + week


def select_scenes():
    folder = pilot.OUT / "extension"
    events = pd.read_csv(folder / "events/events_index.csv", parse_dates=["start", "end"])
    events["rank"] = np.arange(1, len(events) + 1)
    original = pd.read_csv(pilot.SCENARIOS.parent / "events/events_index.csv")
    assert original.ev.tolist() == events.iloc[:24].ev.tolist()
    scenes = pd.read_csv(folder / "scenarios/scenarios_index.csv")
    available = set(scenes.event_rank)
    used = [r for r in events.itertuples() if r.rank in pilot.FIRES]
    accepted = []
    for event in events.itertuples():
        if event.rank <= 24 or event.rank not in available:
            continue
        if any(nearby(event, other) for other in used):
            continue
        used.append(event)
        accepted.append(event.rank)
    return scenes[scenes.event_rank.isin(accepted)]


def rollout(job):
    directory = pilot.OUT / "extension/scenarios"
    pilot.SCENARIOS = directory
    return pilot.one(job)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    selected = json.loads((pilot.OUT / "frozen_comparators.json").read_text())
    rules = sorted({pilot.BASE} | {rule for group in selected.values() for rule in group.values()})
    scenes = select_scenes()
    scenes.to_csv(pilot.OUT / "extension/test_index.csv", index=False)
    jobs = []
    for row in scenes.itertuples():
        for sigma in (300, 600):
            groups = {}
            for r in rules:
                groups.setdefault(pilot.canonical(r, sigma), []).append(r)
            for seed_id in (631, 709):
                for actual, aliases in groups.items():
                    jobs.append((row.name, row.event_rank, 100 * seed_id + row.event_rank,
                                 sigma, actual, aliases))
    print(len(jobs), "distinct simulations", flush=True)
    file = pilot.OUT / "external_rollouts.csv"
    with file.open("w") as out, ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, rows in enumerate(pool.map(rollout, jobs, chunksize=2)):
            pd.DataFrame(rows).to_csv(out, index=False, header=i == 0)
            if (i + 1) % 100 == 0:
                out.flush()
                print(i + 1, "/", len(jobs), flush=True)
    d = pd.read_csv(file)
    effects = []
    for name, sel in selected.items():
        for a, b in [(sel["agent"], sel["control"]), (sel["agent"], sel["one_factor"]),
                     (sel["agent"], pilot.BASE), (sel["control"], pilot.BASE)]:
            for sigma in ("all", "300", "600"):
                effects += pilot.paired(d, a, b, name, "external", sigma)
    pd.DataFrame(effects).drop_duplicates().to_csv(pilot.OUT / "external_effects.csv", index=False)


if __name__ == "__main__":
    main()
