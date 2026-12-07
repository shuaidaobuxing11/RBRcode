"""说明文档用：上一轮抽象预实验 vs 真实数据预验证、各设计选择的实测效果。"""
import pandas as pd, numpy as np
ci = lambda x: 1.96 * np.std(x, ddof=1) / np.sqrt(len(x))
rows = []
# ---- 上一轮：有界重构 BR − 只修补 LR（Solomon 抽象场景）
B = pd.read_csv("results/expB.csv")
for b, S in B.groupby("b"):
    P = S.pivot_table(index=["inst", "seed"], columns="switch_policy", values="task_value") * 100
    d = P["bounded"] - P["none"]; rows.append(dict(panel="B", group="上一轮", label=f"抽象场景 b={b:g}", d=d.mean(), ci=ci(d)))
S = pd.read_csv("results/expS.csv")
for e, X in S[S.exp.str.startswith("S_B")].groupby("exp"):
    P = X.pivot_table(index=["inst", "seed"], columns="switch_policy", values="task_value") * 100
    d = P["bounded"] - P["none"]; rows.append(dict(panel="B", group="上一轮", label="抽象场景 扩规模" + ("" if e == "S_B" else "+频繁事件"), d=d.mean(), ci=ci(d)))
# ---- 真实数据：BRT − LR
R = pd.read_csv("results/v2_policy.csv"); R["oracle"] = R["oracle"].fillna("none")
R = R[R.oracle == "none"]
for cp, lab in [("base", "真实场景 松耦合"), ("hold", "真实场景 强耦合")]:
    P = R[R.coupling == cp].pivot_table(index=["name", "seed"], columns="policy", values="value").groupby(level=0).mean() * 100
    d = P["BRT"] - P["LR"]; rows.append(dict(panel="B", group="真实数据", label=lab, d=d.mean(), ci=ci(d)))
# ---- 上一轮：SRP 相对 SAR_AD 的空缺变化 (%)
A = pd.read_csv("results/expA.csv")
for (lm, b), X in A.groupby(["lam_m", "b"]):
    P = X.pivot_table(index=["inst", "seed"], columns="method", values="vacancy")
    rows.append(dict(panel="A", group="上一轮", label=f"抽象 λ{'高' if lm > 0.002 else '低'} b={b:g}", d=(P.SRP.mean() / P.SAR_AD.mean() - 1) * 100, ci=0))
# ---- 真实数据：AOI 相对 RRF 的空缺变化 (%)（强耦合，接替规则 SAR 与 TA）
Dd = pd.read_csv("results/v2_ready.csv")
for bw, lab in [("low", "窄带"), ("tele", "数传"), ("mesh", "自组网")]:
    for fr in ["SAR", "TA"]:
        X = Dd[(Dd.bw == bw) & (Dd.forced == fr)]
        P = X.pivot_table(index=["name", "seed"], columns="sync", values="vacancy")
        rows.append(dict(panel="A", group="真实数据", label=f"{lab}·{fr}", d=(P.AOI.mean() / P.RRF.mean() - 1) * 100, ci=0))
T = pd.DataFrame(rows); T.to_csv("matlab/data/story_pilot_vs_real.csv", index=False)
print(T.round(2).to_string())
# ---- 空缺来源（真实数据，LR，q=0.85，松耦合）
G = pd.read_csv("results/v2_regime.csv"); G["oracle"] = G["oracle"].fillna("none")
L = G[(G.policy == "LR") & (G.oracle == "none") & (G.q_u == 0.85) & (G.hold == False)]
V = L.groupby(["n_cu", "lam_cu"])[["vac_planned_gap", "vac_interrupted", "vac_fail", "vac_succ_fail"]].mean() / 3600
V.reset_index().to_csv("matlab/data/story_vacancy_sources.csv", index=False)
print(V.round(2))
# ---- 设计选择的实测效果（相对关闭该设计）
M = pd.read_csv("matlab/data/main_summary.csv")
eff = []
def g(cp, m): r = M[(M.coupling == cp) & (M.method == m)].iloc[0]; return -r.d_rbr, r.ci_rbr
for cp in ["base", "hold"]:
    P = R[R.coupling == cp].pivot_table(index=["name", "seed"], columns="policy", values="value").groupby(level=0).mean() * 100
    d = P["BRT"] - P["LR"]
    eff += [dict(coupling=cp, key="sync", d=g(cp, "A_noSync")[0], ci=g(cp, "A_noSync")[1]),
            dict(coupling=cp, key="brt", d=d.mean(), ci=ci(d)),
            dict(coupling=cp, key="tenure", d=g(cp, "A_noTen")[0], ci=g(cp, "A_noTen")[1]),
            dict(coupling=cp, key="vol", d=g(cp, "A_noVol")[0], ci=g(cp, "A_noVol")[1]),
            dict(coupling=cp, key="pro", d=g(cp, "A_noPro")[0], ci=g(cp, "A_noPro")[1]),
            dict(coupling=cp, key="bound", d=g(cp, "A_unb")[0], ci=g(cp, "A_unb")[1])]
E = pd.DataFrame(eff); E.to_csv("matlab/data/story_design_effects.csv", index=False); print(E.round(2).to_string())
