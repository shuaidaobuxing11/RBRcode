"""批量实验：A 职能接续 / B 重构代价 / C 故障预告。结果写入 results/*.csv"""
import itertools, sys, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from sim import Sim, load_solomon

INSTS = [f"r1{i:02d}" for i in range(1, 13)] + [f"rc1{i:02d}" for i in range(1, 9)]
SEEDS = [0, 1, 2]
_cache = {}

def job(args):
    exp, inst, seed, kw = args
    if inst not in _cache:
        _cache[inst] = load_solomon(inst)
    r = Sim(_cache[inst], seed=seed, **kw).run()
    r = {k: float(v) for k, v in r.items()}
    r.update(exp=exp, inst=inst, seed=seed, **{k: v for k, v in kw.items()})
    return r

def jobs_A():
    for b, meth, lam_m in itertools.product([0.05, 0.1, 0.2, 0.4], ["CAP", "FIX", "SAR", "SAR_AD", "SRP_RR", "SRP", "IDEAL"], [0.0012, 0.0024]):
        for inst, seed in itertools.product(INSTS, SEEDS):
            yield ("A", inst, seed, dict(method=meth, b=b, lam_m=lam_m))

def jobs_B():
    for pol, b in itertools.product(["none", "global", "bounded"], [0.1, 0.2]):
        for inst, seed in itertools.product(INSTS, SEEDS):
            yield ("B", inst, seed, dict(method="SRP", b=b, events_B=True, switch_policy=pol))

def jobs_C():
    for pol, fa, sig in itertools.product(["none", "trust", "robust"], [0.0, 0.0005, 0.001, 0.002], [0.0, 30.0]):
        for inst, seed in itertools.product(INSTS, SEEDS):
            yield ("C", inst, seed, dict(method="SRP", b=0.1, pred_frac=0.7, pred_policy=pol, fa_rate=fa, pred_sigma=sig))

def jobs_S():
    """规模与事件频度稳健性：10 编队 / 3 架有人机；B 中事件更频繁。"""
    big = dict(K=10, n_manned=3, n_spare=3)
    for meth in ["SAR", "SAR_AD", "SRP", "IDEAL"]:
        for inst, seed in itertools.product(INSTS, SEEDS):
            yield ("S_A", inst, seed, dict(method=meth, b=0.17, **big))
    for pol in ["none", "global", "bounded"]:
        for inst, seed in itertools.product(INSTS, SEEDS):
            yield ("S_B", inst, seed, dict(method="SRP", b=0.17, events_B=True, switch_policy=pol, **big))
            yield ("S_B2", inst, seed, dict(method="SRP", b=0.1, events_B=True, switch_policy=pol, degrade_p=0.9, n_join=2))


if __name__ == "__main__":
    which = sys.argv[1:] or ["A", "B", "C"]
    gens = dict(A=jobs_A, B=jobs_B, C=jobs_C, S=jobs_S)
    with Pool(8) as pool:
        for e in which:
            t0 = time.time()
            rows = pool.map(job, list(gens[e]()), chunksize=8)
            pd.DataFrame(rows).to_csv(f"results/exp{e}.csv", index=False)
            print(e, len(rows), f"{time.time()-t0:.1f}s", flush=True)
