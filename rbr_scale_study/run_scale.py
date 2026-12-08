"""Run the original wildfire coordination simulator on a paired scale and workload grid."""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
SIM = ROOT
os.chdir(SIM)
sys.path.insert(0, str(SIM))
from run_v2 import METHODS, BW, COUPLING
from sim2 import Sim2

EXT = ROOT / "rl_handover_pilot/extension"
SIX = ("RBR", "M0", "M1", "M2", "A_unb", "A_noVol")
GRID = {(6,1): SIX, (12,1): ("RBR","M2"), (12,2): ("RBR","M2"),
        (24,1): SIX[:4], (24,4): SIX}
SEEDS = (2521, 2531)


def selected():
    parts = []
    for cohort, index, folder in (
        ("original", SIM/"data/firms/scenarios/scenarios_index.csv", SIM/"data/firms/scenarios"),
        ("added", EXT/"test_index.csv", EXT/"scenarios"),
    ):
        frame = pd.read_csv(index).sort_values(["event_rank","date","name"]).groupby("event_rank").head(1).copy()
        frame["cohort"] = cohort
        frame["input"] = [str((folder/f"{n}.csv").relative_to(ROOT)) for n in frame.name]
        parts.append(frame)
    events = pd.concat(parts,ignore_index=True)
    assert events.event_rank.nunique() == len(events) == 49
    return events


def workload(tasks, tiles):
    if tiles == 1:
        return tasks
    span = np.ptp(tasks[["x_km","y_km"]].to_numpy(), axis=0) + 2
    offsets = np.array([(0,0),(1,0),(0,1),(1,1)][:tiles], dtype=float)
    offsets -= offsets.mean(axis=0)
    blocks = [tasks.assign(x_km=tasks.x_km + x*span[0], y_km=tasks.y_km + y*span[1]) for x,y in offsets]
    return pd.concat(blocks, ignore_index=True)


def simulate(job):
    path, event, cohort, name, seed, k, tiles, method = job
    tasks = workload(pd.read_csv(ROOT/path), tiles)
    model = Sim2(tasks,seed,K=k,n_cu=3*k//2,n_m=k//3,**COUPLING["hold"],**BW["tele"],**METHODS[method])
    sectors = np.bincount(model.t_sec, minlength=k)
    result = model.run()
    assert 0 <= result["value"] <= 1.000000001 and 0 <= result["vacancy"] <= k*28800
    return dict(event=event,cohort=cohort,scenario=name,seed=seed,k=k,tiles=tiles,method=method,
                platforms=model.n,tasks=len(tasks),empty_sectors=int((sectors==0).sum()),**result)


def key(job):
    return json.dumps(job[1:])


def main(workers):
    events = selected()
    events["sha256"] = [hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in events.input]
    events.to_csv(OUT/"事件清单.csv",index=False)
    digest = hashlib.sha256()
    for p in [Path(__file__), SIM/"sim2.py", SIM/"run_v2.py", OUT/"事件清单.csv"]:
        digest.update(p.read_bytes())
    config_id = digest.hexdigest()
    jobs = [(r.input,r.event_rank,r.cohort,r.name,s*1000+r.event_rank,k,tiles,method)
            for r in events.itertuples() for s in SEEDS for (k,tiles),methods in GRID.items() for method in methods]
    assert len(set(map(key,jobs))) == len(jobs) == 1960
    with sqlite3.connect(OUT/"checkpoint.sqlite") as db:
        db.execute("create table if not exists runs (config text, id text, result text, primary key(config,id))")
        done = {r[0] for r in db.execute("select id from runs where config=?", (config_id,))}
        pending = [j for j in jobs if key(j) not in done]
        print(f"{len(done)} completed, {len(pending)} pending",flush=True)
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for i,(j,result) in enumerate(zip(pending,pool.map(simulate,pending,chunksize=1)),1):
                db.execute("insert into runs values(?,?,?)",(config_id,key(j),json.dumps(result)))
                if i%10==0:
                    db.commit()
                if i%100==0:
                    print(f"{len(done)+i}/{len(jobs)}",flush=True)
        db.commit()
        outputs=[json.loads(r[0]) for r in db.execute("select result from runs where config=?",(config_id,))]
    assert len(outputs)==len(jobs)
    pd.DataFrame(outputs).sort_values(["event","seed","k","tiles","method"]).to_csv(OUT/"逐次结果.csv",index=False)
    print("Complete",len(outputs),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=8)
    main(parser.parse_args().workers)
