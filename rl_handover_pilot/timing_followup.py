"""Prospective paired falsification test of conditional versus uniformly early triggering."""
from concurrent.futures import ProcessPoolExecutor
import pandas as pd

import external
import pilot


def main():
    scenes=external.select_scenes().sort_values(["event_rank","date","name"]).groupby("event_rank").head(1)
    rules=["T04","fixed360","fixed600","sigma_margin","T08"]
    jobs=[]
    for s in scenes.itertuples():
        for sigma in [300,600]:
            for seed in [1201,1213]:
                for r in rules:
                    jobs.append((s.name,s.event_rank,seed*100+s.event_rank,sigma,pilot.canonical(r,sigma),[r]))
    print(len(jobs),"distinct simulations",flush=True)
    dest=pilot.OUT/"timing_followup.csv"
    with dest.open("w") as out, ProcessPoolExecutor(max_workers=6) as pool:
        for i,records in enumerate(pool.map(external.rollout,jobs,chunksize=2)):
            pd.DataFrame(records).to_csv(out,index=False,header=i==0)
            if (i+1)%100==0:
                out.flush()
                print(i+1,"/",len(jobs),flush=True)
    d=pd.read_csv(dest);rows=[]
    for ref in rules[1:]:
        for condition in ["all","300","600"]:
            rows+=pilot.paired(d,"T04",ref,"timing","fresh_seeds",condition)
    pd.DataFrame(rows).to_csv(pilot.OUT/"timing_followup_effects.csv",index=False)

if __name__=="__main__":
    main()
