"""Budgeted anticipatory battery relief; evaluate a finite class of sequential policies."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import external
import pilot
from sim2 import AIR, CU, DEAD, GROUND, MEM, OUT, RTB

OUTDIR = pilot.OUT / "reserve"
CONTROLS = ["off", "meter", "greedy", "two_hour", "G03", "G12", "G05", "G10"]
TABLES = [f"G{i:02d}" for i in range(16)]
BUDGET = 8


class ReserveSim(pilot.PilotSim):
    def __init__(self, tasks, seed, sigma, gate, budget=BUDGET):
        super().__init__(tasks, seed, pilot.BASE, sigma)
        self.gate = gate
        self.swap_budget = budget
        self.c["relief"] = gate != "off"

    def relief_planner(self):
        if self.gate == "unlimited":
            return super().relief_planner()
        used = int(self.met["early_swaps"])
        if used >= self.swap_budget:
            return
        period = self.c["H"] / self.swap_budget
        released = 1 + int(self.t // period)
        if self.gate == "two_hour":
            released = 2 * (1 + int(self.t // (2 * period)))
        if self.gate in ("meter", "two_hour") and used >= released:
            return
        free = [k for k in np.flatnonzero((self.kind == CU) & (self.status == AIR))
                if self.held(k) == 0]
        if not free:
            return
        exits = sorted((self.exit_at(self.holder[j]), j) for j in range(self.c["K"])
                       if self.mode[j] == "ok" and self.holder[j] >= 0)
        if self.gate.startswith("G") and used >= released:
            near = sum(x - self.t <= 2700 for x, _ in exits)
            state = 2 * int(near >= 2) + int(len(free) <= 2)
            if not pilot.enabled(int(self.gate[1:]), state):
                return
        # Same coverage and return conditions as Sim2.relief_planner. Stop after one dispatch.
        claimed = set()
        coordinators = np.flatnonzero((self.kind != MEM) & (self.status != DEAD))
        for deadline, role in exits:
            if deadline - self.t > 10800:
                break
            for k in coordinators:
                if k in claimed or k == self.holder[role] or self.held(k) >= self.cap[k]:
                    continue
                if self.status[k] in (AIR, OUT):
                    covers = self.exit_at(k) > deadline + 1800
                else:
                    ready = self.ready_at[k] if self.status[k] == GROUND else self.t + self.ttb(k) + self.turn[k]
                    covers = ready + self.dist(self.home[k], self.cent[role]) / self.speed[k] < deadline - 300
                if covers:
                    claimed.add(k)
                    break
            else:
                choices = []
                for k in free:
                    if k in claimed or self.exit_at(k) > deadline + 1800:
                        continue
                    back = self.t + self.ttb(k) + self.turn[k] + self.dist(self.home[k], self.cent[role]) / self.speed[k]
                    if back < deadline - 300:
                        choices.append((back, k))
                if choices:
                    _, k = min(choices)
                    self.status[k] = RTB
                    self.target[k] = self.home[k]
                    self.met["early_swaps"] += 1
                    return


def canonical(rule):
    return {"G00": "meter", "G15": "greedy"}.get(rule, rule)


def run_one(job):
    directory, name, fire, seed, sigma, rule, aliases = job
    sim = ReserveSim(pd.read_csv(directory / f"{name}.csv"), seed, sigma, rule)
    m = sim.run()
    assert rule == "unlimited" or m["early_swaps"] <= BUDGET
    values = dict(scenario=name, fire=fire, seed=seed, sigma=sigma, actual=rule,
                  interruption=sim.interruption_s / 60, longest=sim.longest_interruption_s / 60,
                  value=100 * m["value"], swaps=m["early_swaps"])
    return [dict(values, rule=r) for r in aliases]


def jobs(stage, rules):
    folder = pilot.SCENARIOS
    if stage == "external":
        index = external.select_scenes()
        folder = pilot.OUT / "extension/scenarios"
    else:
        fires = pilot.TRAIN if stage == "train" else pilot.TEST
        index = pilot.INDEX[pilot.INDEX.event_rank.isin(fires)].sort_values(["event_rank","date","name"])
        if stage == "train":
            index = index.groupby("event_rank").head(1)
    seeds = {"train": [811, 829], "test": [907, 929], "external": [1031]}[stage]
    sigmas = (300, 600) if stage == "external" else (0, 300)
    groups = {}
    for r in sorted(set(rules)):
        groups.setdefault(canonical(r), []).append(r)
    for row in index.itertuples():
        for seed in seeds:
            for sigma in sigmas:
                for name, aliases in groups.items():
                    yield folder, row.name, row.event_rank, seed * 100 + row.event_rank, sigma, name, aliases


def select(df, candidates):
    scores = df.groupby(["rule", "fire"])[["interruption", "value"]].mean().groupby("rule").mean()
    valid = [r for r in candidates if scores.loc[r,"value"] >= scores.loc["off","value"] - pilot.VALUE_MARGIN]
    return min(valid, key=lambda r: (round(scores.loc[r, "interruption"], 8), candidates.index(r)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["train","test","external"])
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    frozen = OUTDIR / "frozen_selection.json"
    if args.stage == "train":
        rules = CONTROLS + TABLES
    else:
        sel = json.loads(frozen.read_text())
        rules = ["off","unlimited","meter","greedy", *sel.values()]
    tickets = list(jobs(args.stage, rules))
    print(len(tickets), "distinct simulations", flush=True)
    dst = OUTDIR / f"{args.stage}_rollouts.csv"
    with dst.open("w") as out, ProcessPoolExecutor(max_workers=args.workers) as pool:
        for idx, rows in enumerate(pool.map(run_one, tickets, chunksize=2)):
            pd.DataFrame(rows).to_csv(out,index=False,header=idx == 0)
            if (idx + 1) % 100 == 0:
                out.flush()
                print(idx + 1, "/", len(tickets), flush=True)
    d = pd.read_csv(dst)
    if args.stage == "train":
        sel = dict(agent=select(d, CONTROLS + TABLES), control=select(d, CONTROLS))
        frozen.write_text(json.dumps(sel, indent=2))
        print(sel, flush=True)
        return
    effects = []
    for agent in set(sel.values()):
        for ref in {"off","unlimited","meter","greedy",sel["control"]}:
            for sig in ["all", *map(str,sorted(d.sigma.unique()))]:
                effects += pilot.paired(d, agent, ref, "reserve", args.stage, sig)
    pd.DataFrame(effects).to_csv(OUTDIR / f"{args.stage}_effects.csv", index=False)


if __name__ == "__main__":
    main()
