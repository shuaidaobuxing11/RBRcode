import sys; sys.path.insert(0, ".")
import pandas as pd
from multiprocessing import Pool
from sim2 import Sim2, load_scenario
idx = pd.read_csv("data/firms/scenarios/scenarios_index.csv").name.tolist()[::3]
def j(a):
    n, s, ncu, forced = a
    r = Sim2(load_scenario(n), s, policy="LR", n_cu=ncu, forced=forced, lam_cu=0.05).run()
    return dict(n=n, s=s, ncu=ncu, forced=forced, v=r["value"], vac=r["vacancy"] / 3600, gap=r["vac_planned_gap"] / 3600,
                planned=r["planned"], noho=r["nohandover"])
if __name__ == "__main__":
    with Pool(12) as p:
        R = pd.DataFrame(p.map(j, [(n, s, ncu, f) for n in idx for s in range(2) for ncu in [6, 9, 12] for f in ["TA", "SAR", "CAP"]]))
    print(R.groupby(["ncu", "forced"])[["v", "vac", "gap", "planned", "noho"]].mean().round(3).to_string())
