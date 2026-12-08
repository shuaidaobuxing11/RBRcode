"""Scale the comparator threshold only, keeping the original RBR simulator intact."""
import argparse
import hashlib
import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_scale as study


class ThresholdSim(study.Sim2):
    def switch_cost(self, candidate, role):
        return self.multiplier * super().switch_cost(candidate, role)


def simulate(job):
    event, scene, path, seed, alpha = job
    tasks = study.workload(pd.read_csv(study.ROOT / path), 4)
    sim = ThresholdSim(tasks, seed, K=24, n_cu=36, n_m=8, **study.COUPLING["hold"],
                       **study.BW["tele"], **study.METHODS["RBR"])
    sim.multiplier = alpha
    return dict(event=event, scenario=scene, seed=seed, alpha=alpha, **sim.run())


def run(workers):
    jobs = [(r.event_rank, r.name, r.input, s*1000+r.event_rank, a)
            for r in study.selected().itertuples() for s in study.SEEDS for a in (0, 2)]
    jobs.insert(0, (*jobs[0][:-1], 1))
    config = hashlib.sha256()
    for f in [Path(__file__), Path(study.__file__), study.SIM/"run_v2.py", study.SIM/"sim2.py",
              study.OUT/"事件清单.csv", HERE/"设计.md"]:
        config.update(f.read_bytes())
    tag = config.hexdigest()
    with sqlite3.connect(HERE/"threshold.sqlite") as db:
        db.execute("create table if not exists runs(tag text, id text, result text, primary key(tag,id))")
        done = {row[0] for row in db.execute("select id from runs where tag=?", (tag,))}
        pending = [j for j in jobs if json.dumps(j) not in done]
        print(f"{len(jobs)-len(pending)} done, {len(pending)} pending", flush=True)
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for i,(j,r) in enumerate(zip(pending, pool.map(simulate,pending)),1):
                db.execute("insert into runs values(?,?,?)", (tag,json.dumps(j),json.dumps(r)))
                db.commit()
                if i % 10 == 0:
                    print(f"{len(done)+i}/{len(jobs)}",flush=True)
        raw = pd.DataFrame(json.loads(r[0]) for r in db.execute("select result from runs where tag=?", (tag,)))
        assert len(raw) == 197
        raw.to_csv(HERE/"independent_runs.csv",index=False)


def analyze():
    raw = pd.read_csv(HERE/"independent_runs.csv")
    all_main = pd.read_csv(study.OUT/"逐次结果.csv")
    main = all_main[(all_main.k==24)&(all_main.tiles==4)&(all_main.method=="RBR")].copy()
    metrics = sorted(set(raw.columns) - {"event","scenario","seed","alpha"})
    assert len(metrics)==19 and len(main)==98
    first = raw[raw.alpha==1].iloc[0]
    base = main[(main.event==first.event)&(main.seed==first.seed)].iloc[0]
    assert first.scenario == base.scenario
    np.testing.assert_allclose(first[metrics].astype(float),base[metrics].astype(float),rtol=1e-12,atol=1e-12)
    combined = pd.concat([main.assign(alpha=1)[raw.columns],raw[raw.alpha!=1]],ignore_index=True)
    pairs = combined.groupby(["event","seed","scenario"]).alpha.apply(lambda a:sorted(a)==[0,1,2])
    assert len(pairs)==98 and pairs.all()
    combined["value_pp"]=100*combined.value
    combined["vacancy_min_per_sector"]=combined.vacancy/(60*24)
    combined.to_csv(HERE/"全部运行.csv",index=False)
    metrics = ["value_pp","vacancy_min_per_sector","voluntary"]
    avg = combined.groupby(["alpha","event"])[metrics].mean()
    avg.groupby("alpha").mean().to_csv(HERE/"策略均值.csv")
    out = []
    indices=np.random.default_rng(921209).integers(49,size=(10000,49))
    for a,b in [(1,0),(2,1)]:
        deltas=avg.loc[a]-avg.loc[b]
        for m in metrics:
            d=deltas[m].to_numpy()
            lo,hi=np.quantile(d[indices].mean(axis=1),[.025,.975])
            out.append(dict(alpha=a,reference=b,metric=m,mean=d.mean(),lower=lo,upper=hi,
                            positive=int((d>1e-9).sum()),equal=int((np.abs(d)<=1e-9).sum()),
                            negative=int((d< -1e-9).sum())))
    pd.DataFrame(out).to_csv(HERE/"阈值配对差.csv",index=False)
    print("Matched 19 independent parity metrics, 294 paired records across 49 fires.",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["run","analyze"])
    p.add_argument("--workers",type=int,default=2)
    args=p.parse_args()
    if args.stage=="run":
        run(args.workers)
    else:
        analyze()
