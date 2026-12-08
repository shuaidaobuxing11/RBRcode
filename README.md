# 有人／无人机应急测绘交接实验

Python 仿真与 MATLAB 绘图源码。仿真模型见 `sim2.py`，主实验和补充实验入口为 `run_v2.py`、`run_v3.py`。

安装依赖后，在仓库根目录运行实验。仓库内提供派生的火场任务场景、配对仿真结果和复现图。

`audit_handover.py` 运行两扇区算例并复跑实际火点构造的场景，记录计划交接时可按期服务的容量冲突。

`compare_handover_order.py` 对比原 RBR、仅排序、仅修改按期接任的候选筛选与触发规则、排序加筛选四组。排序优先处理有资格按时接任的候选较少、且现任预计退出更早的扇区。所有组采用相同火灾、随机种子和 RBR 参数。

```sh
python compare_handover_order.py data/firms/scenarios --coupling both
```

输出 `results/handover_order.csv`。`interruption_s` 是各扇区无有效协调者的仿真步时长之和，含交接末段停顿。`longest_interruption_s` 是单扇区最长连续中断。终端输出按火灾事件重采样的配对差值区间。

## 按研究问题阅读源码

| 想弄清的问题 | 从哪里开始 |
|---|---|
| 每个仿真步先接管还是先切换，任务价值在哪里计算？ | [Sim2.run](sim2.py#L651)，顺着一次时间步看 |
| 候选人接得快但很快又要返航，代码如何衡量？ | [forced_cost 和 tenure_cost](sim2.py#L257-L277) |
| 哪些续航退出会触发提前交接？ | [planned_handovers](sim2.py#L587-L602)，对照 [holder_leaves](sim2.py#L333-L358) 看计划退出和突发失效的后果 |
| 一人离场、多个职能空缺，怎样做到不超容量？ | [_lsa](sim2.py#L245-L255) 与 [fill_vacancies](sim2.py#L642-L649)。[仅替换实际接替的对照](rbr_scale_study/exits/actual_assignment.py#L13-L27) 区分预选备份与实际接管 |
| 为什么有时主动切、有时继续等？ | [ski_rental](sim2.py#L567-L585) 累计质量收益，[switch_cost](sim2.py#L530-L532) 给出阈值。[局部损失的离线最优与反例](rbr_scale_study/bound/check_bound.py#L61) |
| 116 架机的实验怎样从 29 架扩出来？ | [规模、负荷与对照方法](rbr_scale_study/run_scale.py#L20)，[大规模结果与判读](rbr_scale_study/研究结论.md) |

## 实验与复跑

- [原稿实验逐图核对](复现核对说明.md)覆盖 17 幅图。用仓库内的绘图输入可直接进入 matlab 目录运行 render_document。从头重建原稿数据还需要 2024 年 FIRMS 年度文件、PX4 日志元数据与 Solomon 原始实例；快照对应的散列记录在[输入清单](logs/原始输入_SHA256.txt)。
- [交接时机、人选与备用机预实验](rl_handover_pilot/预实验验收报告.md)保留了策略、训练与留出结果。[运行脚本](rl_handover_pilot/复跑预实验.sh)默认使用仓库内已经构造好的场景。
- [大规模扩展与跨年复核](rbr_scale_study/复跑说明.md)包括 2024 年 49 个火灾事件和 2025 年 16 个自然火场。[结果附表](rbr_scale_study/数值附表.md)对照任务价值与职能空缺率，[理论核验](rbr_scale_study/bound/理论与实验证据.md)说明两倍损失界的条件。

快速核验从六种方法、十九项指标和已保存结果的配对分析开始。在仓库根目录执行以下命令。

```bash
python3 -m pip install -r requirements.txt
python3 rbr_scale_study/parity_check.py
python3 rbr_scale_study/analyze_scale.py
python3 rbr_scale_study/exits/analyze_exits.py
python3 rbr_scale_study/make_tables.py
```

[大规模实验结果图集（PDF）](rbr_scale_study/图集/大规模实验结果图集.pdf)分三页展示规模效应、提前交接与联合接替、自愿切换与理论边界。[绘图脚本](rbr_scale_study/plot_paper_figures.py)从仓库的结果表重新生成图集。
