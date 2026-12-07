import numpy as np, pandas as pd
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 20)
def ci(x):
    x = np.asarray(x); return 1.96 * x.std(ddof=1) / np.sqrt(len(x))
A = pd.read_csv("results/expA.csv")
print("==== A: 均值（60 个场景） ====")
g = A.groupby(["lam_m", "b", "method"]).agg(task=("task_value", "mean"), vac=("vacancy", "mean"), mvac=("mean_vac", "mean"),
                                           lost=("lost", "mean"), ev=("events", "mean"), sync=("sync", "mean")).round(3)
order = ["CAP", "FIX", "SAR", "SAR_AD", "SRP_RR", "SRP", "IDEAL"]
for (lm, b), sub in g.groupby(level=[0, 1]):
    print(f"\n-- lam_m={lm} b={b}"); print(sub.droplevel([0, 1]).loc[order])
print("\n==== A: 相对 SAR 的配对差（SRP - SAR）及 95% CI ====")
key = ["lam_m", "b", "inst", "seed"]
P = A.pivot_table(index=key, columns="method", values=["vacancy", "task_value", "lost"])
for (lm, b), sub in P.groupby(level=[0, 1]):
    dv = sub["vacancy"]["SRP"] - sub["vacancy"]["SAR"]; dt = sub["task_value"]["SRP"] - sub["task_value"]["SAR"]
    dl = sub["lost"]["SRP"] - sub["lost"]["SAR"]
    dv2 = sub["vacancy"]["SAR"] - sub["vacancy"]["CAP"]; dt2 = sub["task_value"]["SAR"] - sub["task_value"]["CAP"]
    rel = (sub["vacancy"]["SRP"].mean() / sub["vacancy"]["SAR"].mean() - 1) * 100
    win = (sub["vacancy"]["SRP"] < sub["vacancy"]["SAR"]).mean() * 100
    print(f"lam_m={lm} b={b}: SRP-SAR 空缺 {dv.mean():+.1f}±{ci(dv):.1f} ({rel:+.1f}%, 胜率{win:.0f}%), 任务 {dt.mean()*100:+.2f}±{ci(dt)*100:.2f}pp, 承诺丢失 {dl.mean():+.1f}±{ci(dl):.1f} | SAR-CAP 空缺 {dv2.mean():+.1f}±{ci(dv2):.1f}, 任务 {dt2.mean()*100:+.2f}pp")
B = pd.read_csv("results/expB.csv")
print("\n==== B ====")
print(B.groupby(["b", "switch_policy"]).agg(task=("task_value", "mean"), switches=("switches", "mean"), sw_time=("sw_time", "mean"),
                                          vac=("vacancy", "mean"), lost=("lost", "mean")).round(3))
PB = B.pivot_table(index=["b", "inst", "seed"], columns="switch_policy", values="task_value")
for b, sub in PB.groupby(level=0):
    for a, c in [("bounded", "none"), ("bounded", "global"), ("global", "none")]:
        d = sub[a] - sub[c]; print(f"b={b} {a}-{c}: 任务 {d.mean()*100:+.2f}±{ci(d)*100:.2f}pp 胜率{(d>0).mean()*100:.0f}%")
C = pd.read_csv("results/expC.csv")
print("\n==== C ====")
print(C.groupby(["pred_sigma", "fa_rate", "pred_policy"]).agg(task=("task_value", "mean"), vac=("vacancy", "mean"), switches=("switches", "mean"),
                                                          fa_sw=("fa_switch", "mean"), lost=("lost", "mean")).round(3))
