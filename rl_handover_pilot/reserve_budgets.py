"""Check a frozen budget policy at 4, 8 and 12 early swaps on fresh seeds."""
import json
from concurrent.futures import ProcessPoolExecutor
import pandas as pd

import external
import pilot
from reserve_study import OUTDIR, ReserveSim, canonical


def run(job):
    fire, scenario, seed, rule, budget = job
    directory = pilot.OUT / "extension/scenarios"
    sim = ReserveSim(pd.read_csv(directory / f"{scenario}.csv"),seed,300,canonical(rule),budget)
    m = sim.run()
    assert m["early_swaps"] <= budget
    return dict(fire=fire,scenario=scenario,seed=seed,sigma=300,rule=rule,budget=budget,
                value=100*m["value"],interruption=sim.interruption_s/60,longest=sim.longest_interruption_s/60,
                swaps=m["early_swaps"])


def main():
    sel=json.loads((OUTDIR/"frozen_selection.json").read_text())
    rules=sorted(set(sel.values())-{"off"})
    scenes=external.select_scenes().sort_values(["event_rank","date","name"]).groupby("event_rank").head(1)
    jobs=[(r.event_rank,r.name,1103*100+r.event_rank,rule,budget)
          for r in scenes.itertuples() for rule,budget in [("off",8)]+[(s,b) for s in rules for b in [4,8,12]]]
    print(len(jobs),"distinct simulations",flush=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        d=pd.DataFrame(pool.map(run,jobs,chunksize=2))
    d.to_csv(OUTDIR/"budget_sweep.csv",index=False)
    rows=[]
    for b in [4,8,12]:
        group=d[(d.budget==b)|(d.rule=="off")]
        for rule in rules:
            for ref in {"off",sel["control"]}:
                for r in pilot.paired(group,rule,ref,"reserve","budget_sweep","all"):
                    r["budget"]=b
                    rows.append(r)
    pd.DataFrame(rows).to_csv(OUTDIR/"budget_effects.csv",index=False)


if __name__=="__main__":
    main()
