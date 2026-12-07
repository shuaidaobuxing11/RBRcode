"""生成预实验图表与汇总表：figs/*.png, results/summary.md"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.sans-serif": ["Hiragino Sans GB", "PingFang HK", "Arial Unicode MS"], "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8a8984", "axes.labelcolor": "#52514e",
    "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.8,
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "font.size": 10, "legend.frameon": False,
})
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"   # 参考调色板前四槽（固定顺序）
REF = "#8a8984"
TXT = "#0b0b0b"

def ci(x):
    x = np.asarray(x, float); return 1.96 * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0

out = []
# ------------------------------------------------------------------ A
A = pd.read_csv("results/expA.csv")
series = [("SRP", "SRP 主动接替就绪（候选）", S1, "-"), ("SAR_AD", "SAR_AD 状态感知+备份重选", S2, "-"),
          ("SAR", "SAR 状态感知+固定备份（导师思路）", S3, "-"), ("CAP", "CAP 能力优先", S4, "-"),
          ("IDEAL", "IDEAL 副本始终最新（下界）", REF, "--")]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, lm, title in zip(axes, [0.0012, 0.0024], ["有人机退出率 低", "有人机退出率 高（多职能同时缺位更频繁）"]):
    sub = A[A.lam_m == lm]
    for key, lab, col, ls in series:
        g = sub[sub.method == key].groupby("b")["vacancy"]
        m, e = g.mean(), g.apply(ci)
        ax.errorbar(m.index, m.values, yerr=e.values, color=col, ls=ls, lw=2, marker="o", ms=6,
                    mec="#fcfcfb", mew=1.5, capsize=3, label=lab)
    ax.set_xscale("log", base=2); ax.set_xticks([0.05, 0.1, 0.2, 0.4]); ax.set_xticklabels(["0.05", "0.1", "0.2", "0.4"])
    ax.set_xlabel("状态同步预算（时隙 / 单位时间）"); ax.set_title(title, color=TXT, fontsize=11, loc="left")
axes[0].set_ylabel("每次运行累计职能空缺时长（越低越好）")
fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=9, bbox_to_anchor=(0.5, -0.02))
fig.suptitle("实验A  协调节点退出后的职能空缺：60 个场景均值 ± 95% CI", x=0.01, ha="left", color=TXT, fontsize=12)
fig.tight_layout(rect=(0, 0.1, 1, 1)); fig.savefig("figs/expA_vacancy.png", dpi=160); plt.close(fig)

key = ["lam_m", "b", "inst", "seed"]
P = A.pivot_table(index=key, columns="method", values=["vacancy", "task_value", "lost"])
out.append("## 实验A 配对比较（同一场景、同一故障序列）\n")
out.append("| 有人机退出率 | 同步预算 b | SRP vs SAR 空缺 | SRP vs SAR_AD 空缺 | SRP vs SAR_AD 任务价值 | SRP vs SAR_AD 承诺丢失 | SAR vs CAP 空缺 |")
out.append("|---|---|---|---|---|---|---|")
for (lm, b), sub in P.groupby(level=[0, 1]):
    v, tv, lo = sub["vacancy"], sub["task_value"], sub["lost"]
    r1 = (v.SRP.mean() / v.SAR.mean() - 1) * 100
    r2 = (v.SRP.mean() / v.SAR_AD.mean() - 1) * 100
    d2 = v.SRP - v.SAR_AD
    dt = (tv.SRP - tv.SAR_AD) * 100
    dl = lo.SRP - lo.SAR_AD
    r3 = (v.SAR.mean() / v.CAP.mean() - 1) * 100
    out.append(f"| {'低' if lm < 0.002 else '高'} | {b} | {r1:+.0f}% | {r2:+.0f}%（{d2.mean():+.0f}±{ci(d2):.0f}，胜率{(d2 < 0).mean()*100:.0f}%） | "
               f"{dt.mean():+.2f}±{ci(dt):.2f} pp | {dl.mean():+.1f}±{ci(dl):.1f} | {r3:+.0f}% |")
out.append("")
mt = A.groupby(["lam_m", "b", "method"]).agg(task=("task_value", "mean"), vac=("vacancy", "mean"), lost=("lost", "mean"), sync=("sync", "mean")).reset_index()
out.append("### 实验A 各方法均值（b=0.1）\n")
out.append("| 有人机退出率 | 方法 | 任务价值 | 累计空缺 | 承诺丢失 | 实际同步次数 |")
out.append("|---|---|---|---|---|---|")
for lm in [0.0012, 0.0024]:
    for meth in ["CAP", "FIX", "SAR", "SAR_AD", "SRP_RR", "SRP", "IDEAL"]:
        r = mt[(mt.lam_m == lm) & (mt.b == 0.1) & (mt.method == meth)].iloc[0]
        out.append(f"| {'低' if lm < 0.002 else '高'} | {meth} | {r.task:.3f} | {r.vac:.0f} | {r.lost:.1f} | {r.sync:.0f} |")
out.append("")

# ------------------------------------------------------------------ B
B = pd.read_csv("results/expB.csv")
fig, ax = plt.subplots(figsize=(6.6, 4.2))
lab = {"none": ("LR 只修补空缺（基线）", S3), "global": ("GR 每次事件全局重算", S2), "bounded": ("BR 计入切换代价（候选）", S1)}
PBx = B.pivot_table(index=["b", "inst", "seed"], columns="switch_policy", values=["task_value", "switches"])
for pol in ["none", "global", "bounded"]:
    for b, mk in [(0.1, "o"), (0.2, "s")]:
        sub = PBx.xs(b, level=0)
        d = (sub["task_value"][pol] - sub["task_value"]["none"]) * 100
        sw = sub["switches"][pol]
        ax.errorbar(sw.mean(), d.mean(), xerr=ci(sw), yerr=ci(d), color=lab[pol][1], marker=mk, ms=9, mec="#fcfcfb",
                    mew=1.5, capsize=3, lw=1.5, ls="none", label=lab[pol][0] if b == 0.1 else None)
    sub = PBx.xs(0.1, level=0)
    ax.annotate(lab[pol][0].split(" ")[0], (sub["switches"][pol].mean(), (sub["task_value"][pol] - sub["task_value"]["none"]).mean() * 100),
                xytext=(10, -4), textcoords="offset points", color=TXT, fontsize=9)
ax.axhline(0, color=REF, lw=1)
ax.set_xlabel("每次运行主动切换次数（重构代价，越少越好）"); ax.set_ylabel("任务价值相对 LR 的提升（百分点，配对）")
ax.set_title("实验B  重构代价与任务收益（圆点 b=0.1，方块 b=0.2；误差棒为配对 95% CI）", color=TXT, fontsize=10.5, loc="left")
ax.legend(loc="lower right", fontsize=8.5)
fig.tight_layout(); fig.savefig("figs/expB_pareto.png", dpi=160); plt.close(fig)
out.append("## 实验B 配对比较\n")
out.append("| b | 策略 | 任务价值 | 主动切换次数 | 切换耗时合计 |")
out.append("|---|---|---|---|---|")
for (b, pol), s in B.groupby(["b", "switch_policy"]):
    out.append(f"| {b} | {pol} | {s.task_value.mean():.3f}±{ci(s.task_value):.3f} | {s.switches.mean():.1f} | {s.sw_time.mean():.0f} |")
PB = B.pivot_table(index=["b", "inst", "seed"], columns="switch_policy", values=["task_value", "switches"])
out.append("")
for b, sub in PB.groupby(level=0):
    for a, c in [("bounded", "none"), ("bounded", "global"), ("global", "none")]:
        d = (sub["task_value"][a] - sub["task_value"][c]) * 100
        out.append(f"- b={b}，{a} − {c}：任务价值 {d.mean():+.2f}±{ci(d):.2f} pp，配对胜率 {(d > 0).mean()*100:.0f}%（平局 {(d == 0).mean()*100:.0f}%）")
out.append("")

# ------------------------------------------------------------------ C
C = pd.read_csv("results/expC.csv")
fig, axes = plt.subplots(1, 2, figsize=(11, 4.0), sharey=True)
labc = [("trust", "TRUST 完全信任预警、提前切换", S2), ("robust", "ROBUST 预警仅用于预热备份（候选）", S1)]
PCx = C.pivot_table(index=["pred_sigma", "fa_rate", "inst", "seed"], columns="pred_policy", values="task_value")
for ax, sg, title in zip(axes, [0.0, 30.0], ["预警提前量准确", "预警提前量误差 σ=30（部分预警来不及）"]):
    sub = PCx.xs(sg, level=0)
    for pol, lb, col in labc:
        d = (sub[pol] - sub["none"]) * 100
        g = d.groupby(level=0); m, e = g.mean(), g.apply(ci)
        ax.errorbar(np.arange(len(m)), m.values, yerr=e.values, color=col, lw=2, marker="o", ms=6, mec="#fcfcfb",
                    mew=1.5, capsize=3, label=lb)
    ax.axhline(0, color=REF, lw=1.2, ls="--", label="NONE 不用预警（基线 = 0）")
    ax.set_xticks(range(4)); ax.set_xticklabels(["0", "0.0005", "0.001", "0.002"])
    ax.set_xlabel("误报率（每平台每单位时间）"); ax.set_title(title, color=TXT, fontsize=11, loc="left")
axes[0].set_ylabel("任务价值相对 NONE 的变化（百分点，配对）")
axes[0].legend(loc="lower left", fontsize=8.5)
fig.suptitle("实验C  有/无故障预告：完全信任预警在误报下失效，鲁棒用法稳定获益", x=0.01, ha="left", color=TXT, fontsize=12)
fig.tight_layout(); fig.savefig("figs/expC_prediction.png", dpi=160); plt.close(fig)
out.append("## 实验C 各策略均值\n")
out.append("| 提前量误差σ | 误报率 | 策略 | 任务价值 | 累计空缺 | 主动切换 | 误报引发切换 |")
out.append("|---|---|---|---|---|---|---|")
for (sg, fa, pol), s in C.groupby(["pred_sigma", "fa_rate", "pred_policy"]):
    out.append(f"| {sg:g} | {fa:g} | {pol} | {s.task_value.mean():.3f} | {s.vacancy.mean():.0f} | {s.switches.mean():.1f} | {s.fa_switch.mean():.1f} |")
PC = C.pivot_table(index=["pred_sigma", "fa_rate", "inst", "seed"], columns="pred_policy", values="task_value")
out.append("")
for (sg, fa), sub in PC.groupby(level=[0, 1]):
    d1 = (sub.robust - sub.none) * 100; d2 = (sub.robust - sub.trust) * 100
    out.append(f"- σ={sg:g}，误报率={fa:g}：ROBUST−NONE {d1.mean():+.2f}±{ci(d1):.2f} pp；ROBUST−TRUST {d2.mean():+.2f}±{ci(d2):.2f} pp")
open("results/summary.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))
