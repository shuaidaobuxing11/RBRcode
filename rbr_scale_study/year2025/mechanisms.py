"""Single-component interventions for 2025 natural wildfire scenarios."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import yearcheck as y
sys.path.insert(0,str(y.OUT.parent/"exits"))
from run_exits import ExitSim


class ZeroThreshold(y.Sim2):
    def switch_cost(self, candidate, role):
        return 0.0


def run_one(job):
    event, scenario, seed, arm = job
    tasks = pd.read_csv(y.OUT/"scenarios"/f"{scenario}.csv")
    if arm in ("greedy", "parity"):
        sim = ExitSim(tasks,seed,True,arm=="parity",0)
    else:
        cls = ZeroThreshold if arm=="zero" else y.Sim2
        method = "RBR" if arm=="zero" else "A_noPro"
        sim = cls(tasks,seed,K=24,n_cu=36,n_m=8,**y.COUPLING["hold"],**y.BW["tele"],**y.METHODS[method])
    return dict(event=event,scenario=scenario,seed=seed,k=24,arm=arm,**sim.run())


def main():
    scenes = pd.read_csv(y.OUT/"selection.csv").query('status=="accepted"')
    jobs = [(s.event,s.scenario,seed*1000+s.event,arm) for s in scenes.itertuples()
            for seed in [3109,3121] for arm in ["no_pre","greedy","zero"]]
    jobs.insert(0,(*jobs[0][:3],"parity"))
    with ProcessPoolExecutor(max_workers=3) as pool, (y.OUT/"mechanism_runs.csv").open("w") as out:
        for i,row in enumerate(pool.map(run_one,jobs)):
            pd.DataFrame([row]).to_csv(out,index=False,header=i==0)
            if i%6==0: out.flush()
    analyze(destination="mechanism_effects_initial.csv")


def analyze(raw=None, destination="mechanism_effects.csv"):
    if raw is None:
        raw=pd.read_csv(y.OUT/"mechanism_runs.csv")
    base=pd.read_csv(y.OUT/"runs.csv").query('k==24 and method=="RBR"').rename(columns={"method":"arm"})
    ids=["event","scenario","seed","k"]
    metrics=[c for c in base if c not in ids+["arm"]]
    parity=raw.query('arm=="parity"')
    check=parity.merge(base,on=ids,suffixes=("_new","_old"),validate="one_to_one")
    assert len(check)==1 and len(metrics)==19
    np.testing.assert_allclose(check[[c+"_new" for c in metrics]].to_numpy(),check[[c+"_old" for c in metrics]].to_numpy(),rtol=1e-12,atol=1e-12)
    d=pd.concat([base,raw.query('arm!="parity"')],ignore_index=True)
    assert len(raw)==97 and len(d)==128
    assert all(set(g.arm)=={"RBR","no_pre","greedy","zero"} for _,g in d.groupby(ids))
    d["value_pp"]=100*d.value
    d["vacancy_pct"]=d.vacancy/(d.k*28800)*100
    rows=[]
    for m in ["value_pp","vacancy_pct","voluntary"]:
        v=d.groupby(["event","arm"])[m].mean().unstack()
        for arm in ["no_pre","greedy","zero"]:
            diff=v.RBR-v[arm]
            boot=np.random.default_rng(20251208).choice(diff,(10000,len(diff)),replace=True).mean(1)
            rows.append(dict(metric=m,reference=arm,events=len(diff),mean=diff.mean(),lo=np.percentile(boot,2.5),hi=np.percentile(boot,97.5),positive=(diff>1e-9).sum(),equal=(diff.abs()<=1e-9).sum()))
    pd.DataFrame(rows).to_csv(y.OUT/destination,index=False)
    print("Validated 19 parity metrics and 32 paired blocks.")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__=="__main__":
    main()
