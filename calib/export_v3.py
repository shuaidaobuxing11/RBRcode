"""v3 图数据导出（顶刊风格图用）。python calib/export_v3.py [scen|events|pred|phase|lhs|pareto|trace|all]"""
import sys, json, os
import numpy as np, pandas as pd
from scipy import stats
OUT = "matlab/data/"
ci = lambda x: 1.96 * np.std(x, ddof=1) / np.sqrt(len(x))


def scen():
    Mn = pd.read_csv("results/v2_main.csv")
    idx = pd.read_csv("data/firms/scenarios/scenarios_index.csv")
    ev = pd.read_csv("data/firms/events/events_index.csv"); ev["event_rank"] = np.arange(1, len(ev) + 1)
    rows = []
    for cp in ["base", "hold"]:
        P = Mn[Mn.coupling == cp].pivot_table(index=["name", "seed"], columns="method", values="value").groupby(level=0).mean() * 100
        for n, r in P.iterrows():
            rows.append(dict(name=n, coupling=cp, m0=r.M0, m1=r.M1, m2=r.M2, rbr=r.RBR, ub=r.UB,
                             g_m0=r.RBR - r.M0, g_m1=r.RBR - r.M1, g_m2=r.RBR - r.M2))
    G = pd.DataFrame(rows).merge(idx, on="name")
    G.to_csv(OUT + "v3_scen.csv", index=False)
    E = G[G.coupling == "hold"].groupby("event_rank").agg(gain=("g_m0", "mean"), n_scen=("name", "size"), tasks=("n_tasks", "mean")).reset_index()
    E = E.merge(ev[["event_rank", "lat", "lon", "start", "span_km"]], on="event_rank")
    E.to_csv(OUT + "v3_eventmap.csv", index=False)
    # 雨云图与斜率图的数据（逐场景，强耦合与松耦合）
    print(G.groupby("coupling")[["g_m0", "g_m1", "g_m2"]].agg(["mean", "median", "min"]).round(2))
    for c in ["n_tasks", "extent_km", "n_new", "m0"]:
        H = G[G.coupling == "hold"]
        r, p = stats.spearmanr(H[c], H.g_m0); print(f"spearman gain vs {c}: r={r:.2f} p={p:.2g}")


def km(durs, cens):
    """Kaplan–Meier 生存曲线：P(空缺持续时间 > t)。"""
    d = np.asarray(durs, float); c = np.asarray(cens, int)
    order = np.argsort(d); d, c = d[order], c[order]
    ts = np.unique(d[c == 0]); S = 1.0; out = [(0.0, 1.0)]
    for t in ts:
        n_risk = (d >= t).sum(); n_ev = ((d == t) & (c == 0)).sum()
        S *= 1 - n_ev / n_risk; out.append((t, S))
    return np.array(out)


def events():
    E = pd.read_csv("results/v3_events.csv")
    rows, cnt = [], []
    for m, S in E.groupby("method"):
        allv = []
        for _, r in S.iterrows():
            for cause, d, z in json.loads(r.vac_log):
                allv.append((cause, d, z))
        V = pd.DataFrame(allv, columns=["cause", "d", "cens"])
        K = km(V.d / 60, V.cens)
        for t, s in K:
            rows.append(dict(method=m, t_min=t, surv=s))
        nrun = len(S)
        for cause in ["planned_gap", "interrupted", "fail", "succ_fail"]:
            cnt.append(dict(method=m, cause=cause, per_run=(V.cause == cause).sum() / nrun,
                            med_min=float(V[V.cause == cause].d.median() / 60) if (V.cause == cause).any() else np.nan))
        print(m, "events/run %.1f, median %.1f min, p90 %.1f min" % (len(V) / nrun, V.d.median() / 60, V.d.quantile(0.9) / 60))
    pd.DataFrame(rows).to_csv(OUT + "v3_km.csv", index=False)
    pd.DataFrame(cnt).to_csv(OUT + "v3_vac_counts.csv", index=False)


def pred():
    D = pd.read_csv("results/v3_pred.csv")
    base = D[D.method == "M0"].groupby("name").value.mean() * 100
    rows = []
    for (m, sg), S in D[D.method != "M0"].groupby(["method", "pred_err"]):
        v = S.groupby("name").value.mean() * 100
        g = v - base.loc[v.index]
        vac = S.groupby("name")[["vac_planned_gap", "vac_interrupted", "vac_fail", "vac_succ_fail"]].mean().mean() / 3600
        rows.append(dict(method=m, sigma_min=sg / 60, gain=g.mean(), ci=ci(g), value=v.mean(),
                         gap=vac.vac_planned_gap, interrupted=vac.vac_interrupted, fail=vac.vac_fail, succ=vac.vac_succ_fail))
    T = pd.DataFrame(rows); T.to_csv(OUT + "v3_pred.csv", index=False); print(T.round(2).to_string())


def phase():
    D = pd.read_csv("results/v3_phase.csv")
    P = D.pivot_table(index=["B_sync", "S_snap", "name"], columns="method", values="value") * 100
    V = D.pivot_table(index=["B_sync", "S_snap", "name"], columns="method", values="vacancy") / 60
    G = pd.DataFrame(dict(d_ideal=(P.RBR_IDEAL - P.RBR_NONE), d_aoi=(P.RBR_AOI - P.RBR_NONE),
                          v_ideal=(V.RBR_IDEAL - V.RBR_NONE), v_aoi=(V.RBR_AOI - V.RBR_NONE))).groupby(level=[0, 1]).mean().reset_index()
    G.to_csv(OUT + "v3_phase.csv", index=False); print(G.round(2).to_string())


def lhs():
    D = pd.read_csv("results/v3_lhs.csv")
    names = ["q_u", "lam_cu", "lam_m", "n_cu", "B_sync", "S_snap", "sa_cold", "tau_v", "E_cu", "E_m", "eta_sw", "hold"]
    P = D.pivot_table(index=["sample", "name"], columns="method", values="value") * 100
    X = D[D.method == "RBR"].set_index(["sample", "name"])[names].astype(float)
    Y = pd.DataFrame(dict(g_m0=P.RBR - P.M0, g_m2=P.RBR - P.M2))
    J = X.join(Y).groupby(level=0).mean()                      # 每个参数样本对 2 个场景取平均
    J.to_csv(OUT + "v3_lhs_samples.csv")

    def prcc(Xm, y):
        R = np.column_stack([stats.rankdata(Xm[:, k]) for k in range(Xm.shape[1])]); ry = stats.rankdata(y)
        out = []
        for k in range(R.shape[1]):
            Z = np.column_stack([np.ones(len(ry)), np.delete(R, k, axis=1)])
            ex = R[:, k] - Z @ np.linalg.lstsq(Z, R[:, k], rcond=None)[0]
            ey = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
            out.append(np.corrcoef(ex, ey)[0, 1])
        return np.array(out)
    rows = []
    rng = np.random.default_rng(0)
    for tgt in ["g_m0", "g_m2"]:
        Xm, y = J[names].values, J[tgt].values
        base = prcc(Xm, y)
        boots = np.array([prcc(Xm[b], y[b]) for b in [rng.integers(0, len(y), len(y)) for _ in range(300)]])
        lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
        for k, nm in enumerate(names):
            rows.append(dict(target=tgt, param=nm, prcc=base[k], lo=lo[k], hi=hi[k]))
    T = pd.DataFrame(rows); T.to_csv(OUT + "v3_prcc.csv", index=False)
    print(T.round(2).to_string())
    print("LHS: P(gain_m0>0)=%.2f, mean=%.2f, P(gain_m2>0)=%.2f, mean=%.2f" % ((J.g_m0 > 0).mean(), J.g_m0.mean(), (J.g_m2 > 0).mean(), J.g_m2.mean()))


def pareto():
    D = pd.read_csv("results/v3_pareto.csv")
    D["knob"] = D["knob"].astype(float)
    base = D[D.policy == "LR"].groupby("name").value.mean() * 100
    vb = D[D.policy == "LR"].groupby("name").vacancy.mean() / 3600
    rows = []
    for (pol, kn), S in D.groupby(["policy", "knob"]):
        v = S.groupby("name").value.mean() * 100; g = v - base.loc[v.index]
        vv = S.groupby("name").vacancy.mean() / 3600 - vb.loc[v.index]
        vol = S.groupby("name").voluntary.mean()
        rows.append(dict(policy=pol, knob=kn, dv=g.mean(), dv_ci=ci(g) if pol != "LR" else 0.0, vol=vol.mean(), vol_ci=ci(vol),
                         dvac=vv.mean(), dvac_ci=ci(vv) if pol != "LR" else 0.0))
    T = pd.DataFrame(rows); T.to_csv(OUT + "v3_pareto.csv", index=False); print(T.round(3).to_string())


def trace():
    D = pd.read_csv("results/v3_trace.csv"); D.to_csv(OUT + "v3_trace.csv", index=False)
    print(D.groupby("method")[["value"]].first(), D.name.iloc[0], D.seed.iloc[0])


def surf():
    for nm, xk, yk, base in [("surfA", "q_u", "n_cu", "M0"), ("surfB", "q_u", "E_cu", "M2")]:
        D = pd.read_csv(f"results/v3_{nm}.csv")
        P = D.pivot_table(index=[xk, yk, "name"], columns="method", values="value") * 100
        V = D.pivot_table(index=[xk, yk, "name"], columns="method", values="vacancy") / 3600
        g = (P.RBR - P[base]).groupby(level=[0, 1]).agg(["mean", ci]).reset_index()
        g.columns = [xk, yk, "gain", "gain_ci"]
        g["vac_red"] = ((1 - V.RBR / V[base]) * 100).groupby(level=[0, 1]).mean().values
        g.to_csv(OUT + f"v3_{nm}.csv", index=False)
        print(nm, "gain range %.2f..%.2f, min ci %.2f" % (g.gain.min(), g.gain.max(), g.gain_ci.min()))
        print(g.pivot(index=yk, columns=xk, values="gain").round(2).to_string())


def cube():
    import shutil
    for k in ["paths", "roles", "cent", "tasks"]:
        shutil.copy(f"results/v3_cube_{k}.csv", OUT + f"v3_cube_{k}.csv")
    print(pd.read_csv("results/v3_cube.csv"))


if __name__ == "__main__":
    w = sys.argv[1] if len(sys.argv) > 1 else "all"
    for nm in (["scen", "events", "pred", "phase", "lhs", "pareto", "trace"] if w == "all" else [w]):
        print("==", nm); globals()[nm]()
