"""Search small sequential policies by paired returns from complete 8-hour simulations."""
import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
sys.path.insert(0, str(ROOT))
from compare_handover_order import HandoverSim
from sim2 import MAN

SCENARIOS = ROOT / "data/firms/scenarios"
INDEX = pd.read_csv(SCENARIOS / "scenarios_index.csv")
FIRES = sorted(int(x) for x in INDEX.event_rank.unique())
TEST = sorted(np.random.default_rng(741).choice(FIRES, 8, replace=False).tolist())
TRAIN = sorted(set(FIRES) - set(TEST))
BASE = "base"
TIMING_CONTROL = [BASE, "fixed360", "fixed600", "sigma_margin"]
CHOICE_CONTROL = [BASE, "max_slack", "fastest", "risk_only"]
TIMING = [f"T{k:02d}" for k in range(16)]
CHOICE = [f"C{k:02d}" for k in range(16)]
ONE_FACTOR = {
    "timing": ["T03", "T12", "T05", "T10", *TIMING_CONTROL],
    "candidate": ["C03", "C12", "C05", "C10", *CHOICE_CONTROL],
}
VALUE_MARGIN = 0.2  # percentage points, provisional pilot non-inferiority margin


def enabled(mask, state):
    return bool(mask & (1 << state))


class PilotSim(HandoverSim):
    screen_deadlines = True
    trigger_on_chosen = False

    def __init__(self, tasks, seed, policy_name, sigma):
        self.rule = policy_name
        self.mask = int(policy_name[1:]) if policy_name[0] in "TC" else 0
        self.sigma = sigma
        self.choice_changes = 0
        self.early_starts = 0
        super().__init__(tasks, seed, "feasible_index", hold=True, relay=True,
                         planned_ho=True, policy="BRS", forced="TA", sync="AOI", pred_err=sigma)

    def margin(self, count):
        if self.rule.startswith("R"):
            state = 2 * int(self.sigma > 0) + int(count == 1)
            digit = int(self.rule[1:]) // (3 ** state) % 3
            return (120, 360, 600)[digit]
        if self.rule.startswith("T"):
            state = 2 * int(self.sigma > 0) + int(count == 1)
            return 600 if enabled(self.mask, state) else 120
        if self.rule == "sigma_margin":
            return 120 + self.sigma
        return {"fixed360": 360, "fixed600": 600}.get(self.rule, 120)

    def planned_handovers(self):
        pool = [i for i in self.eligible() if self.held(i) < self.cap[i]]
        deadline = {i: self.exit_at(i) - self.t for i in pool}
        plans = []
        for j in np.flatnonzero(self.mode == "ok"):
            holder = self.holder[j]
            left = self.exit_at(holder) - self.t
            if left > 3600:
                continue
            durations, slack = {}, {}
            for i in pool:
                if i == holder:
                    continue
                dur = sum(self.dur_planned(i, j))
                finish = math.ceil(dur / self.c["dt"]) * self.c["dt"]
                remaining = min(left, deadline[i]) - finish
                if remaining > 0 or not self.screen_deadlines:
                    durations[i], slack[i] = dur, remaining
            if durations:
                plans.append((j, left, durations, slack))
        for j, left, durations, slack in plans:
            available = [i for i in durations if self.held(i) < self.cap[i]]
            if not available:
                continue
            base_duration = min(durations.values())
            if not self.trigger_on_chosen and left > base_duration + self.margin(len(available)):
                continue
            usual = min(available, key=lambda i: self.forced_cost(i, j, False))
            chosen = usual
            tight = slack[usual] < max(60, self.sigma)
            state = 2 * int(self.kind[usual] == MAN) + int(tight)
            if self.rule == "fastest":
                chosen = min(available, key=durations.get)
            elif (self.rule == "max_slack" or (self.rule == "risk_only" and tight)
                  or (self.rule.startswith("C") and enabled(self.mask, state))):
                chosen = max(available, key=lambda i: (slack[i], i == usual))
            if self.trigger_on_chosen and left > durations[chosen] + self.margin(len(available)):
                continue
            self.choice_changes += int(chosen != usual)
            self.early_starts += int(left > base_duration + 120)
            self.start_switch(j, chosen, voluntary=False)


def canonical(rule, sigma):
    # Within an episode the forecast error setting is fixed. Identical policies
    # share one actual rollout; results are copied only for algebraically equal rules.
    if rule.startswith("R"):
        offset = 2 * int(sigma > 0)
        number = int(rule[1:])
        options = [(number // (3 ** (offset + i))) % 3 for i in range(2)]
        if options[0] == options[1]:
            return [BASE, "fixed360", "fixed600"][options[0]]
        if 1 not in options:
            bits = sum(int(value == 2) << i for i, value in enumerate(options))
            return f"T{bits << offset:02d}"
        return f"R{(options[0] + 3 * options[1]) * 3 ** offset:02d}"
    if rule.startswith("T"):
        bits = (int(rule[1:]) >> (2 * int(sigma > 0))) & 3
        if bits == 0:
            return BASE
        if bits == 3:
            return "fixed600"
        return f"T{(bits << (2 * int(sigma > 0))):02d}"
    if rule == "sigma_margin" and sigma == 0:
        return BASE
    return {"C00": BASE, "C15": "max_slack", "C10": "risk_only"}.get(rule, rule)


def one(job):
    scenario, fire, seed, sigma, actual, aliases = job
    tasks = pd.read_csv(SCENARIOS / f"{scenario}.csv")
    sim = PilotSim(tasks, seed, actual, sigma)
    result = sim.run()
    row = dict(scenario=scenario, fire=fire, seed=seed, sigma=sigma,
               actual=actual, interruption=sim.interruption_s / 60,
               value=100 * result["value"], longest=sim.longest_interruption_s / 60,
               planned=result["planned"], early=sim.early_starts, changed=sim.choice_changes)
    return [dict(row, rule=rule) for rule in aliases]


def jobs_for(stage, rules):
    fires = TRAIN if stage == "train" else TEST
    sigmas = (600,) if stage == "stress" else (0, 300)
    seeds = {"train": [11, 23], "test": [101, 203, 307], "stress": [409, 503]}[stage]
    for fire in fires:
        scenes = INDEX[INDEX.event_rank == fire].sort_values(["date", "name"]).name.tolist()
        if stage == "train":
            scenes = scenes[:1]
        for scenario in scenes:
            for seed_id in seeds:
                seed = seed_id * 100 + fire
                for sigma in sigmas:
                    groups = {}
                    for rule in sorted(set(rules)):
                        groups.setdefault(canonical(rule, sigma), []).append(rule)
                    for actual, aliases in groups.items():
                        yield scenario, fire, seed, sigma, actual, aliases


def simulate(stage, rules, workers):
    jobs = list(jobs_for(stage, rules))
    output = OUT / f"{stage}_rollouts.csv"
    print(stage, len(jobs), "distinct simulations", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool, output.open("w") as stream:
        for idx, rows in enumerate(pool.map(one, jobs, chunksize=2)):
            pd.DataFrame(rows).to_csv(stream, index=False, header=idx == 0)
            if (idx + 1) % 100 == 0:
                stream.flush()
                print(stage, idx + 1, "/", len(jobs), flush=True)
    return pd.read_csv(output)


def fit(data, choices):
    scores = data.groupby(["rule", "fire"])[["interruption", "value"]].mean().groupby("rule").mean()
    # Always include the baseline as a permissible fall-back.
    ordered = list(dict.fromkeys([BASE, *choices]))
    valid = [r for r in ordered if scores.loc[r, "value"] >= scores.loc[BASE, "value"] - VALUE_MARGIN]
    return min(valid, key=lambda r: (round(scores.loc[r, "interruption"], 8), ordered.index(r)))


def paired(data, agent, reference, direction, split, condition):
    use = data if condition == "all" else data[data.sigma == int(condition)]
    metrics = ["interruption", "value", "longest"]
    avg = use.groupby(["rule", "fire"])[metrics].mean()
    delta = avg.loc[agent] - avg.loc[reference]
    rng = np.random.default_rng(934)
    draws = rng.integers(len(delta), size=(10000, len(delta)))
    rows = []
    for metric in metrics:
        d = delta[metric].to_numpy()
        lo, hi = np.quantile(d[draws].mean(axis=1), [0.025, 0.975])
        rows.append(dict(stage=split, sigma=condition, direction=direction, rule=agent,
                         reference=reference, metric=metric, agent_mean=avg.loc[agent, metric].mean(),
                         ref_mean=avg.loc[reference, metric].mean(), delta=d.mean(), lo=lo, hi=hi,
                         less=int((d < -1e-9).sum()), equal=int((np.abs(d) <= 1e-9).sum()),
                         greater=int((d > 1e-9).sum()), fires=len(d)))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["train", "test", "stress"])
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.stage == "train":
        data = simulate("train", TIMING + CHOICE + TIMING_CONTROL + CHOICE_CONTROL, args.workers)
        selection = {name: {"control": fit(data, controls), "agent": fit(data, policies)}
                     for name, controls, policies in [("timing", TIMING_CONTROL, TIMING),
                                                     ("candidate", CHOICE_CONTROL, CHOICE)]}
        manifest = dict(train_fires=TRAIN, test_fires=TEST, selection=selection, value_margin=VALUE_MARGIN)
        (OUT / "frozen_selection.json").write_text(json.dumps(manifest, indent=2))
        print(manifest, flush=True)
        return
    selection = json.loads((OUT / "frozen_selection.json").read_text())["selection"]
    training = pd.read_csv(OUT / "train_rollouts.csv")
    for direction, pair in selection.items():
        pair["one_factor"] = fit(training, ONE_FACTOR[direction])
    if args.stage == "test":
        (OUT / "frozen_comparators.json").write_text(json.dumps(selection, indent=2))
    rules = [BASE] + [r for pair in selection.values() for r in pair.values()]
    data = simulate(args.stage, rules, args.workers)
    rows = []
    for direction, pair in selection.items():
        for a, b in [(pair["agent"], pair["control"]), (pair["agent"], pair["one_factor"]),
                     (pair["agent"], BASE), (pair["control"], BASE)]:
            for condition in ["all", *map(str, sorted(data.sigma.unique()))]:
                rows += paired(data, a, b, direction, args.stage, condition)
    pd.DataFrame(rows).drop_duplicates().to_csv(OUT / f"{args.stage}_effects.csv", index=False)


if __name__ == "__main__":
    main()
