"""Separate planning before a predictable exit from capacity-aware emergency assignment."""
import hashlib
import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_scale as scale
from sim2 import MEM, Sim2
from scipy.optimize import linear_sum_assignment


class ExitSim(Sim2):
    def __init__(self,tasks,seed,planned,joint,sigma):
        self.joint=joint
        cfg=dict(scale.METHODS["RBR"],planned_ho=planned)
        super().__init__(tasks,seed,K=24,n_cu=36,n_m=8,pred_err=sigma,
                         **scale.COUPLING["hold"],**scale.BW["tele"],**cfg)
        self.audit=dict(multi_batches=0,different_batches=0,lower_cost_batches=0,
                        cost_saved=0.0,greedy_cost=0.0,multi_assignments=0,
                        planned_multi_exit=0,random_multi_exit=0,
                        planned_exit_with_roles=0,random_exit_with_roles=0,
                        phase_roles=0,phase_with_vol=0,phase_violations=0,phase_max=0)
        self.vol_counts=np.zeros(24,dtype=int)
        self.last_boundary=0.0

    def finish_phase(self):
        self.audit["phase_roles"]+=len(self.vol_counts)
        self.audit["phase_with_vol"]+=int((self.vol_counts>0).sum())
        self.audit["phase_violations"]+=int((self.vol_counts>1).sum())
        self.audit["phase_max"]=max(self.audit["phase_max"],int(self.vol_counts.max()))
        self.vol_counts.fill(0)

    def step_platforms(self,events):
        super().step_platforms(events)
        if any(typ in ("join","exit","fail") and self.kind[who]!=MEM for typ,who in events):
            if self.t>self.last_boundary:
                self.finish_phase()
                self.last_boundary=self.t

    def start_switch(self,j,i,voluntary):
        if voluntary:
            self.vol_counts[j]+=1
        return super().start_switch(j,i,voluntary)

    def holder_leaves(self,i,planned):
        roles=int((self.holder==i).sum())
        label="planned" if planned else "random"
        self.audit[label+"_exit_with_roles"]+=int(roles>0)
        self.audit[label+"_multi_exit"]+=int(roles>=2)
        return super().holder_leaves(i,planned)

    def choose_successors(self,roles,emergency,exclude=()):
        if not emergency or len(roles)<2:
            return super().choose_successors(roles,emergency,exclude)
        candidates=[i for i in self.eligible() if i not in exclude and self.held(i)<self.cap[i]]
        if not candidates:
            return {}
        slots=[i for i in candidates for _ in range(int(self.cap[i]-self.held(i)))]
        costs={(j,i):self.forced_cost(i,j,True) for j in roles for i in candidates}
        matrix=np.array([[costs[j,i] for i in slots] for j in roles])
        rows,cols=linear_sum_assignment(matrix)
        joint={roles[a]:slots[b] for a,b in zip(rows,cols)}
        capacity={i:int(self.cap[i]-self.held(i)) for i in candidates}
        greedy={}
        for j,i in sorted(costs,key=lambda pair:(costs[pair],pair)):
            if j not in greedy and capacity[i]:
                greedy[j]=i
                capacity[i]-=1
        assert len(joint)==len(greedy)==min(len(roles),len(slots))
        jcost=sum(costs[x] for x in joint.items())
        gcost=sum(costs[x] for x in greedy.items())
        assert jcost<=gcost+1e-6
        self.audit["multi_batches"]+=1
        self.audit["multi_assignments"]+=len(joint)
        self.audit["different_batches"]+=int(joint!=greedy)
        self.audit["lower_cost_batches"]+=int(gcost-jcost>1e-6)
        self.audit["cost_saved"]+=gcost-jcost
        self.audit["greedy_cost"]+=gcost
        return joint if self.joint else greedy


def run(job):
    path,event,seed,planned,joint,sigma=job
    tasks=scale.workload(pd.read_csv(scale.ROOT/path),4)
    sim=ExitSim(tasks,seed,planned,joint,sigma)
    result=sim.run()
    sim.finish_phase()
    return dict(event=event,seed=seed,planned_on=planned,joint=joint,sigma=sigma,
                **result,**sim.audit)


def main():
    jobs=[(r.input,r.event_rank,s*1000+r.event_rank,p,j,error)
          for r in scale.selected().itertuples() for s in scale.SEEDS for p in [True,False]
          for j,error in [(True,0),(False,0),(True,600)]]
    # The fingerprint also binds to the exact task data used by the scale study.
    dig=hashlib.sha256()
    for path in [Path(__file__),Path(scale.__file__),scale.SIM/"sim2.py",scale.SIM/"run_v2.py",scale.OUT/"事件清单.csv"]:
        dig.update(path.read_bytes())
    cfg=dig.hexdigest()
    with sqlite3.connect(HERE/"checkpoint.sqlite") as db:
        db.execute("create table if not exists runs (cfg text, id text, result text, primary key(cfg,id))")
        done={r[0] for r in db.execute("select id from runs where cfg=?",(cfg,))}
        pending=[j for j in jobs if json.dumps(j) not in done]
        print(len(done),"completed",len(pending),"pending",flush=True)
        with ProcessPoolExecutor(max_workers=int(sys.argv[1]) if len(sys.argv)>1 else 4) as pool:
            for n,(j,res) in enumerate(zip(pending,pool.map(run,pending)),1):
                db.execute("insert into runs values(?,?,?)",(cfg,json.dumps(j),json.dumps(res)))
                if n%6==0:
                    db.commit()
                if n%60==0:
                    print(n+len(done),"/",len(jobs),flush=True)
        db.commit()
        out=pd.DataFrame([json.loads(r[0]) for r in db.execute("select result from runs where cfg=?",(cfg,))])
    assert len(out)==len(jobs)==588
    out.to_csv(HERE/"逐次退出结果.csv",index=False)


if __name__=="__main__":
    main()
