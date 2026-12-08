"""Compare planned-handover ordering rules in full wildfire simulations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from sim2 import Sim2


METHODS = ("original", "order_only", "feasible_index", "sorted_feasible")


class HandoverSim(Sim2):
    def __init__(self, tasks, seed, method, **config):
        super().__init__(tasks, seed, **config)
        self.method = method
        self.interruption_s = 0.0
        self.longest_interruption_s = 0.0
        self.interruption_streak = np.zeros(self.c["K"])

    def planned_handovers(self):
        if self.method == "original":
            return super().planned_handovers()

        candidates = [i for i in self.eligible() if self.held(i) < self.cap[i]]
        deadlines = {i: self.exit_at(i) for i in candidates}
        remaining = {}
        durations = {}
        feasible = {}
        for j in np.flatnonzero(self.mode == "ok"):
            holder = self.holder[j]
            left = self.exit_at(holder) - self.t
            if left > 3600:
                continue
            remaining[j] = left
            durations[j] = {i: sum(self.dur_planned(i, j)) for i in candidates if i != holder}
            feasible[j] = []
            for i, duration in durations[j].items():
                finish = np.ceil(duration / self.c["dt"]) * self.c["dt"]
                if finish < min(left, deadlines[i] - self.t):
                    feasible[j].append(i)

        roles = list(remaining)
        if self.method in ("order_only", "sorted_feasible"):
            roles.sort(key=lambda j: (len(feasible[j]) or float("inf"), remaining[j], j))

        for j in roles:
            if self.method == "order_only":
                # Preserve the original choice, trigger and fallback rules.
                choices = list(durations[j])
            else:
                choices = feasible[j]
                if not choices or remaining[j] > min(durations[j][i] for i in choices) + 120:
                    continue
            available = [i for i in choices if self.held(i) < self.cap[i]]
            if not available:
                continue
            i = min(available, key=lambda i: self.forced_cost(i, j, False))
            if self.method != "order_only" or remaining[j] <= durations[j][i] + 120:
                self.start_switch(j, i, voluntary=False)

    def step_members(self):
        # Use the same availability rule as the simulator's member logic.
        unavailable = np.fromiter(
            (self.coordinating(j) == -1 for j in range(self.c["K"])),
            dtype=bool, count=self.c["K"])
        self.interruption_streak = np.where(
            unavailable, self.interruption_streak + self.c["dt"], 0.0)
        self.interruption_s += unavailable.sum() * self.c["dt"]
        self.longest_interruption_s = max(
            self.longest_interruption_s, self.interruption_streak.max())
        super().step_members()


def run_pair(job):
    path, fire, seed, hold = job
    tasks = pd.read_csv(path)
    rows = []
    for method in METHODS:
        sim = HandoverSim(tasks, seed, method, hold=hold, relay=True, planned_ho=True,
                          policy="BRS", forced="TA", sync="AOI")
        result = sim.run()
        rows.append(dict(name=path.stem, fire=fire, seed=seed, hold=hold, method=method,
                         value=result["value"], interruption_s=sim.interruption_s,
                         longest_interruption_s=sim.longest_interruption_s,
                         vacancy_s=result["vacancy"], planned=result["planned"],
                         emergency=result["emerg"], voluntary=result["voluntary"]))
    return rows


def summarize(result):
    metrics = {"interruption_s": 1 / 60, "longest_interruption_s": 1 / 60, "value": 100}
    rng = np.random.default_rng(20261207)
    for hold, group in result.groupby("hold"):
        keys = ["name", "seed", "fire"]
        original = group[group.method == "original"]
        print("strong coupling" if hold else "loose coupling", flush=True)
        print(f"baseline interruption: {original.interruption_s.mean() / 60:.2f} role-minutes", flush=True)
        comparisons = [(method, "original") for method in METHODS[1:]]
        comparisons.append(("sorted_feasible", "feasible_index"))
        for method, reference in comparisons:
            base = group[group.method == reference].set_index(keys)
            variant = group[group.method == method].set_index(keys)
            print(f"{method} vs {reference}", flush=True)
            for metric, scale in metrics.items():
                delta = ((variant[metric] - base[metric]) * scale).groupby(["name", "fire"]).mean()
                fires = delta.groupby("fire").agg(["sum", "size"]).to_numpy()
                indices = rng.integers(len(fires), size=(10000, len(fires)))
                samples = fires[indices].sum(axis=1)
                lo, hi = np.quantile(samples[:, 0] / samples[:, 1], [0.025, 0.975])
                counts = ((delta < -1e-9).sum(), (delta.abs() <= 1e-9).sum(), (delta > 1e-9).sum())
                print(f"{method:16} {metric:22} {delta.mean():+7.3f} [{lo:+.3f}, {hi:+.3f}] "
                      f"scenario changes (-/0/+): {counts}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/handover_order.csv"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--coupling", choices=("strong", "loose", "both"), default="strong")
    args = parser.parse_args()
    index = pd.read_csv(args.scenarios / "scenarios_index.csv").iloc[:args.limit]
    holds = (True, False) if args.coupling == "both" else (args.coupling == "strong",)
    jobs = [(args.scenarios / f"{row.name}.csv", row.event_rank, seed, hold)
            for row in index.itertuples() for seed in range(3) for hold in holds]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for n, batch in enumerate(pool.map(run_pair, jobs), 1):
            rows.extend(batch)
            if n % 33 == 0:
                print(f"{n}/{len(jobs)} paired jobs complete", flush=True)
    result = pd.DataFrame(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    summarize(result)


if __name__ == "__main__":
    main()
