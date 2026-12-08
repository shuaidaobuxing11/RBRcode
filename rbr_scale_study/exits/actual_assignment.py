"""Change the assignment solver only inside the actual vacancy-filling entry point."""
import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_exits import ExitSim, Sim2, scale, HERE
import hashlib


class VacancyOnlySim(ExitSim):
    in_vacancy_fill=False

    def fill_vacancies(self):
        self.in_vacancy_fill=True
        try:
            return super().fill_vacancies()
        finally:
            self.in_vacancy_fill=False

    def choose_successors(self,roles,emergency,exclude=()):
        if not self.in_vacancy_fill:
            return Sim2.choose_successors(self,roles,emergency,exclude)
        assert emergency and not exclude
        return super().choose_successors(roles,emergency,exclude)


def run(job):
    path,event,seed,planned,joint=job
    model=VacancyOnlySim(scale.workload(pd.read_csv(scale.ROOT/path),4),seed,planned,joint,0)
    res=model.run()
    model.finish_phase()
    assert model.audit["multi_assignments"]<=res["emerg"]
    return dict(event=event,seed=seed,planned_on=planned,joint=joint,sigma=0,**res,**model.audit)


def main():
    # Re-run all four nominal cells so that decision counts have the same definition.
    jobs=[(r.input,r.event_rank,s*1000+r.event_rank,p,j) for r in scale.selected().itertuples()
          for s in scale.SEEDS for p in [True,False] for j in [True,False]]
    sig=hashlib.sha256()
    for f in [Path(__file__),HERE/"run_exits.py",Path(scale.__file__),scale.SIM/"sim2.py",scale.SIM/"run_v2.py",scale.OUT/"事件清单.csv"]:
        sig.update(f.read_bytes())
    cfg=sig.hexdigest()
    with sqlite3.connect(HERE/"vacancy_checkpoint.sqlite") as db:
        db.execute("create table if not exists runs (cfg text, id text, result text, primary key(cfg,id))")
        done={r[0] for r in db.execute("select id from runs where cfg=?",(cfg,))}
        pending=[j for j in jobs if json.dumps(j) not in done]
        with ProcessPoolExecutor(max_workers=int(sys.argv[1]) if len(sys.argv)>1 else 8) as pool:
            for n,(j,res) in enumerate(zip(pending,pool.map(run,pending)),1):
                db.execute("insert into runs values(?,?,?)",(cfg,json.dumps(j),json.dumps(res)))
                if n%10==0:
                    db.commit()
                if n%80==0:
                    print(len(done)+n,"/",len(jobs),flush=True)
        db.commit()
        raw=pd.DataFrame([json.loads(r[0]) for r in db.execute("select result from runs where cfg=?",(cfg,))])
    assert len(raw)==392
    raw.to_csv(HERE/"仅实际接替逐次结果.csv",index=False)
    old=pd.read_csv(HERE/"逐次退出结果.csv")
    old=old[old.sigma==600].copy()
    assert len(old)==196 and old.joint.all()
    mixed=["multi_batches","multi_assignments","different_batches","lower_cost_batches","cost_saved","greedy_cost"]
    old[mixed]=float("nan")
    pd.concat([raw,old],ignore_index=True).to_csv(HERE/"最终退出结果.csv",index=False)


if __name__=="__main__":
    main()
