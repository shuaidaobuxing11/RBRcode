"""预验证（sim2 v2.1）图表：figs/v2_*.png 与 results/v2_summary.md"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.sans-serif": ["Hiragino Sans GB", "PingFang HK", "Arial Unicode MS"], "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8984", "axes.labelcolor": "#52514e",
    "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.8,
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "font.size": 10, "legend.frameon": False,
})
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
REF, TXT = "#8a8984", "#0b0b0b"
ci = lambda x: 1.96 * np.std(x, ddof=1) / np.sqrt(len(x))
out = []


def cfg_col(R):
    o = R["oracle"].fillna("none") if "oracle" in R else pd.Series("none", index=R.index)
    return np.where(o != "none", "LR+" + o, R["policy"])


def scen_diff(S, col, a, b, val="value"):
    """以“场景”为独立单位的配对差（先对种子取均值）。"""
    P = S.pivot_table(index=["name", "seed"], columns=col, values=val).groupby(level=0).mean()
    return (P[a] - P[b]) * (100 if val == "value" else 1)


# ============================================================ 图1：策略 vs 上限
R = pd.read_csv("results/v2_policy.csv"); R["cfg"] = cfg_col(R)
order = [("GR", "GR 每次事件全局重算"), ("PER", "PER 周期重算"), ("BRC", "BRC 上一轮的 BR"),
         ("GRT", "GRT 任期感知、不计切换代价"), ("GRH", "GRH 全局重算+迟滞阈值"), ("BRT", "BRT 候选：就绪度+任期感知"),
         ("BRS", "BRS ski-rental（无预测）"), ("LR+cont", "上限：职能永不空缺"), ("LR+qual", "上限：协调质量恒为 1")]
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
out.append("## 1. 自愿重构策略与上限（相对 LR，配对，以场景为单位，95% CI）\n")
out.append("| 耦合 | 配置 | Δ任务价值 (pp) | 95% CI | 场景胜率 | 自愿切换/次 | 职能空缺 (职能·h) |")
out.append("|---|---|---|---|---|---|---|")
for ax, cp, title in zip(axes, ["base", "hold"], ["松耦合（成员有任务缓冲，成果经协调者中继）", "强耦合（无在岗协调者时成员原地等待）"]):
    S = R[R.coupling == cp]
    for y, (c, lab) in enumerate(order):
        d = scen_diff(S, "cfg", c, "LR")
        col = REF if c.startswith("LR+") else (S2 if c == "BRT" else S1)
        ax.barh(y, d.mean(), xerr=ci(d), color=col, height=0.62, capsize=3, error_kw=dict(ecolor="#52514e", lw=1))
        sub = S[S.cfg == c]
        out.append(f"| {cp} | {c} | {d.mean():+.2f} | ±{ci(d):.2f} | {(d > 0).mean()*100:.0f}% | {sub.voluntary.mean():.1f} | {sub.vacancy.mean()/3600:.2f} |")
    ax.axvline(0, color=REF, lw=1)
    ax.set_yticks(range(len(order))); ax.set_yticklabels([l for _, l in order])
    ax.set_xlabel("任务价值相对 LR（只做必要接替）的变化，百分点"); ax.set_title(title, color=TXT, fontsize=10.5, loc="left")
lr = R[(R.cfg == "LR")].groupby("coupling").value.mean()
fig.suptitle(f"图1  真实参数下，自愿重构几乎不改变任务价值；可争取的空间（灰）本身也很小   [LR 价值：松 {lr['base']:.3f} / 强 {lr['hold']:.3f}]",
             x=0.01, ha="left", color=TXT, fontsize=11.5)
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color=S1, label="基线/已有方法"), Patch(color=S2, label="候选方法 BRT"), Patch(color=REF, label="理想化上限（不可实现）")],
           loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.06, 1, 0.95)); fig.savefig("figs/v2_fig1_policies.png", dpi=160); plt.close(fig)
out.append("")

# ============================================================ 图2：空缺来源分解 + 机队规模
G = pd.read_csv("results/v2_regime.csv"); G["cfg"] = cfg_col(G)
L = G[(G.cfg == "LR") & (G.q_u == 0.85) & (G.hold == False)]
parts = [("vac_planned_gap", "计划退出时无人可接（轮换缺口）", S1), ("vac_interrupted", "交接未完成原协调者已离开", S2),
         ("vac_fail", "协调者非计划失效", S3), ("vac_succ_fail", "接替者途中失效", S4)]
fig, ax = plt.subplots(figsize=(8.6, 3.9))
labs = []
for y, ((ncu, lam), S) in enumerate(L.groupby(["n_cu", "lam_cu"])):
    left = 0.0
    for k, lab, col in parts:
        v = S[k].mean() / 3600
        ax.barh(y, v, left=left, color=col, height=0.6, edgecolor="#fcfcfb", linewidth=2, label=lab if y == 0 else None)
        left += v
    ax.text(left + 0.05, y, f"{left:.2f}", va="center", color=TXT, fontsize=9)
    labs.append(f"协调无人机 {ncu} 架，失效率 {lam:g}/h")
ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs)
ax.set_xlabel("每次 8 h 任务的累计职能空缺（职能·小时；共 6 职能 × 8 h = 48）")
ax.set_title("图2  职能空缺主要来自“轮换时无人可接”，不是故障后的接管时延", color=TXT, fontsize=11, loc="left")
ax.legend(loc="lower center", ncol=2, fontsize=8.5, bbox_to_anchor=(0.5, -0.5))
fig.tight_layout(); fig.savefig("figs/v2_fig2_vacancy.png", dpi=160); plt.close(fig)

# ============================================================ 图3：情形地图（何时重要）
rows = []
for k, S in G.groupby(["hold", "n_cu", "q_u", "lam_cu"]):
    r = dict(zip(["hold", "n_cu", "q_u", "lam_cu"], k))
    for c in ["GR", "GRH", "BRT", "BRS", "LR+cont", "LR+qual"]:
        d = scen_diff(S, "cfg", c, "LR"); r[c] = d.mean(); r[c + "_ci"] = ci(d)
    r["best"] = max(["GRH", "BRT", "BRS"], key=lambda c: r[c]); r["best_gain"] = r[r["best"]]
    rows.append(r)
M = pd.DataFrame(rows); M.to_csv("results/v2_regime_summary.csv", index=False)
fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.0), sharey=True)
for ax, hold, title in zip(axes, [False, True], ["松耦合", "强耦合（成员等待）"]):
    S = M[M.hold == hold].reset_index(drop=True)
    x = np.arange(len(S))
    for c, lab, col, mk in [("LR+qual", "上限：质量恒为 1", REF, "s"), ("LR+cont", "上限：永不空缺", REF, "^"),
                            ("BRS", "BRS ski-rental", S1, "o"), ("BRT", "BRT 候选", S2, "o"), ("GR", "GR 全局重算", S3, "v")]:
        ax.errorbar(x, S[c], yerr=S[c + "_ci"], color=col, marker=mk, ms=7, mec=col if col == REF else "#fcfcfb", mew=1.4,
                    lw=0 if col == REF else 1.4, ls="none" if col == REF else "-", capsize=2, label=lab,
                    mfc="#fcfcfb" if col == REF else col)
    ax.axhline(0, color=REF, lw=1)
    ax.set_xticks(x); ax.set_xticklabels([f"{a} | {b:g} | {c:g}" for a, b, c in zip(S.n_cu, S.q_u, S.lam_cu)], fontsize=8, rotation=40, ha="right")
    ax.set_xlabel("协调无人机架数 | 无人机协调质量 q | 非计划失效率 (/h)")
    ax.set_title(title, color=TXT, fontsize=10.5, loc="left")
axes[0].set_ylabel("相对 LR 的任务价值变化（百分点）")
fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, fontsize=8.5, bbox_to_anchor=(0.5, -0.01))
fig.suptitle("图3  情形地图：只有在无人机协调质量明显较差（q=0.6）时，可争取空间才到 4-5 pp，现有策略只拿到其中一小部分",
             x=0.01, ha="left", color=TXT, fontsize=11)
fig.tight_layout(rect=(0, 0.06, 1, 0.94)); fig.savefig("figs/v2_fig3_regime.png", dpi=160); plt.close(fig)
out.append("## 3. 情形地图（相对 LR，pp；* 表示 95% CI 不含 0）\n")
out.append("| 耦合 | 协调无人机 | q_u | 失效率/h | GR | GRH | BRT | BRS | 上限:永不空缺 | 上限:质量=1 |")
out.append("|---|---|---|---|---|---|---|---|---|---|")
for _, r in M.iterrows():
    f = lambda c: f"{r[c]:+.2f}" + ("*" if abs(r[c]) > r[c + '_ci'] else "")
    out.append(f"| {'强' if r.hold else '松'} | {r.n_cu} | {r.q_u:g} | {r.lam_cu:g} | {f('GR')} | {f('GRH')} | {f('BRT')} | {f('BRS')} | {f('LR+cont')} | {f('LR+qual')} |")
out.append("")

# ============================================================ 图4：就绪度（同步 × 接替规则 × 带宽）
D = pd.read_csv("results/v2_ready.csv"); D["cfg"] = D.sync + "/" + D.forced
fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
syncs = ["NONE", "RRF", "RRA", "AOI", "IDEAL"]
out.append("## 4. 就绪度：状态同步与接替规则（强耦合，LR；相对 RRF/SAR = 导师第 5 章思路）\n")
out.append("| 带宽 | 同步/接替规则 | Δ任务价值 (pp) | 95% CI | 职能空缺 (职能·min) |")
out.append("|---|---|---|---|---|")
for ax, bw, title in zip(axes, ["low", "tele", "mesh"], ["窄带 ≈2 kbps", "数传电台级 ≈16 kbps", "自组网级 ≈2 Mbps"]):
    S = D[D.bw == bw]
    for fr, col in [("CAP", S4), ("SAR", S3), ("TA", S2)]:
        m, e = [], []
        for sy in syncs:
            d = scen_diff(S, "cfg", f"{sy}/{fr}", "RRF/SAR"); m.append(d.mean()); e.append(ci(d))
            out.append(f"| {bw} | {sy}/{fr} | {d.mean():+.2f} | ±{ci(d):.2f} | {S[S.cfg == f'{sy}/{fr}'].vacancy.mean()/60:.0f} |")
        ax.errorbar(range(5), m, yerr=e, color=col, marker="o", ms=6, mec="#fcfcfb", mew=1.2, lw=1.6, capsize=3,
                    label={"CAP": "接替规则 CAP 能力优先", "SAR": "SAR 最短接管时间", "TA": "TA 就绪度+任期（候选）"}[fr])
    ax.axhline(0, color=REF, lw=1)
    ax.set_xticks(range(5)); ax.set_xticklabels(["不同步", "固定备份\n轮询", "自适应\n轮询", "AOI\n（候选）", "理想\n（上限）"], fontsize=8.5)
    ax.set_title(title, color=TXT, fontsize=10.5, loc="left")
axes[0].set_ylabel("相对“固定备份+最短接管”的变化（pp）")
fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=8.5, bbox_to_anchor=(0.5, -0.01))
fig.suptitle("图4  可实现的同步策略之间几乎没有差别（≤0.1 pp）；接替规则（按质量/任期 vs 最短接管）差 0.5-0.9 pp", x=0.01, ha="left", color=TXT, fontsize=11)
fig.tight_layout(rect=(0, 0.08, 1, 0.93)); fig.savefig("figs/v2_fig4_readiness.png", dpi=160); plt.close(fig)
out.append("")

# ============================================================ 图5：主动 vs 被动 + 接替可用性
try:
    A = pd.read_csv("results/v2_proactive.csv")
    var = [("reactive_advisor", "被动接替（固定备份+最短接管）"), ("reactive_best", "被动接替（AOI+TA）"),
           ("proactive_SAR", "主动计划交接 + SAR"), ("proactive_TA", "主动计划交接 + TA"),
           ("proactive_TA_relief", "主动 + TA + 提前换电保接替"), ("oracle_cont", "上限：永不空缺")]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.9), sharey=True)
    out.append("## 5. 主动计划交接 vs 被动接替（相对“被动接替（固定备份+最短接管）”）\n")
    out.append("| 耦合 | 方案 | Δ任务价值 (pp) | 95% CI | 职能空缺 (职能·h) | 其中轮换缺口 | 提前换电/次 |")
    out.append("|---|---|---|---|---|---|---|")
    for ax, cp, title in zip(axes, ["base", "hold"], ["松耦合", "强耦合（成员等待）"]):
        S = A[A.coupling == cp]
        for y, (v, lab) in enumerate(var):
            d = scen_diff(S, "variant", v, "reactive_advisor")
            col = REF if v == "oracle_cont" else (S2 if "relief" in v else S1)
            ax.barh(y, d.mean(), xerr=ci(d), color=col, height=0.6, capsize=3)
            sub = S[S.variant == v]
            es = sub.early_swaps.mean() if "early_swaps" in sub else 0
            out.append(f"| {cp} | {lab} | {d.mean():+.2f} | ±{ci(d):.2f} | {sub.vacancy.mean()/3600:.2f} | {sub.vac_planned_gap.mean()/3600:.2f} | {es:.1f} |")
        ax.axvline(0, color=REF, lw=1); ax.set_yticks(range(len(var))); ax.set_yticklabels([l for _, l in var])
        ax.set_xlabel("相对被动接替的任务价值变化（pp）"); ax.set_title(title, color=TXT, fontsize=10.5, loc="left")
    fig.suptitle("图5  相对导师第5章式“被动接替”：按质量+任期选接替者是最大杠杆，强耦合下提前交接再加约 0.4 pp", x=0.01, ha="left", color=TXT, fontsize=11)
    fig.legend(handles=[Patch(color=S1, label="可实现方案"), Patch(color=S2, label="可实现方案 + 提前换电保接替"), Patch(color=REF, label="理想化上限")],
               loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.07, 1, 0.93)); fig.savefig("figs/v2_fig5_proactive.png", dpi=160); plt.close(fig)
    out.append("")
except FileNotFoundError:
    pass

# ============================================================ 图6：理论核对（相对离线最优）
try:
    T = pd.read_csv("results/v2_theory.csv")
    pols = [("LR", "LR 只做必要接替", "#52514e"), ("GR", "GR 全局重算", S3), ("BRS", "BRS ski-rental", S1), ("BRT", "BRT（候选）", S2)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    out.append("## 6. 理论核对：单职能抽象模型，相对离线最优（DP 精确解）\n")
    out.append("| q_u | 扰动价格 κ | " + " | ".join(f"{p} 损失%" for p, _, _ in pols) + " | " + " | ".join(f"{p} 切换" for p, _, _ in pols) + " |")
    out.append("|---|---|" + "---|" * (2 * len(pols)))
    for (qu, k), S in T.groupby(["q_u", "kappa"]):
        out.append(f"| {qu:g} | {k:g} | " + " | ".join(f"{((S.OPT - S[p]) / 4.8).mean():.2f}" for p, _, _ in pols) + " | "
                   + " | ".join(f"{S[p + '_sw'].mean():.1f}" for p, _, _ in pols) + " |")
    out.append(f"\n95 分位损失：" + "，".join(f"{p} {((T.OPT - T[p]) / 4.8).quantile(0.95):.2f}%" for p, _, _ in pols) + "\n")
    for ax, qu in zip(axes, [0.6, 0.85]):
        S = T[T.q_u == qu]
        for off, (p, lab, col) in zip(np.linspace(-0.27, 0.27, 4), pols):
            g = S.groupby("kappa").apply(lambda x: (x.OPT - x[p]) / 480 * 100)
            ks = sorted(S.kappa.unique())
            m = [g[k].mean() for k in ks]; e = [ci(g[k]) for k in ks]
            ax.errorbar(np.arange(len(ks)) + off, m, yerr=e, color=col, marker="o", ms=6, ls="none", capsize=3, label=lab)
        ax.set_xticks(range(len(ks))); ax.set_xticklabels([f"κ={k:g}" for k in ks])
        ax.set_ylabel("距离线最优的损失（%）"); ax.set_title(f"无人机协调质量 q={qu:g}", color=TXT, fontsize=10.5, loc="left")
    axes[0].legend(loc="upper left", fontsize=8.5)
    fig.suptitle("图6  单职能抽象模型：BRT 与 GR 最接近离线最优、LR 最远；扰动价格 κ 增大后差距被交接次数主导", x=0.01, ha="left", color=TXT, fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig("figs/v2_fig6_theory.png", dpi=160); plt.close(fig)
except FileNotFoundError:
    pass

open("results/v2_summary.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))
