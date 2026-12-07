"""规模测试（V7）：扇区/职能数 K 增大时，单次重构决策（BRT 全局指派）与强制接替决策的耗时。"""
import sys, time
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from sim2 import Sim2, load_scenario

T = load_scenario("ev19_p1")        # 542 个任务格，最大的场景之一
rows = []
for K in [6, 12, 24, 48]:
    s = Sim2(T, 0, K=K, m=3, n_cu=int(1.5 * K), n_m=max(2, K // 3), policy="BRT", H=2 * 3600.0)
    times = {"reoptimize": [], "choose_successors": []}
    for name in times:
        f = getattr(s, name)
        def wrap(*a, _f=f, _n=name, **k):
            t0 = time.perf_counter(); r = _f(*a, **k); times[_n].append(time.perf_counter() - t0); return r
        setattr(s, name, wrap)
    t0 = time.time(); s.run(); wall = time.time() - t0
    rows.append(dict(K=K, platforms=s.n, sim_wall_s=round(wall, 1),
                     reopt_calls=len(times["reoptimize"]), reopt_ms_median=round(1e3 * np.median(times["reoptimize"]), 2),
                     reopt_ms_max=round(1e3 * np.max(times["reoptimize"]), 1),
                     succ_ms_median=round(1e3 * np.median(times["choose_successors"]), 2),
                     succ_ms_max=round(1e3 * np.max(times["choose_successors"]), 1)))
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv("results/v2_scale.csv", index=False)
