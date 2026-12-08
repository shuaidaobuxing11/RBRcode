"""Count voluntary initiations between external departures or necessary handovers."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent))
from run_scale import Sim2, COUPLING, BW, METHODS, SEEDS, selected, workload, ROOT

class PhaseTrace(Sim2):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.phases = [[0] for _ in range(self.c["K"])]
        self.boundary_time = np.zeros(self.c["K"])

    def boundary(self, j):
        if self.boundary_time[j] != self.t or self.phases[j][-1] > 0:
            self.phases[j].append(0)
            self.boundary_time[j] = self.t

    def start_switch(self, j, i, voluntary):
        if voluntary:
            self.phases[j][-1] += 1
        else:
            self.boundary(j)
        return super().start_switch(j,i,voluntary)

    def start_takeover(self,j,i,emergency=True):
        self.boundary(j)
        return super().start_takeover(j,i,emergency)

    def holder_leaves(self,i,planned):
        for j in np.flatnonzero((self.holder==i)|(self.pend==i)):
            self.boundary(j)
        return super().holder_leaves(i,planned)


def main():
    rows=[]
    dest=OUT/"phase_trace.csv"
    for row in selected().itertuples():
        seed=SEEDS[0]*1000+row.event_rank
        tasks=workload(pd.read_csv(ROOT/row.input),4)
        model=PhaseTrace(tasks,seed,K=24,n_cu=36,n_m=8,**COUPLING["hold"],**BW["tele"],**METHODS["RBR"])
        result=model.run()
        for j,counts in enumerate(model.phases):
            rows.append(dict(event=row.event_rank,scenario=row.name,seed=seed,role=j,segments=len(counts),
                             switches=sum(counts),max_in_segment=max(counts),repeated_segments=sum(n>1 for n in counts)))
        assert sum(map(sum,model.phases))==result["voluntary"]
        pd.DataFrame(rows).to_csv(dest,index=False)
    print(pd.DataFrame(rows)[["segments","switches","repeated_segments"]].sum().to_string())

if __name__=="__main__":
    main()
