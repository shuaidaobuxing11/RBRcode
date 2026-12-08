"""Plot three paper-style figures from the final, event-paired simulation summaries."""
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "图集"
BLUE, ORANGE, GRAY = "#1768A3", "#BD591D", "#606C76"
for name in [os.environ.get("RBR_CJK_FONT"), "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", "SimHei"]:
    if name and any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
else:
    raise RuntimeError("Install a Chinese font and select its family name via RBR_CJK_FONT.")
plt.rcParams.update({"font.size":10.5, "axes.titlesize":12, "axes.labelsize":10.5,
                     "axes.unicode_minus":False, "pdf.fonttype":42,
                     "axes.spines.top":False, "axes.spines.right":False})

def read(path):
    return pd.read_csv(ROOT / path)

def get(table, **selectors):
    mask = np.ones(len(table), dtype=bool)
    for col, val in selectors.items():
        mask &= table[col].eq(val)
    sub = table[mask]
    assert len(sub)==1, selectors
    return sub.iloc[0]

def ci(r):
    m = r.get("mean", r.get("delta"))
    low, high = r.get("lo",r.get("lower")), r.get("hi",r.get("upper"))
    assert np.isfinite([low,m,high]).all() and low <= m <= high
    return m, low, high

def forest(ax, title, xlabel, records, labels, digits=2):
    ax.set_title(title,loc="left",pad=9,fontweight="bold")
    vals=[ci(r) for r in records]
    left=min(0,*[v[1] for v in vals]); right=max(0,*[v[2] for v in vals])
    extent=right-left
    ax.set_xlim(left-.07*extent,right+.40*extent)
    ax.axvline(0,ls="--",lw=.9,color="#80868a")
    for y,(r,label) in enumerate(zip(vals,labels)):
        m,low,high=r
        added="2025" in label
        color,mark=(ORANGE,"D") if added else (BLUE,"o")
        ax.errorbar(m,y,xerr=[[m-low],[high-m]],fmt=mark,color=color,capsize=3,lw=1.65,ms=5.5)
        ax.text(right+.07*extent,y, f"{m:+.{digits}f}",va="center",ha="left",fontsize=9.5)
    ax.set_ylim(len(vals)-.5,-.6)
    ax.set_yticks(range(len(vals)),labels)
    ax.set_xlabel(xlabel)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.grid(axis="x",alpha=.16)
    ax.tick_params(axis="y",length=0)

def page(title, foot):
    fig,axs=plt.subplots(2,2,figsize=(12,8.2))
    fig.subplots_adjust(left=.161,right=.977,bottom=.158,top=.86,wspace=.57,hspace=.69)
    fig.text(.055,.952,title,size=17,fontweight="bold",va="top")
    fig.text(.055,.085,foot,fontsize=9.4,color="#37434d",linespacing=1.55,va="top")
    return fig,axs.ravel()

def paired_scale(ax,title,unit,metric,scale,yr):
    ax.set_title(title,loc="left",pad=9,fontweight="bold")
    for offset,params,levels,key in [(-.07,(BLUE,"o"),[6,12,24],"2024"),(.07,(ORANGE,"D"),[6,24],"2025")]:
        rows=[get(scale,cohort="all",reference="M2",tiles=1,k=k,metric=metric) if key=="2024" else
              get(yr,scale=str(k),metric=metric) for k in levels]
        values=np.asarray([ci(r) for r in rows]).T
        x=np.array([[6,12,24].index(k) for k in levels])+offset
        m,low,high=values
        ax.errorbar(x,m,yerr=np.vstack((m-low,high-m)),fmt=params[1],lw=1.5,capsize=3,
                    color=params[0],label=f"{key} 年")
    ax.set_xticks(range(3),["6 / 29","12 / 58","24 / 116"])
    ax.set_xlim(-.38,2.38);ax.axhline(0,ls="--",lw=.9,color=GRAY)
    ax.set_xlabel("扇区数 / 平台数");ax.set_ylabel(unit)
    ax.grid(axis="y",alpha=.16);ax.legend(frameon=False,fontsize=9,loc="upper left",ncol=2)

def main():
    OUT.mkdir(exist_ok=True)
    s=read("配对区间.csv"); yr=read("year2025/effects.csv")
    exits=read("exits/机制配对区间.csv"); ym=read("year2025/mechanism_effects.csv")
    th=read("threshold/阈值配对差.csv")
    def scaled(metric,ref):
        return get(s,cohort="all",reference=ref,k=24,tiles=4,metric=metric)
    def e(metric,contrast):
        return get(exits,metric=metric,contrast=contrast)
    def year(metric,ref):
        return get(ym,metric=metric,reference=ref)
    def threshold(metric,a,b):
        return get(th,metric=metric,alpha=a,reference=b)
    def save(fig,name,pdf):
        fig.savefig(OUT/(name+".png"),dpi=260,facecolor="white")
        pdf.savefig(fig);plt.close(fig)
    with PdfPages(OUT/"大规模实验结果图集.pdf",metadata={"Title":"应急测绘协调职能重构：大规模实验结果"}) as pdf:
        f,a=page("图 1　规模扩大后的任务价值与协调空缺",
            "上排为自然任务区域中完整方案 RBR 减状态感知计划交接 M2；下排为 2024 年四块拼接区域中 RBR 减各基线。\n"
            "点为同一火灾内先平均种子、再对事件等权的差值，误差线为按事件重抽样的 95% 区间。2024 年 49 个事件，2025 年 16 个事件。")
        paired_scale(a[0],"(a) 原观测区域的任务价值","任务价值差（百分点）","value_pp",s,yr)
        paired_scale(a[1],"(b) 原观测区域的职能空缺率","空缺率差（百分点）","vacancy_pct",s,yr)
        refs=["M0","M1","M2"]; names=["退出后接替 M0","全局重算 M1","计划交接 M2"]
        forest(a[2],"(c) 扩区后相对三种基线的价值","任务价值差（百分点，越大越好）",[scaled("value_pp",r) for r in refs],names)
        forest(a[3],"(d) 扩区后相对三种基线的空缺","空缺率差（百分点，越小越好）",[scaled("vacancy_pct",r) for r in refs],names)
        save(f,"图1_规模与主结果",pdf)
        f,a=page("图 2　选谁接、何时接，以及如何分配同时空缺的职能",
            "116 架平台、24 个扇区。2024 年采用四块拼接区域（49 个事件），2025 年采用自然区域（16 个事件）。横线为事件配对差的 95% 区间。\n"
            "(a) 为完整方案减单项替换；(b) 为开启减关闭提前交接，误差指离场预测误差标准差；(c)(d) 为实际出现空缺后联合指派减容量约束贪心。")
        forest(a[0],"(a) 就绪度设计的独立贡献","任务价值差（百分点）",[scaled("value_pp","A_noTen"),scaled("value_pp","A_noSync")],["相对最短耗时选人","相对固定备份轮询"],3)
        forest(a[1],"(b) 可预测离场前启动交接","空缺率差（百分点）",[e("vacancy_pct","提前交接_联合_误差0"),e("vacancy_pct","提前交接_联合_误差600"),year("vacancy_pct","no_pre")],["2024 · 无附加误差","2024 · 误差 10 分钟","2025 · 无附加误差"])
        for ax,metric,title,unit in [(a[2],"value_pp","(c) 联合接替的任务价值","任务价值差（百分点）"),(a[3],"vacancy_pct","(d) 联合接替的职能空缺","空缺率差（百分点）")]:
            forest(ax,title,unit,[e(metric,"联合相对贪心_开启提前_误差0"),year(metric,"greedy")],["2024 · 扩区","2025 · 自然区域"],3)
        save(f,"图2_就绪度与退出接替",pdf)
        phases=json.loads((ROOT/"bound/phase_summary.json").read_text())
        f,a=page("图 3　自愿切换阈值的收益与两倍损失界的适用范围",
            f"上排为任务仿真，阈值倍率仅改变触发门槛，横线为 95% 事件配对区间。2024 年另审计 {phases['segments']:,} 个职能阶段，重复启动阶段数为 {phases['repeated_segments']}。\n"
            "下排为单独的固定状态模型，纵轴均为局部决策损失除以离线最优损失。虚线标出 2 倍；(d) 优质席位占 75%，每个规模每种顺序使用 200 组权重。")
        labs=["2024 · 原阈值减零","2024 · 双倍减原值","2025 · 原阈值减零"]
        for ax,metric,title,unit in [(a[0],"voluntary","(a) 每场自愿切换次数","切换次数差（次 / 场）"),(a[1],"value_pp","(b) 阈值对任务价值的影响","任务价值差（百分点）")]:
            forest(ax,title,unit,[threshold(metric,1,0),threshold(metric,2,1),year(metric,"zero")],labs,3 if metric=="value_pp" else 2)
        w=read("bound/capacity_witness.csv")
        one=get(w,air_members="[3]",seconds=60)
        four=get(w,air_members="[0, 0, 0, 3]",seconds=1800)
        ax=a[2];ax.set_title("(c) 可复现的局部损失反例",loc="left",fontweight="bold",pad=9)
        bars=ax.bar(range(3),[one.ratio,four.ratio,four.continuous_ratio],color=[BLUE,BLUE,ORANGE],width=.55)
        ax.bar_label(bars,fmt="%.2f",padding=3,fontsize=10);ax.axhline(2,ls="--",color=GRAY,lw=1)
        ax.set_ylim(0,5.3);ax.set_ylabel("局部损失比");ax.set_xticks(range(3),["单职能 60 秒\n原计时","四职能 1,800 秒\n原计时","四职能 1,800 秒\n连续计时"],fontsize=9);ax.grid(axis="y",alpha=.15)
        cap=read("bound/shared_capacity_summary.csv");ax=a[3]
        ax.set_title("(d) 共享容量与职能遍历顺序",loc="left",fontweight="bold",pad=9)
        for key,label,col,marker,ls in [("low_first","低权重优先",ORANGE,"D","-"),("as_drawn","抽取顺序",BLUE,"o","--"),("high_first","高权重优先",GRAY,"s",":")]:
            sub=cap[(cap.fraction==.75)&(cap.order==key)].sort_values("roles")
            assert len(sub)==6
            ax.plot(range(6),sub["median"],marker=marker,ls=ls,color=col,lw=1.6,ms=4.5,label=label)
        ax.axhline(2,ls="--",color=GRAY,lw=1);ax.set_xticks(range(6),sub.roles)
        ax.set_ylim(.83,3.2);ax.set_ylabel("局部损失比中位数");ax.set_xlabel("职能数");ax.grid(axis="y",alpha=.15)
        ax.legend(loc="upper center",ncol=3,frameon=False,fontsize=8.2,columnspacing=.7,handlelength=1.8)
        save(f,"图3_自愿切换与理论边界",pdf)

if __name__=="__main__":
    main()
