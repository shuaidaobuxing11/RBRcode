"""上限（headroom）分析：理想连续性 / 理想协调质量 能带来的任务价值上限，及其随任务耦合强度的变化。"""
import sys, time
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from multiprocessing import Pool
from sim2 import Sim2, load_scenario
idx = pd.read_csv("data/firms/scenarios/scenarios_index.csv")
names = idx.name.tolist()[::3]
def job(a):
    n, orc, sd, cpl = a
    kw = dict(policy="LR", oracle=orc)
    kw.update(dict(loose=dict(queue=2, relay=False), base=dict(queue=2, relay=True), tight=dict(queue=1, relay=True, tau_v=3600.0))[cpl])
    r = Sim2(load_scenario(n), sd, **kw).run()
    return dict(name=n, oracle=orc, seed=sd, coupling=cpl, **{k: float(v) for k, v in r.items()})
if __name__ == "__main__":
    jobs = [(n, o, s, cp) for n in names for o in ["none", "cont", "qual", "both"] for s in range(3) for cp in ["loose", "base", "tight"]]
    t0 = time.time()
    with Pool(14) as pool:
        R = pd.DataFrame(pool.map(job, jobs))
    R.to_csv("results/v2_headroom.csv", index=False)
    print("runs", len(R), "time", round(time.time() - t0), "s")
    for cp in ["loose", "base", "tight"]:
        S = R[R.coupling == cp]
        Pv = S.pivot_table(index=["name", "seed"], columns="oracle", values="value")
        print(f"\n[{cp}] LR value={Pv['none'].mean():.3f}")
        for o in ["cont", "qual", "both"]:
            d = (Pv[o] - Pv["none"]) * 100
            print(f"  headroom {o:5s}: {d.mean():+.2f} pp ± {1.96*d.std()/np.sqrt(len(d)):.2f}  (rel {100*(Pv[o].mean()/Pv['none'].mean()-1):+.1f}%)")
        B = S[S.oracle == "none"]
        print("  vacancy role-h: %.2f / %.0f role-h; split: " % (B.vacancy.mean() / 3600, 6 * 8) +
              ", ".join(f"{k[4:]}={B[k].mean()/3600:.2f}" for k in ["vac_planned_gap", "vac_fail", "vac_succ_fail", "vac_interrupted", "vac_initial"]))
        print("  events: vac=%.1f emerg=%.1f planned=%.1f nohandover=%.1f" % (B.vac_events.mean(), B.emerg.mean(), B.planned.mean(), B.nohandover.mean()))
