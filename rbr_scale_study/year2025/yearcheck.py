"""Build a cross-year validation set from NASA annual records and run original RBR and M2."""
import argparse
import hashlib
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
SIM = OUT.parents[1]
os.chdir(SIM)
sys.path.insert(0, str(SIM))
from run_v2 import METHODS, COUPLING, BW
from sim2 import Sim2

SENSORS = ("viirs-snpp", "viirs-jpss1")
def build():
    records, files = [], []
    for sensor in SENSORS:
        file = OUT / "raw" / f"{sensor}_2025_United_States.csv"
        dates = pd.read_csv(file, usecols=["acq_date","satellite","type","frp"])
        assert dates.acq_date.str.startswith("2025-").all() and dates.acq_date.str[:7].nunique()==12
        assert set(dates.satellite) == ({"N"} if sensor == "viirs-snpp" else {"N20"})
        files.append(str(file))
        records.append(dict(url=f"https://firms.modaps.eosdis.nasa.gov/data/country/{sensor}/2025/{file.name}",
                            sha256=hashlib.sha256(file.read_bytes()).hexdigest(),size=file.stat().st_size,
                            first=dates.acq_date.min(),last=dates.acq_date.max(),rows=len(dates),
                            satellite=",".join(dates.satellite.unique())))
    pd.DataFrame(records).to_csv(OUT/"sources.csv",index=False)
    src = (SIM/"calib/firms_events.py").read_text()
    assert src.count('"2024-01-01"')==1
    py = OUT/"firms_events_2025.py"
    py.write_text(src.replace('"2024-01-01"', '"2025-01-01"').replace("2024 美国", "2025 美国"))
    for sub in ["events","scenarios"]:
        (OUT/sub).mkdir(exist_ok=True)
    subprocess.run([sys.executable,py,",".join(files),OUT/"events","24"],check=True)
    subprocess.run([sys.executable,SIM/"calib/build_scenarios.py",OUT/"events",OUT/"scenarios","28800"],check=True)
    events=pd.read_csv(OUT/"events/events_index.csv",parse_dates=["start","end"])
    events["rank"]=np.arange(1,len(events)+1)
    scenes=pd.read_csv(OUT/"scenarios/scenarios_index.csv").sort_values(["date","name"])
    kept=[]; flow=[]
    for e in events.itertuples():
        row=dict(event=e.rank,start=e.start,end=e.end,n=e.n,scenario="",status="no_eligible_pair")
        candidates=scenes[scenes.event_rank==e.rank]
        if len(candidates):
            s=candidates.iloc[0]
            row.update(scenario=s["name"],tasks=s.n_tasks,status="accepted")
            tasks=pd.read_csv(OUT/"scenarios"/f"{s['name']}.csv")
            if len(tasks.loc[tasks.release_s==0,["x_km","y_km"]].drop_duplicates())<24:
                row["status"]="too_few_initial_cells"
            for prior in kept:
                d=111*np.hypot(e.lat-prior.lat, (e.lon-prior.lon)*np.cos(np.deg2rad((e.lat+prior.lat)/2)))
                if d<50 and e.start<=prior.end+pd.Timedelta(days=7) and prior.start<=e.end+pd.Timedelta(days=7):
                    row["status"]=f"near_{prior.rank}"
                    break
            if row["status"]=="accepted":
                kept.append(e)
        flow.append(row)
    pd.DataFrame(flow).to_csv(OUT/"selection.csv",index=False)


def run_one(job):
    event,name,seed,k,m=job
    tasks=pd.read_csv(OUT/"scenarios"/f"{name}.csv")
    sim=Sim2(tasks,seed,K=k,n_cu=3*k//2,n_m=k//3,**COUPLING["hold"],**BW["tele"],**METHODS[m])
    return dict(event=event,scenario=name,seed=seed,k=k,method=m,**sim.run())


def run():
    scenes=pd.read_csv(OUT/"selection.csv").query('status=="accepted"')
    jobs=[(s.event,s.scenario,seed*1000+s.event,k,m) for s in scenes.itertuples()
          for seed in [3109,3121] for k in [6,24] for m in ["RBR","M2"]]
    print("Runs",len(jobs),flush=True)
    with ProcessPoolExecutor(max_workers=3) as pool, (OUT/"runs.csv").open("w") as stream:
        for i,obs in enumerate(pool.map(run_one,jobs)):
            pd.DataFrame([obs]).to_csv(stream,index=False,header=i==0)
            if i%8==7:
                stream.flush()
    d=pd.read_csv(OUT/"runs.csv")
    assert not d.duplicated(["event","seed","k","method"]).any() and len(d)==len(jobs)
    d["value_pp"]=d.value*100
    d["vacancy_pct"]=d.vacancy/(d.k*28800)*100
    results=[]
    for metric in ["value_pp","vacancy_pct","voluntary"]:
        p=d.pivot(index=["event","seed","k"],columns="method",values=metric)
        diff=(p.RBR-p.M2).groupby(["event","k"]).mean().unstack()
        for label,v in [("6",diff[6]),("24",diff[24]),("24minus6",diff[24]-diff[6])]:
            values=v.to_numpy()
            boot=np.random.default_rng(20251208).choice(values,(10000,len(values)),replace=True).mean(1)
            results.append(dict(metric=metric,scale=label,events=len(v),delta=v.mean(),lo=np.percentile(boot,2.5),
                                hi=np.percentile(boot,97.5),positive=(v>0).sum()))
    pd.DataFrame(results).to_csv(OUT/"effects.csv",index=False)
    print(pd.DataFrame(results).to_string(index=False))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("stage",choices=["build","run"])
    args=ap.parse_args()
    build() if args.stage=="build" else run()
