"""补充实验（v3）：事件级空缺、预测误差鲁棒性、信息就绪度相图、全局敏感性（LHS）、Pareto 前沿、职能时间线。
用法：python run_v3.py <events|pred|phase|lhs|pareto|trace|all>，结果写 results/v3_*.csv"""
import os, sys, time, json
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd
from multiprocessing import Pool
from sim2 import Sim2, load_scenario, MAN, CU
import run_v2 as R2

ALL = R2.ALL
HOLD = dict(coupling="hold", bw="tele", **R2.COUPLING["hold"], **R2.BW["tele"])
M = R2.METHODS


def run_one(a):
    name, seed, kw = a
    sim = Sim2(load_scenario(name), seed, **{k: v for k, v in kw.items() if k not in ("tag", "method", "coupling", "bw", "sample")})
    r = sim.run()
    out = dict(name=name, seed=seed, **{k: v for k, v in kw.items() if not isinstance(v, (list, dict))})
    out.update({k: float(v) for k, v in r.items()})
    out["vac_log"] = json.dumps([(c, round(d, 1), z) for c, d, z in sim.vac_log])
    return out


def pool_run(jobs, fn=run_one):
    with Pool(int(os.environ.get("NPROC", 12))) as p:
        return pd.DataFrame(p.map(fn, jobs, chunksize=4))


def exp_events():
    jobs = [(n, s, dict(HOLD, **M[m], method=m)) for n in ALL for s in range(3) for m in ["M0", "M1", "M2", "RBR"]]
    return pool_run(jobs)


def exp_pred():
    jobs = []
    for n in ALL:
        for s in range(2):
            jobs.append((n, s, dict(HOLD, **M["M0"], method="M0", pred_err=0.0)))
            for sg in [0.0, 120.0, 300.0, 600.0, 900.0]:
                for m in ["M2", "RBR"]:
                    jobs.append((n, s, dict(HOLD, **M[m], method=m, pred_err=sg)))
    return pool_run(jobs)


def exp_phase():
    jobs = []
    for B in [125.0, 500.0, 2000.0, 8000.0, 32000.0]:
        for S in [5e4, 2e5, 8e5, 3.2e6]:
            for sy in ["NONE", "AOI", "IDEAL"]:
                kw = dict(HOLD, **M["RBR"]); kw.update(B_sync=B, B_direct=4 * B, B_poll=B, S_snap=S, sync=sy, method="RBR_" + sy)
                jobs += [(n, 0, kw) for n in ALL[::3]]
    return pool_run(jobs)


LHS_SPACE = [  # 名称, 下限, 上限, 尺度
    ("q_u", 0.6, 0.95, "lin"), ("lam", 0.005, 0.15, "log"), ("lam_m", 0.0, 0.1, "lin"), ("n_cu", 6, 12, "int"),
    ("B_sync", 250.0, 2.5e5, "log"), ("S_snap", 5e4, 2e6, "log"), ("sa_cold", 300.0, 1200.0, "lin"),
    ("tau_v", 3600.0, 14400.0, "lin"), ("E_cu", 3600.0, 9000.0, "lin"), ("E_m", 3 * 3600.0, 5 * 3600.0, "lin"),
    ("eta_sw", 0.6, 1.0, "lin"), ("hold", 0, 1, "bin")]


def lhs_samples(N, seed=2026):
    rng = np.random.default_rng(seed)
    U = np.zeros((N, len(LHS_SPACE)))
    for k in range(len(LHS_SPACE)):
        U[:, k] = (rng.permutation(N) + rng.uniform(size=N)) / N
    rows = []
    for i in range(N):
        d = {}
        for k, (nm, lo, hi, sc) in enumerate(LHS_SPACE):
            u = U[i, k]
            if sc == "lin": d[nm] = lo + u * (hi - lo)
            elif sc == "log": d[nm] = float(np.exp(np.log(lo) + u * (np.log(hi) - np.log(lo))))
            elif sc == "int": d[nm] = int(np.floor(lo + u * (hi - lo + 1 - 1e-9)))
            else: d[nm] = int(u >= 0.5)
        rows.append(d)
    return rows


def exp_lhs(N=400):
    rng = np.random.default_rng(7)
    jobs = []
    for i, p in enumerate(lhs_samples(N)):
        scen = rng.choice(ALL, 2, replace=False)
        base = dict(bw="tele", relay=True, hold=bool(p["hold"]), q_u=p["q_u"], lam_cu=p["lam"], lam_mem=p["lam"],
                    lam_m=p["lam_m"], n_cu=p["n_cu"], B_sync=p["B_sync"], B_direct=4 * p["B_sync"], B_poll=p["B_sync"],
                    S_snap=p["S_snap"], sa_cold=p["sa_cold"], tau_v=p["tau_v"], E_cu=p["E_cu"], E_m=p["E_m"], eta_sw=p["eta_sw"],
                    sample=i)
        for n in scen:
            for m in ["M0", "M2", "RBR"]:
                jobs.append((n, int(i % 3), dict(base, **M[m], method=m)))
    return pool_run(jobs)


def exp_pareto():
    return pool_run(R2.exp_pareto())


class Tracer(Sim2):
    def step_members(self):
        super().step_members()
        if int(self.t) % 60 == 0:
            for j in range(self.c["K"]):
                h = self.holder[j]
                self.trace.append((self.t, j, int(h), int(self.kind[h]) if h >= 0 else -1, self.mode[j], self.got))


def trace_one(a):
    name, seed, m = a
    s = Tracer(load_scenario(name), seed, **{k: v for k, v in dict(HOLD, **M[m]).items() if k not in ("coupling", "bw")})
    s.trace = []
    r = s.run()
    df = pd.DataFrame(s.trace, columns=["t", "role", "holder", "kind", "mode", "got"])
    df["method"] = m; df["name"] = name; df["seed"] = seed; df["value"] = r["value"]
    return df


def exp_trace():
    Mn = pd.read_csv("results/v2_main.csv")
    S = Mn[Mn.coupling == "hold"].pivot_table(index=["name", "seed"], columns="method", values="value")
    d = (S.RBR - S.M0).sort_values()
    pick = d.index[int(0.75 * len(d))]                      # 取提升处于 75 分位的一次运行，避免挑最好的
    with Pool(4) as p:
        dfs = p.map(trace_one, [(pick[0], int(pick[1]), m) for m in ["M0", "M1", "M2", "RBR"]])
    out = pd.concat(dfs); out["total_val"] = float(load_scenario(pick[0]).value.sum())
    return out


# ---------------------------------------------------------------- 三维图用的补充实验
def exp_surfA():
    """响应曲面 A：无人机协调质量 q_u × 协调无人机数量 n_cu，强耦合，本方案 vs 被动接替。"""
    jobs = []
    for q in [0.60, 0.67, 0.74, 0.81, 0.88, 0.95]:
        for ncu in [6, 7, 8, 9, 10, 11, 12]:
            for m in ["M0", "RBR"]:
                kw = dict(HOLD, **M[m], method=m, q_u=q, n_cu=ncu)
                jobs += [(n, 0, kw) for n in ALL[::6]]
    return pool_run(jobs)


def exp_surfB():
    """响应曲面 B：无人机协调质量 q_u × 协调无人机续航 E_cu，强耦合，本方案 vs 状态感知接替。"""
    jobs = []
    for q in [0.60, 0.67, 0.74, 0.81, 0.88, 0.95]:
        for E in [3600.0, 4800.0, 6000.0, 7200.0, 8400.0, 9600.0]:
            for m in ["M2", "RBR"]:
                kw = dict(HOLD, **M[m], method=m, q_u=q, E_cu=E)
                jobs += [(n, 0, kw) for n in ALL[::6]]
    return pool_run(jobs)


class CubeTracer(Sim2):
    def step_members(self):
        super().step_members()
        if int(self.t) % 60 == 0:
            for i in range(self.n):
                if self.kind[i] != 0 and self.status[i] in (0, 3):          # 空中或在途的协调平台
                    roles = [int(j) for j in range(self.c["K"]) if self.holder[j] == i]
                    self.ptrace.append((self.t, i, int(self.kind[i]), self.pos[i, 0], self.pos[i, 1], len(roles)))
            for j in range(self.c["K"]):
                self.rtrace.append((self.t, j, self.mode[j], int(self.holder[j])))


def cube_one(a):
    name, seed, m = a
    s = CubeTracer(load_scenario(name), seed, **{k: v for k, v in dict(HOLD, **M[m]).items() if k not in ("coupling", "bw")})
    s.ptrace, s.rtrace = [], []
    r = s.run()
    P = pd.DataFrame(s.ptrace, columns=["t", "pid", "kind", "x", "y", "nroles"]); P["method"] = m
    Rr = pd.DataFrame(s.rtrace, columns=["t", "role", "mode", "holder"]); Rr["method"] = m
    C = pd.DataFrame(dict(role=range(s.c["K"]), cx=s.cent[:, 0], cy=s.cent[:, 1])); C["method"] = m
    T = pd.DataFrame(dict(x=s.t_xy[:, 0], y=s.t_xy[:, 1], rel=s.t_rel, sec=s.t_sec)); T["method"] = m
    return P, Rr, C, T, r["value"]


def exp_cube():
    name, seed = "ev05_p1", 0                                 # Park Fire 2024-07-25 场景
    with Pool(2) as p:
        res = p.map(cube_one, [(name, seed, "M0"), (name, seed, "RBR")])
    P = pd.concat([r[0] for r in res]); Rr = pd.concat([r[1] for r in res])
    C = pd.concat([r[2] for r in res]); T = pd.concat([r[3] for r in res])
    P.to_csv("results/v3_cube_paths.csv", index=False); Rr.to_csv("results/v3_cube_roles.csv", index=False)
    C.to_csv("results/v3_cube_cent.csv", index=False); T.to_csv("results/v3_cube_tasks.csv", index=False)
    print("cube values", [round(r[4], 4) for r in res])
    return pd.DataFrame(dict(method=["M0", "RBR"], value=[r[4] for r in res]))


if __name__ == "__main__":
    which = sys.argv[1]
    names = ["events", "pred", "phase", "lhs", "pareto", "trace"] if which == "all" else [which]
    for nm in names:
        t0 = time.time()
        df = globals()["exp_" + nm]()
        df.to_csv(f"results/v3_{nm}.csv", index=False)
        print(nm, len(df), "rows", round(time.time() - t0), "s", flush=True)
