"""功效分析：用预验证的配对差异方差，估算正式实验需要多少个配对场景。"""
import numpy as np, pandas as pd
from scipy.stats import norm, ttest_rel, wilcoxon
R = pd.read_csv("results/v2_policy.csv")
R["oracle"] = R["oracle"].fillna("none") if "oracle" in R else "none"
R["cfg"] = np.where(R.oracle != "none", "LR+" + R.oracle, R.policy)
alpha = 0.05 / 7                                   # 7 个对比做 Bonferroni（保守）
za, zb = norm.ppf(1 - alpha / 2), norm.ppf(0.8)
rows = []
for cp in ["base", "hold"]:
    Pv = R[R.coupling == cp].pivot_table(index=["name", "seed"], columns="cfg", values="value") * 100
    # 场景内相关：同一场景不同种子 -> 用“场景均值”作为独立单位
    Ps = Pv.groupby(level=0).mean()
    for c in ["GR", "GRH", "GRT", "BRC", "BRS", "BRT", "PER", "LR+cont", "LR+qual"]:
        d = Ps[c] - Ps["LR"]
        sd = d.std(ddof=1); mu = d.mean()
        p = wilcoxon(d).pvalue if (d != 0).any() else 1.0
        n_obs = int(np.ceil(((za + zb) * sd / abs(mu)) ** 2)) if mu != 0 else np.inf
        n_05 = int(np.ceil(((za + zb) * sd / 0.5) ** 2))
        n_02 = int(np.ceil(((za + zb) * sd / 0.2) ** 2))
        rows.append(dict(coupling=cp, cmp=f"{c} − LR", mean_pp=round(mu, 3), sd_pp=round(sd, 3), n_scen=len(d),
                         wilcoxon_p=float(f"{p:.2g}"), N_for_observed=n_obs, N_for_0p5pp=n_05, N_for_0p2pp=n_02))
T = pd.DataFrame(rows)
print(T.to_string(index=False))
T.to_csv("results/v2_power.csv", index=False)
