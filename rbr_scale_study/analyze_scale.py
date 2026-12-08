"""Summarize complete paired wildfire events, with event-clustered intervals."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
GROUP = ["cohort", "event", "k", "tiles", "method"]
ORDER = [(6,1),(12,1),(24,1),(12,2),(24,4)]
METRICS = ["value_pp","vacancy_pct","voluntary","done_pct","planned","emerg","sync_mb"]
METHODS = ["M0","M1","M2","A_unb","A_noVol","A_noTen","A_noSync"]


def stats(series):
    values = series.to_numpy(float)
    rng = np.random.default_rng(1208)
    draws = rng.choice(values, size=(10000,len(values)), replace=True)
    intervals = np.quantile(draws.mean(axis=1),[0.025,0.975])
    return dict(n=len(values),mean=values.mean(),lo=intervals[0],hi=intervals[1],
                median=np.median(values),min=values.min(),max=values.max(),
                positive=sum(values>1e-9),negative=sum(values < -1e-9),equal=sum(abs(values)<=1e-9))


def chart(d):
    face=Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
    if face.exists():
        font_manager.fontManager.addfont(str(face))
        plt.rcParams["font.family"]=font_manager.FontProperties(fname=str(face)).get_name()
    plt.rcParams.update({"axes.unicode_minus":False,"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,axes=plt.subplots(1,2,figsize=(10.6,4.4),layout="constrained")
    labels=["6扇区 · 原区域","12扇区 · 原区域","24扇区 · 原区域","12扇区 · 两块区域","24扇区 · 四块区域"]
    for i,(ax,metric,title) in enumerate(zip(axes,["value_pp","vacancy_pct"],["任务价值差（百分点）","协调职能空缺率差（百分点）"])):
        rows=d[(d.reference=="M2")&(d.cohort=="all")&(d.metric==metric)].set_index(["k","tiles"])
        ax.axvline(0,color="#79838d",ls="--",lw=1)
        for y,case in enumerate(ORDER):
            r=rows.loc[case]
            c="#11655f" if case[1]==1 else "#a84c2a"
            ax.plot([r.lo,r.hi],[y,y],color=c,lw=2)
            ax.scatter(r["mean"],y,color=c,s=38,zorder=3)
        ax.set_yticks(range(5),labels if not i else [""]*5)
        ax.invert_yaxis()
        ax.margins(y=.15)
        ax.set_xlabel(title)
        ax.grid(axis="x",alpha=.2)
    fig.suptitle("RBR 相对状态感知计划交接 M2 的配对差异（49 个火灾事件，95% 区间）")
    fig.savefig(OUT/"规模与负荷对比.png",dpi=180)
    plt.close(fig)


def main():
    raw=pd.read_csv(OUT/"逐次结果.csv")
    assert len(raw)==1960
    extra=pd.read_csv(OUT/"就绪度消融.csv")
    assert len(extra)==196
    raw=pd.concat([raw,extra],ignore_index=True)
    keys=GROUP+["seed"]
    assert not raw.duplicated(keys).any()
    assert raw.groupby(GROUP).size().eq(2).all()
    raw["value_pp"]=100*raw.value
    raw["vacancy_pct"]=100*raw.vacancy/(28800*raw.k)
    raw["done_pct"]=100*raw.done_frac
    raw["sync_mb"]=raw.sync_bytes/1e6
    cols=["vac_planned_gap","vac_fail","vac_succ_fail","vac_interrupted","vac_initial"]
    assert np.allclose(raw[cols].sum(axis=1),raw.vacancy)
    for c in cols:
        raw[c+"_pct"]=100*raw[c]/(28800*raw.k)
    metrics=METRICS+[c+"_pct" for c in cols]
    by=raw.groupby(GROUP)[metrics].mean().reset_index()
    by.groupby(["k","tiles","method"])[metrics].mean().to_csv(OUT/"方法均值.csv")
    pairs=[]
    for (k,tiles),case in by.groupby(["k","tiles"]):
        rbr=case[case.method=="RBR"].set_index(["cohort","event"])[metrics]
        for ref in METHODS:
            comparator=case[case.method==ref].set_index(["cohort","event"])[metrics]
            if comparator.empty:
                continue
            assert len(comparator)==len(rbr)==49 and comparator.index.equals(rbr.index)
            pairs.append((rbr-comparator).reset_index().assign(k=k,tiles=tiles,reference=ref))
    pairs=pd.concat(pairs,ignore_index=True)
    pairs.to_csv(OUT/"逐事件配对差.csv",index=False)
    rows=[]
    for case,group in pairs.groupby(["k","tiles","reference"]):
        for cohort,sub in [("all",group),*group.groupby("cohort")]:
            for metric in metrics:
                rows.append(dict(zip(["k","tiles","reference"],case),cohort=cohort,metric=metric,**stats(sub[metric])))
    effects=pd.DataFrame(rows)
    effects.to_csv(OUT/"配对区间.csv",index=False)
    rows=[]
    base=pairs[pairs.reference=="M2"].set_index(["k","tiles","event"]).sort_index()
    for label,case1,case2 in [("同一原区域24对6",(24,1),(6,1)),("四块区域24对原区域6",(24,4),(6,1)),
                              ("24扇区四块对原区域",(24,4),(24,1))]:
        for metric in METRICS:
            diff=base.loc[case1,metric]-base.loc[case2,metric]
            assert len(diff)==49 and not diff.isna().any()
            rows.append(dict(comparison=label,metric=metric,**stats(diff)))
    pd.DataFrame(rows).to_csv(OUT/"规模交互.csv",index=False)
    chart(effects)


if __name__=="__main__":
    main()
