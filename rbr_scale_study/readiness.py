"""Repeat the original readiness ablations at the largest deployment and workload."""
import json
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import hashlib
import pandas as pd
import run_scale as s


def main():
    jobs=[(r.input,r.event_rank,r.cohort,r.name,seed*1000+r.event_rank,24,4,method)
          for r in s.selected().itertuples() for seed in s.SEEDS for method in ["A_noTen","A_noSync"]]
    signature=hashlib.sha256()
    for p in [Path(__file__),Path(s.__file__),s.SIM/"sim2.py",s.SIM/"run_v2.py",s.OUT/"事件清单.csv"]:
        signature.update(p.read_bytes())
    cfg=signature.hexdigest()
    with sqlite3.connect(s.OUT/"ready_checkpoint.sqlite") as db:
        db.execute("create table if not exists runs (cfg text, id text, result text, primary key(cfg,id))")
        done={r[0] for r in db.execute("select id from runs where cfg=?",(cfg,))}
        pending=[j for j in jobs if s.key(j) not in done]
        with ProcessPoolExecutor(max_workers=3) as pool:
            for n,(j,res) in enumerate(zip(pending,pool.map(s.simulate,pending)),1):
                db.execute("insert into runs values(?,?,?)",(cfg,s.key(j),json.dumps(res)))
                if n%5==0:
                    db.commit()
        db.commit()
        out=pd.DataFrame([json.loads(r[0]) for r in db.execute("select result from runs where cfg=?",(cfg,))])
    assert len(out)==196
    out.to_csv(s.OUT/"就绪度消融.csv",index=False)

if __name__=="__main__":
    main()
