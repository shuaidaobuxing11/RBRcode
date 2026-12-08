"""Isolate greedy assignment at actual detected vacancies, leaving backup matching untouched."""
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd
import mechanisms as m
import yearcheck as y


def simulate(job):
    event, scenario, seed, arm = job
    from actual_assignment import VacancyOnlySim
    sim=VacancyOnlySim(pd.read_csv(y.OUT/"scenarios"/f"{scenario}.csv"),seed,True,arm=="parity",0)
    return dict(event=event,scenario=scenario,seed=seed,k=24,arm=arm,**sim.run())


def main():
    events=pd.read_csv(y.OUT/"selection.csv").query('status=="accepted"')
    jobs=[(s.event,s.scenario,seed*1000+s.event,"greedy") for s in events.itertuples() for seed in [3109,3121]]
    jobs.insert(0,(*jobs[0][:-1],"parity"))
    with ProcessPoolExecutor(max_workers=4) as pool, (y.OUT/"vacancy_only_runs.csv").open("w") as out:
        for i,r in enumerate(pool.map(simulate,jobs)):
            pd.DataFrame([r]).to_csv(out,index=False,header=i==0)
            out.flush()
    original=pd.read_csv(y.OUT/"mechanism_runs.csv").query('arm in ["no_pre","zero"]')
    new=pd.read_csv(y.OUT/"vacancy_only_runs.csv")
    assert len(new)==33 and len(original)==64
    m.analyze(pd.concat([original,new],ignore_index=True))


if __name__=="__main__":
    main()
