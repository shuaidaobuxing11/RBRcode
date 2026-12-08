"""Disentangle simultaneous dispatch, the eight-swap cap and timed release."""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import external
import pilot
from reserve_study import OUTDIR, ReserveSim


def simulate(job):
    fire, scenario, seed, rule = job
    gate = "unlimited" if rule == "original_unlimited" else "greedy"
    # At most one dispatch a minute for eight hours, so 481 never binds.
    budget = 8 if rule == "greedy8" else 481
    sim = ReserveSim(pd.read_csv(pilot.OUT / "extension/scenarios" / f"{scenario}.csv"),
                     seed, 300, gate, budget)
    record = sim.run()
    if gate == "greedy":
        assert record["early_swaps"] <= min(480, budget)
    return dict(fire=fire, scenario=scenario, seed=seed, rule=rule, sigma=300,
                value=100*record["value"], interruption=sim.interruption_s / 60,
                longest=sim.longest_interruption_s / 60, swaps=record["early_swaps"])


def main():
    scenes = external.select_scenes().sort_values(["event_rank", "date", "name"]).groupby("event_rank").head(1)
    jobs = [(s.event_rank, s.name, 1103*100+s.event_rank, rule) for s in scenes.itertuples()
            for rule in ["original_unlimited", "single_unlimited", "greedy8"]]
    with ProcessPoolExecutor(max_workers=4) as workers:
        raw = pd.DataFrame(workers.map(simulate, jobs, chunksize=2))
    raw.to_csv(OUTDIR / "dispatch_rollouts.csv", index=False)
    budgets = pd.read_csv(OUTDIR / "budget_sweep.csv")
    d = pd.concat([raw, budgets[budgets.budget==8]], ignore_index=True)
    rows = []
    for a, b in [("single_unlimited","original_unlimited"), ("greedy8","single_unlimited"),
                 ("two_hour","greedy8"), ("two_hour","single_unlimited")]:
        rows += pilot.paired(d, a, b, "reserve", "dispatch_controls", "all")
    pd.DataFrame(rows).to_csv(OUTDIR / "dispatch_effects.csv", index=False)


if __name__ == "__main__":
    main()
