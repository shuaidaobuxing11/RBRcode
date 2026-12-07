% 说明图1 选题分析过程（蛇形流程，风格同方法流程图）
C = drawlib.C;
ax = drawlib.canvas(18, 14.2);
w = 53; x = [3 64 125]; y1 = 98; y2 = 52; h = 34;
drawlib.box(ax, x(1), y1, w, h, C.prep, '① 需求分析', {'学生：多机协同角色分配', '导师规划第5章：协调职能接续', '目标：CCF-A'});
drawlib.box(ax, x(2), y1, w, h, C.prep, '② 文献调研', {'10条研究线，逐篇核实出处', 'CCF第七版目录核对', '归纳4个研究空白'});
drawlib.box(ax, x(3), y1, w, h, C.model, '③ 候选方案', {'A 主动接替就绪', 'B 有界重构', 'C 预测鲁棒交接　D 学习方法'});
drawlib.box(ax, x(3), y2, w, h, C.valid, '④ 抽象预实验', {'Solomon算例，60个场景', 'B信号最稳，A空缺下降', '推荐B为主干、A为代价模型'});
drawlib.box(ax, x(2), y2, w, h, C.data, '⑤ 真实数据预验证', {'FIRMS火点：66个场景', 'PX4日志：49.8万架次', 'IASG空中监管规程'});
drawlib.box(ax, x(1), y2, w, h, C.ours, '⑥ 最终方案 RBR', {'就绪度统一代价', '三类职能有界重构', '强耦合下 +2.23 pp'}, 'lw', 2.0);
drawlib.arrow(ax, [x(1)+w y1+h/2; x(2) y1+h/2]);
drawlib.arrow(ax, [x(2)+w y1+h/2; x(3) y1+h/2]);
drawlib.arrow(ax, [x(3)+w/2 y1; x(3)+w/2 y2+h]);
drawlib.arrow(ax, [x(3) y2+h/2; x(2)+w y2+h/2]);
drawlib.arrow(ax, [x(2) y2+h/2; x(1)+w y2+h/2]);
% 真实数据带来的修正
fx = [3 64 125]; fy = 10; fh = 30;
drawlib.box(ax, fx(1), fy, w, fh, [1 1 1], '退出以续航轮换为主', {'无人机故障约0.05次/h', '有人机3～4 h计划轮换'});
drawlib.box(ax, fx(2), fy, w, fh, [1 1 1], '空缺主要来自轮换缺口', {'占职能空缺的50%～85%', '故障后接管时延占比小'});
drawlib.box(ax, fx(3), fy, w, fh, [1 1 1], '状态传输不是瓶颈', {'200 KB状态传输数十秒', '同步调度作用约为0'});
plot(ax, [x(2)+w/2 x(2)+w/2], [y2 46], 'k--', 'LineWidth', 1.1);
plot(ax, [fx(1)+w/2 fx(3)+w/2], [46 46], 'k--', 'LineWidth', 1.1);
for k = 1:3
    drawlib.arrow(ax, [fx(k)+w/2 46; fx(k)+w/2 fy+fh], 'dash', true);
end
drawlib.arrow(ax, [fx(1)+8 fy+fh; fx(1)+8 y2], 'dash', true);
drawlib.label(ax, fx(1)+10, 44, '修正', 'fs', 9.5, 'ha', 'left');
drawlib.save(ax, '../figs/doc_s1_analysis.png');
