"""把主实验、消融、敏感性结果整理成 MATLAB 作图用的 CSV。"""
import numpy as np, pandas as pd
ci = lambda x: 1.96 * np.std(x, ddof=1) / np.sqrt(len(x))
R = pd.read_csv("results/v2_main.csv")
rows, vac, sw = [], [], []
for cp in ["base", "hold"]:
    S = R[R.coupling == cp]
    P = S.pivot_table(index=["name", "seed"], columns="method", values="value").groupby(level=0).mean() * 100
    for m in ["M0", "M1", "M2", "RBR", "UB", "A_noPro", "A_noTen", "A_noVol", "A_unb", "A_noSync"]:
        d0, d1 = P[m] - P.M0, P[m] - P.RBR
        rows.append(dict(coupling=cp, method=m, value=P[m].mean(), d_m0=d0.mean(), ci_m0=ci(d0) if m != "M0" else 0,
                         d_rbr=d1.mean(), ci_rbr=ci(d1) if m != "RBR" else 0))
        sub = S[S.method == m]
        vac.append(dict(coupling=cp, method=m, gap=sub.vac_planned_gap.mean() / 3600, interrupted=sub.vac_interrupted.mean() / 3600,
                        fail=sub.vac_fail.mean() / 3600, succ=sub.vac_succ_fail.mean() / 3600, total=sub.vacancy.mean() / 3600))
        sw.append(dict(coupling=cp, method=m, voluntary=sub.voluntary.mean(), planned=sub.planned.mean(), emerg=sub.emerg.mean()))
    if cp == "hold":
        pd.DataFrame(dict(m0=P.M0, rbr=P.RBR, m1=P.M1, m2=P.M2)).to_csv("matlab/data/scatter_hold.csv", index=False)
pd.DataFrame(rows).to_csv("matlab/data/main_summary.csv", index=False)
pd.DataFrame(vac).to_csv("matlab/data/main_vacancy.csv", index=False)
pd.DataFrame(sw).to_csv("matlab/data/main_switches.csv", index=False)
S = pd.read_csv("results/v2_sens.csv")
P = S.pivot_table(index=["n_cu", "lam_cu", "name", "seed"], columns="method", values="value")
V = S.pivot_table(index=["n_cu", "lam_cu", "name", "seed"], columns="method", values="vacancy")
dv = ((P.RBR - P.M0) * 100).groupby(level=[0, 1]).agg(["mean", ci]).reset_index()
dv.columns = ["n_cu", "lam", "dv", "dv_ci"]
vr = ((1 - V.RBR / V.M0.replace(0, np.nan)) * 100).groupby(level=[0, 1]).mean().reset_index(name="vac_red")
dv.merge(vr.rename(columns={"lam_cu": "lam"}), on=["n_cu", "lam"]).to_csv("matlab/data/sens.csv", index=False)
print(pd.read_csv("matlab/data/main_summary.csv").round(3).to_string())
