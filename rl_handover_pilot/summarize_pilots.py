"""Produce event-weighted paired summaries for all frozen policies and test sets."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
import pandas as pd

import pilot

ROOT = pilot.OUT
selection = json.loads((ROOT / "frozen_comparators.json").read_text())
nested = json.loads((ROOT / "three_actions/frozen_selection.json").read_text())
reserve = json.loads((ROOT / "reserve/frozen_selection.json").read_text())
IDENT = ["rule", "fire", "scenario", "sigma", "seed"]


def pair_stats(df, direction, stage, agent, reference, comparison):
    # Each row has one complete rollout. Fire is the independent grouping unit.
    raw = df[df.rule.isin([agent,reference])]
    columns = ["interruption", "value", "longest"]
    by_key = raw.groupby(IDENT)[columns]
    assert (by_key.max() - by_key.min()).abs().max().max() < 1e-8
    d = raw.drop_duplicates(IDENT)
    keys = IDENT[1:]
    assert set(d[d.rule==agent][keys].itertuples(index=False,name=None)) == set(
        d[d.rule==reference][keys].itertuples(index=False,name=None))
    counts = d.groupby("rule").size()
    assert len(set(counts)) == 1
    rows = pilot.paired(d, agent, reference, direction, stage, "all")
    for r in rows:
        r.update(comparison=comparison, scenes=d.scenario.nunique(), runs_per_rule=int(counts.iloc[0]))
    return rows


def main():
    rows = []
    for stage in ["test","stress","external","external_matched"]:
        stem = stage if stage != "external_matched" else "external"
        sources = [ROOT / f"{stem}_rollouts.csv", ROOT / "three_actions" / f"{stem}_rollouts.csv"]
        if stage == "external_matched":
            sources.append(ROOT / "external_clean_rollouts.csv")
        df = pd.concat([pd.read_csv(p) for p in sources if p.exists()],ignore_index=True)
        if stage == "external_matched":
            df = df[df.sigma <= 300]
        for direction, selected in [("初版启动时机",selection["timing"]),("启动时机",nested),
                                    ("接替人选",selection["candidate"])]:
            for comparison, ref in [("调优简单规则",selected["control"]),("最佳单因素",selected["one_factor"]),("原可行性规则","base")]:
                rows.extend(pair_stats(df,direction,stage,selected["agent"],ref,comparison))
            rows.extend(pair_stats(df,direction,stage,selected["control"],"base","简单规则相对原规则"))
    resource_rows = []
    for stage in ["test","external"]:
        src = ROOT / "reserve" / f"{stage}_rollouts.csv"
        if not src.exists():
            continue
        d = pd.read_csv(src)
        for comparison, reference in [("调优简单规则",reserve["control"]),("关闭提前换电","off"),
                                       ("每小时一份","meter"),("预算先到先用","greedy"),("无预算上限","unlimited")]:
            rows.extend(pair_stats(d,"备用机提前轮换",stage,reserve["agent"],reference,comparison))
        rows.extend(pair_stats(d,"备用机提前轮换",stage,reserve["control"],"off","简单规则相对关闭"))
        resource_rows.append(d.groupby(["rule","fire"])[["swaps","interruption","value","longest"]].mean().groupby("rule").mean().reset_index().assign(stage=stage))
    pd.concat(resource_rows).to_csv(ROOT / "备用机资源代价.csv",index=False)
    supplementary = [
        ROOT / "timing_followup_effects.csv", ROOT / "timing_mechanism_effects.csv", ROOT / "reserve/budget_effects.csv",
        ROOT / "reserve/dispatch_effects.csv", ROOT / "reserve/repeat_effects.csv",
    ]
    frame = pd.DataFrame(rows)
    for src in supplementary:
        if src.is_file():
            extra = pd.read_csv(src)
            extra["comparison"] = "补充验证"
            frame = pd.concat([frame, extra], ignore_index=True)
    frame.to_csv(ROOT / "验收指标.csv",index=False)
    for fp in ["/System/Library/Fonts/Hiragino Sans GB.ttc","/System/Library/Fonts/STHeiti Light.ttc"]:
        if Path(fp).exists():
            font_manager.fontManager.addfont(fp)
            plt.rcParams["font.family"]=font_manager.FontProperties(fname=fp).get_name()
            break
    plt.rcParams.update({"axes.unicode_minus":False,"font.size":10,"axes.spines.top":False,
                         "axes.spines.right":False,"axes.spines.left":False})
    fig,axes=plt.subplots(1,2,figsize=(9.7,4.3),constrained_layout=True)
    for ax,metric,xlabel in zip(axes,["interruption","value"],["总中断变化（扇区·分钟）","任务价值变化（百分点）"]):
        ax.axvline(0,color="#555555",lw=1,ls="--")
        if metric=="value":
            ax.axvline(-pilot.VALUE_MARGIN,color="#9a7641",lw=1,ls=":")
        labels=[];ticks=[]
        for g, (direction, label, reference) in enumerate([
            ("初版启动时机","按状态启动 vs 固定6分钟","调优简单规则"),
            ("接替人选","换接替者 vs 原选人","原可行性规则"),
            ("备用机提前轮换","分时换电 vs 关闭","关闭提前换电"),
        ]):
            for k,stage in enumerate(["test","external"]):
                cond=(frame.metric==metric)&(frame.direction==direction)&(frame.stage==stage)&(frame.comparison==reference)
                if not cond.any():
                    continue
                r=frame[cond].iloc[0]; y=g*3+k
                color=["#246961","#ad5130"][k]
                ax.plot([r.lo,r.hi],[y,y],color=color,lw=2.4); ax.scatter(r.delta,y,color=color,s=34,zorder=3)
                labels.append(label+" · "+["内部留出","新增事件"][k]);ticks.append(y)
        ax.set_yticks(ticks, labels if metric == "interruption" else [""] * len(labels))
        ax.invert_yaxis();ax.tick_params(axis="y",length=0)
        ax.set_xlabel(xlabel);ax.grid(axis="x",color="#dddddd",lw=.5)
    fig.suptitle("三项决策在内部留出与新增事件上的配对差异（95% 区间）",fontsize=13)
    fig.savefig(ROOT/"三个方向的留出结果.png",dpi=220,bbox_inches="tight")

if __name__ == "__main__":
    main()
