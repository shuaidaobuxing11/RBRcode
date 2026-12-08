"""Write the independent threshold-ablation report from its verified tables."""
from pathlib import Path
import pandas as pd

here=Path(__file__).resolve().parent
means=pd.read_csv(here/"策略均值.csv")
effects=pd.read_csv(here/"阈值配对差.csv")
labels={"value_pp":"送达价值占比（百分点）", "vacancy_min_per_sector":"每扇区空缺（分钟）","voluntary":"每场自愿切换（次）"}

def signed(n):
    return f"{n:+.3f}"

def direction(row):
    if row.lower>0:
        return "增加"
    if row.upper<0:
        return "减少"
    return "区间跨零，方向不确定"

lines=["# 只改变有界切换阈值的对照试验", "",
       "每场 24 个扇区、116 架平台，采用四块观测任务区拼接的 8 小时负荷。49 个火灾各取最早场景，每种规则与每个场景均使用相同的两枚种子。共比较 294 条轨迹，倍率 1 复用主试验，并独立复算首个场景的一个种子，逐一对齐全部 19 个仿真指标。", "",
       "每 300 秒检查是否出现可用且质量严格更高的替代者。累计质量差乘以扇区权重和检查间隔，达到门槛便启动自愿切换。门槛取原始候选切换代价的 0、1、2 倍。倍率 0 在首次符合质量条件的检查时切换。切换本身的准备耗时、服务停顿和容量占用继续按原仿真计入。倍率 1 为原 RBR。", "",
       "| 阈值倍率 | 平均送达价值占比（%） | 平均每扇区空缺（分钟） | 平均每场自愿切换（次） |",
       "|---:|---:|---:|---:|"]
for r in means.itertuples():
    lines.append(f"| {r.alpha} | {r.value_pp:.3f} | {r.vacancy_min_per_sector:.3f} | {r.voluntary:.3f} |")
lines.extend(["","每个事件先在两个随机种子上取配对均值。下表列出 49 个事件平均差和基于 10,000 次按事件重抽样的 95% 区间。末列为正、零、负差的事件个数。","","| 比较 | 指标 | 平均差［95% 区间］ | 差值方向 | 正 / 零 / 负 |","|---|---|---:|---|---:|"])
for r in effects.itertuples():
    lines.append(f"| {r.alpha} 减 {r.reference} | {labels[r.metric]} | {signed(r.mean)}［{signed(r.lower)}，{signed(r.upper)}］ | {direction(r)} | {r.positive} / {r.equal} / {r.negative} |")
lines.extend(["","## 结果能支持什么",""])
for a,b in [(1,0),(2,1)]:
    rows=effects[(effects.alpha==a)&(effects.reference==b)].set_index("metric")
    v=rows.loc["value_pp"]; switches=rows.loc["voluntary"]
    lines.append(f"将阈值从 {b} 倍改到 {a} 倍，平均送达价值差为 {signed(v['mean'])} 个百分点（{direction(v)}），自愿切换次数差为 {signed(switches['mean'])} 次（{direction(switches)}）。")
lines.extend(["","原消融 A_unb 同时改变了重算触发方式、候选选择目标及切换限制。这里的因果对照限于同一模拟器中的阈值倍率，其他决策与原 RBR 一致。四块任务区共享同批观测，结论适用于该构造的规模与负荷；本试验无法确定在其他负荷下的最优门槛，也无法证明理论竞争比。","","## 复跑","","在工作区根目录、已生成主实验逐次结果之后执行以下命令。运行脚本支持 SQLite 断点续跑。","","```bash","python rbr_scale_study/threshold/run.py run --workers 2","python rbr_scale_study/threshold/run.py analyze","python rbr_scale_study/threshold/report.py","```"])
(here/"阈值试验报告.md").write_text("\n".join(lines)+"\n")
