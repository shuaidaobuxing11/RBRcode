"""Audit capacity contention at planned handover decisions in the wildfire simulator."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from sim2 import AIR, BIG, MAN, Sim2


class AuditedSim(Sim2):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.audit = dict(checks=0, competing_checks=0, shortage_checks=0,
                          recoverable_checks=0, sorted_checks=0)

    def planned_handovers(self):
        roles = []
        candidates = [i for i in self.eligible() if self.held(i) < self.cap[i]]
        slack = {}
        for j in np.flatnonzero(self.mode == "ok"):
            holder = self.holder[j]
            left = self.exit_at(holder) - self.t
            if left > 3600:
                continue
            choices = [i for i in candidates if i != holder]
            if not choices:
                continue
            times = {i: sum(self.dur_planned(i, j)) for i in choices}
            if left > min(times.values()) + 120:
                continue
            roles.append(j)
            for i in choices:
                # Candidate must finish by the incumbent's predicted exit and
                # still have predicted service time after finishing.
                margin = min(left, self.exit_at(i) - self.t) - times[i]
                if margin > 0:
                    slack[j, i] = margin
        self.audit["checks"] += 1
        if len(roles) < 2:
            super().planned_handovers()
            return

        free = {i: self.cap[i] - self.held(i) for i in candidates}
        competing = any(sum((j, i) in slack for j in roles) > free[i] for i in candidates)
        if not competing:
            super().planned_handovers()
            return

        joint = self._lsa(roles, candidates, lambda i, j: 0.0 if (j, i) in slack else BIG)
        previous = self.pend.copy()
        super().planned_handovers()
        actual = sum(previous[j] < 0 and (j, self.pend[j]) in slack for j in roles)

        # Same feasible graph, with constrained/urgent roles first.
        ordered = sorted(roles, key=lambda j: (
            sum((j, i) in slack for i in candidates),
            self.exit_at(self.holder[j]) if self.holder[j] >= 0 else self.t,
            j))
        sorted_count = 0
        for j in ordered:
            available = [i for i in candidates if free[i] and (j, i) in slack]
            if available:
                i = min(available, key=lambda i: self.forced_cost(i, j, False))
                free[i] -= 1
                sorted_count += 1

        self.audit["competing_checks"] += 1
        self.audit["shortage_checks"] += len(joint) < len(roles)
        self.audit["recoverable_checks"] += len(joint) > actual
        self.audit["sorted_checks"] += len(joint) > sorted_count


def counterexample(path):
    tasks = pd.read_csv(path)
    for critical in (1, 0):
        sim = AuditedSim(tasks, 0, K=2, m=3, n_cu=2, n_m=1, forced="SAR")
        incumbent = int(np.flatnonzero(sim.kind == MAN)[0])
        a, b = incumbent - 2, incumbent - 1
        sim.holder[:] = incumbent
        sim.mode[:] = "ok"
        sim.status[[a, b, incumbent]] = AIR
        # Both candidates are eligible. B can prepare in time only for the
        # ordinary sector, while A is faster and can serve either sector.
        duration = {(a, 0): 60, (a, 1): 60, (b, critical): 200,
                    (b, 1-critical): 80}
        exit_times = {a: 2000, b: 2000, incumbent: 150}
        sim.exit_at = exit_times.__getitem__
        sim.dur_planned = lambda i, j: (duration[i, j] - 21, 21)
        sim.planned_handovers()
        print("critical index", critical, "assigned",
              ["A" if i == a else "B" if i == b else "-" for i in sim.pend],
              "critical on time", duration[sim.pend[critical], critical] < 150,
              "joint can improve", sim.audit["recoverable_checks"], flush=True)
        assert sim.audit["competing_checks"] == 1
        assert sim.audit["recoverable_checks"] == (critical == 1)
        assert sim.audit["sorted_checks"] == 0


def run_case(job):
    path, seed = job
    sim = AuditedSim(pd.read_csv(path), seed, hold=True, relay=True, policy="BRS",
                     forced="TA", sync="AOI", planned_ho=True)
    result = sim.run()
    return dict(name=path.stem, seed=seed, value=result["value"], **sim.audit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/handover_audit.csv"))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    index = pd.read_csv(args.scenarios / "scenarios_index.csv")
    names = index.name.tolist()[:args.limit]
    paths = [args.scenarios / f"{name}.csv" for name in names]
    counterexample(paths[0])
    jobs = [(path, seed) for path in paths for seed in range(3)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        result = pd.DataFrame(pool.map(run_case, jobs))
    result = result.merge(index[["name", "event_rank"]], on="name", validate="many_to_one")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    for metric in ("competing_checks", "shortage_checks", "recoverable_checks", "sorted_checks"):
        affected = result[result[metric] > 0]
        print(metric, int(result[metric].sum()), "runs", len(affected),
              "scenarios", affected.name.nunique(), "fires", affected.event_rank.nunique())
    print("totals", len(result), result.name.nunique(), result.event_rank.nunique(), result.checks.sum())


if __name__ == "__main__":
    main()
