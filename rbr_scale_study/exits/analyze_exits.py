"""Audit factual assignment calls and compare paired whole-mission outcomes."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from analyze_scale import stats


def main():
    raw=pd.read_csv(HERE/"最终退出结果.csv")
    main=pd.read_csv(HERE.parent/"逐次结果.csv")
    baseline=main[(main.k==24)&(main.tiles==4)&(main.method=="RBR")].set_index(["event","seed"]).sort_index()
    original=raw[raw.planned_on & raw.joint & (raw.sigma==0)].set_index(["event","seed"]).sort_index()
    metrics=["done_frac","value","vacancy","vac_events","early_swaps","emerg","planned","voluntary","pause",
             "lost_bytes","sync_bytes","replans","nohandover","switches","vac_fail","vac_succ_fail",
             "vac_planned_gap","vac_interrupted","vac_initial"]
    combined=pd.read_csv(HERE/"逐次退出结果.csv")
    id_cols=["event","seed","planned_on","sigma"]
    old_joint=combined[combined.joint & (combined.sigma==0)].set_index(id_cols).sort_index()
    new_joint=raw[raw.joint & (raw.sigma==0)].set_index(id_cols).sort_index()
    assert len(new_joint)==196 and old_joint.index.equals(new_joint.index)
    assert np.allclose(old_joint[metrics],new_joint[metrics],rtol=1e-10,atol=1e-10)
    assert baseline.index.equals(original.index) and len(original)==98
    delta=np.abs(baseline[metrics]-original[metrics])
    assert np.allclose(baseline[metrics],original[metrics],atol=1e-10,rtol=1e-10)
    (HERE/"与原RBR核对.txt").write_text(f"98 pairs × 19 scientific metrics; max abs diff {delta.max().max():g}\n")
    audit=["multi_batches","multi_assignments","different_batches","lower_cost_batches","cost_saved","greedy_cost",
           "planned_multi_exit","random_multi_exit","planned_exit_with_roles","random_exit_with_roles",
           "phase_roles","phase_with_vol","phase_violations"]
    groups=["planned_on","joint","sigma"]
    assert not raw.duplicated(["event","seed",*groups]).any() and raw.groupby(groups).size().eq(98).all()
    summary=raw.groupby(groups)[audit].sum(min_count=1)
    summary["phase_max"]=raw.groupby(groups).phase_max.max()
    summary.to_csv(HERE/"联合决策与阶段计数.csv")
    raw["value_pp"]=100*raw.value
    raw["vacancy_pct"]=100*raw.vacancy/(24*28800)
    raw["predictable_pct"]=100*(raw.vac_planned_gap+raw.vac_interrupted)/(24*28800)
    raw["random_pct"]=100*raw.vac_fail/(24*28800)
    v=["value_pp","vacancy_pct","predictable_pct","random_pct","planned","emerg","voluntary"]
    scenarios=raw.groupby(groups+["event"])[v].mean().sort_index()
    contrasts=[("提前交接_联合_误差0",(True,True,0),(False,True,0)),
               ("提前交接_贪心_误差0",(True,False,0),(False,False,0)),
               ("联合相对贪心_开启提前_误差0",(True,True,0),(True,False,0)),
               ("联合相对贪心_关闭提前_误差0",(False,True,0),(False,False,0)),
               ("提前交接_联合_误差600",(True,True,600),(False,True,600))]
    effects={}
    for label,a,b in contrasts:
        effects[label]=scenarios.loc[a]-scenarios.loc[b]
    effects["联合与提前的交互"]=effects[contrasts[2][0]]-effects[contrasts[3][0]]
    rows=[]
    for label,ds in effects.items():
        assert len(ds)==49 and not ds.isna().any().any()
        for metric in v:
            rows.append(dict(contrast=label,metric=metric,**stats(ds[metric])))
    pd.DataFrame(rows).to_csv(HERE/"机制配对区间.csv",index=False)

if __name__=="__main__":
    main()
