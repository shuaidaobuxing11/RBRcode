# 有人／无人机应急测绘交接实验

Python 仿真与 MATLAB 绘图源码。仿真模型见 `sim2.py`，主实验和补充实验入口为 `run_v2.py`、`run_v3.py`。

安装 `requirements.txt` 中的依赖。主实验和补充实验在本目录运行，并需要原实验目录的 `data/firms/scenarios/` 下的场景 CSV 与索引。原始数据、结果、图件和虚拟环境由本地单独保存。

`audit_handover.py` 运行两扇区算例并复跑实际火点构造的场景，记录计划交接时可按期服务的容量冲突。
