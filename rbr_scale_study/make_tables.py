"""Build the numerical appendix directly from the completed paired summaries."""
from pathlib import Path
import pandas as pd

OUT=Path(__file__).resolve().parent


def interval(row):
    digits = 3 if min(abs(row["mean"]), abs(row.lo), abs(row.hi)) < 0.02 else 2
    return f"{row['mean']:+.{digits}f}［{row.lo:+.{digits}f}，{row.hi:+.{digits}f}］"


def main():
    summary=pd.read_csv(OUT/"配对区间.csv")
    means=pd.read_csv(OUT/"方法均值.csv").set_index(["k","tiles","method"])
    effect=summary[summary.cohort=="all"].set_index(["k","tiles","reference","metric"])
    out=["# 扩展实验数值附表","",
         "每个区间按火灾事件配对重抽样。价值与空缺率均用百分点表达。空缺率是各扇区的空缺秒数之和，除以扇区数和整场时长。自愿切换按整场次数计。","",
         "## 机队与任务规模","","|扇区、区域|平台|RBR 任务价值|M2 任务价值|价值差与 95% 区间|价值改善事件|空缺率差与 95% 区间|",
         "|---|---:|---:|---:|---|---:|---|"]
    for k,tiles in [(6,1),(12,1),(24,1),(12,2),(24,4)]:
        row=effect.loc[k,tiles,"M2","value_pp"]
        label="原观测区域" if tiles==1 else f"{tiles}块拼接区域"
        out.append(f"|{k}，{label}|{29*k//6}|{means.loc[(k,tiles,'RBR'),'value_pp']:.2f}%|{means.loc[(k,tiles,'M2'),'value_pp']:.2f}%|{interval(row)}|{int(row.positive)}/49|{interval(effect.loc[k,tiles,'M2','vacancy_pct'])}|")
    out+=["","## 最大机队同时扩大任务区域","","|完整 RBR 相对的对照|价值差与 95% 区间|自愿切换次数差与 95% 区间|空缺率差与 95% 区间|",
          "|---|---|---|---|"]
    for key,label in [("M0","退出后接替 M0"),("M1","事件触发全局重算 M1"),("M2","状态感知计划交接 M2"),
                      ("A_noTen","以最短接管耗时替代就绪度与任期代价"),("A_noSync","切回固定备份与轮询"),
                      ("A_unb","切回事件驱动全局重算，保留其他模块"),("A_noVol","只做必要接替，关闭自愿切换")]:
        row=effect.loc[24,4,key]
        out.append("|"+"|".join([label,*[interval(row.loc[m]) for m in ["value_pp","voluntary","vacancy_pct"]]])+"|")
    out+=["","## 可预测退出与容量约束联合接替","","|配对策略|价值差与 95% 区间|空缺率差与 95% 区间|计划退出相关空缺率差|原持有人随机退出相关空缺率差|",
          "|---|---|---|---|---|"]
    exits=pd.read_csv(OUT/"exits/机制配对区间.csv").set_index(["contrast","metric"])
    for key,label in [("提前交接_联合_误差0","开启提前交接，联合指派，准确预测"),
                      ("提前交接_贪心_误差0","开启提前交接，贪心指派，准确预测"),
                      ("提前交接_联合_误差600","开启提前交接，联合指派，预测误差标准差 10 分钟"),
                      ("联合相对贪心_开启提前_误差0","联合相对容量约束贪心，开启提前交接"),
                      ("联合相对贪心_关闭提前_误差0","联合相对容量约束贪心，关闭提前交接")]:
        out.append("|"+"|".join([label,*[interval(exits.loc[key,m]) for m in ["value_pp","vacancy_pct","predictable_pct","random_pct"]]])+"|")
    out+=["","## 只调整自愿切换阈值","","|对照|任务价值差，百分点|每次任务自愿切换次数差|每扇区空缺分钟差|","|---|---|---|---|"]
    th=pd.read_csv(OUT/"threshold/阈值配对差.csv").rename(columns={"lower":"lo","upper":"hi"}).set_index(["alpha","reference","metric"])
    for a,b in [(1,0),(2,1)]:
        out.append("|"+"|".join([f"{a} 倍相对 {b} 倍",*[interval(th.loc[a,b,m]) for m in ["value_pp","voluntary","vacancy_min_per_sector"]]])+"|")
    (OUT/"数值附表.md").write_text("\n".join(out)+"\n")


if __name__=="__main__":
    main()
