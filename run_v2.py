"""sim2 预验证实验批处理：python run_v2.py <实验名>；结果写 results/v2_<实验名>.csv"""
import os, sys, time, itertools
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd
from multiprocessing import Pool
from sim2 import Sim2, load_scenario

IDX = pd.read_csv("data/firms/scenarios/scenarios_index.csv")
ALL = IDX.name.tolist()
COUPLING = dict(base=dict(relay=True, hold=False), hold=dict(relay=True, hold=True))
BW = dict(low=dict(B_sync=250.0, B_direct=1000.0, B_poll=250.0),        # ~2 kbps 级（窄带/拥塞）
          tele=dict(B_sync=2000.0, B_direct=8000.0, B_poll=2000.0),     # ~16-64 kbps 级（数传电台）
          mesh=dict(B_sync=250e3, B_direct=1e6, B_poll=250e3))          # ~2-8 Mbps 级（自组网电台）

def job(a):
    name, seed, kw = a
    t0 = time.time()
    r = Sim2(load_scenario(name), seed, **kw).run()
    out = dict(name=name, seed=seed, **{k: v for k, v in kw.items() if not isinstance(v, (list, dict))})
    out.update({k: float(v) for k, v in r.items()}); out["runtime"] = time.time() - t0
    return out

def grid(names, seeds, configs):
    return [(n, s, dict(cf)) for n in names for s in seeds for cf in configs]

def exp_policy():
    cfs = []
    for cp, bw in itertools.product(["base", "hold"], ["tele"]):
        base = dict(coupling=cp, bw=bw, **COUPLING[cp], **BW[bw], forced="TA", sync="AOI")
        for pol in ["LR", "GR", "GRH", "GRT", "BRC", "BRS", "BRT", "PER"]:
            cfs.append(dict(base, policy=pol))
        for orc in ["cont", "qual"]:
            cfs.append(dict(base, policy="LR", oracle=orc))
    return grid(ALL, range(3), cfs)

def exp_ready():
    cfs = []
    for cp, bw in itertools.product(["hold"], ["low", "tele", "mesh"]):
        base = dict(coupling=cp, bw=bw, **COUPLING[cp], **BW[bw], policy="LR")
        for sy in ["NONE", "RRF", "RRA", "AOI", "IDEAL"]:
            for fr in ["CAP", "SAR", "TA"]:
                cfs.append(dict(base, sync=sy, forced=fr))
    return grid(ALL, range(2), cfs)

def exp_regime():
    """规模/稀缺/耦合/失效率/质量差 的因子设计：问题何时“重要”。"""
    cfs = []
    for n_cu, q_u, lam, hold in itertools.product([6, 9], [0.6, 0.85], [0.01, 0.05, 0.15], [False, True]):
        base = dict(n_cu=n_cu, q_u=q_u, lam_cu=lam, lam_mem=lam, hold=hold, relay=True, coupling="hold" if hold else "base",
                    bw="tele", **BW["tele"], forced="TA", sync="AOI")
        for pol in ["LR", "GR", "GRH", "BRT", "BRS"]:
            cfs.append(dict(base, policy=pol))
        for orc in ["cont", "qual"]:
            cfs.append(dict(base, policy="LR", oracle=orc))
    return grid(ALL[::3], range(2), cfs)

def exp_proactive():
    cfs = []
    for cp in ["base", "hold"]:
        base = dict(coupling=cp, bw="tele", **COUPLING[cp], **BW["tele"], policy="LR")
        cfs += [dict(base, planned_ho=False, sync="RRF", forced="SAR", variant="reactive_advisor"),
                dict(base, planned_ho=False, sync="AOI", forced="TA", variant="reactive_best"),
                dict(base, planned_ho=True, sync="RRF", forced="SAR", variant="proactive_SAR"),
                dict(base, planned_ho=True, sync="AOI", forced="TA", variant="proactive_TA"),
                dict(base, planned_ho=True, sync="AOI", forced="TA", relief=True, variant="proactive_TA_relief"),
                dict(base, planned_ho=True, sync="AOI", forced="TA", oracle="cont", variant="oracle_cont")]
    return grid(ALL, range(2), cfs)

METHODS = {
    "M0": dict(planned_ho=False, sync="RRF", forced="SAR", policy="LR"),     # 被动接替（导师第5章式）
    "M1": dict(planned_ho=True, sync="RRF", forced="CAP", policy="GR"),      # 事件触发全局重算
    "M2": dict(planned_ho=True, sync="RRF", forced="SAR", policy="LR"),      # 状态感知接替 + 计划交接
    "RBR": dict(planned_ho=True, sync="AOI", forced="TA", policy="BRS"),     # 本文：状态就绪度感知的有界重构
    "A_noTen": dict(planned_ho=True, sync="AOI", forced="SAR", policy="BRS"),
    "A_noPro": dict(planned_ho=False, sync="AOI", forced="TA", policy="BRS"),
    "A_unb": dict(planned_ho=True, sync="AOI", forced="TA", policy="GR"),
    "A_noVol": dict(planned_ho=True, sync="AOI", forced="TA", policy="LR"),
    "A_noSync": dict(planned_ho=True, sync="RRF", forced="TA", policy="BRS"),
    "UB": dict(planned_ho=True, sync="AOI", forced="TA", policy="BRS", oracle="cont"),
}

def exp_main():
    cfs = []
    for cp in ["base", "hold"]:
        for mname, m in METHODS.items():
            cfs.append(dict(coupling=cp, bw="tele", **COUPLING[cp], **BW["tele"], **m, method=mname))
    return grid(ALL, range(3), cfs)

def exp_sens():
    cfs = []
    for n_cu, lam in itertools.product([6, 9, 12], [0.01, 0.05, 0.15]):
        for mname in ["M0", "RBR"]:
            cfs.append(dict(coupling="hold", bw="tele", **COUPLING["hold"], **BW["tele"], **METHODS[mname], method=mname,
                            n_cu=n_cu, lam_cu=lam, lam_mem=lam))
    return grid(ALL[::3], range(2), cfs)

def exp_pareto():
    cfs = []
    base = dict(coupling="hold", bw="tele", **COUPLING["hold"], **BW["tele"], forced="TA", sync="AOI")
    for e in [0.0, 0.03, 0.08, 0.15, 0.3]:
        cfs.append(dict(base, policy="GRH", eps=e, knob=e))
    for P in [600.0, 1800.0, 3600.0, 7200.0]:
        cfs.append(dict(base, policy="PER", period=P, knob=P))
    for k in [0.0, 300.0, 1000.0, 3000.0, 10000.0]:
        cfs.append(dict(base, policy="BRT", kappa=k, knob=k))
        cfs.append(dict(base, policy="BRS", kappa=k, knob=k))
        cfs.append(dict(base, policy="BRC", kappa=k, knob=k))
    cfs.append(dict(base, policy="LR", knob=0))
    return grid(ALL[::2], range(3), cfs)

if __name__ == "__main__":
    name = sys.argv[1]
    jobs = globals()["exp_" + name]()
    t0 = time.time()
    with Pool(int(os.environ.get("NPROC", 12))) as pool:
        R = pd.DataFrame(pool.map(job, jobs, chunksize=4))
    R.to_csv(f"results/v2_{name}.csv", index=False)
    print(name, "runs", len(R), "wall", round(time.time() - t0), "s")
