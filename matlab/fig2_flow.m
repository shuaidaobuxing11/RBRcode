% 图2 本文方法的总体流程（风格参照参考稿图2：三列、按类别着色的圆角框、实线数据流、虚线对照/辅助）
C = drawlib.C;
ax = drawlib.canvas(18, 19.6);
cx = [3 64 125]; w = 53;
drawlib.label(ax, cx(1) + w/2, 190, '数据与场景', 'fs', 13, 'bold', true, 'color', [0 0 0]);
drawlib.label(ax, cx(2) + w/2, 190, '就绪度与有界重构', 'fs', 13, 'bold', true, 'color', [0 0 0]);
drawlib.label(ax, cx(3) + w/2, 190, '验证与输出', 'fs', 13, 'bold', true, 'color', [0 0 0]);

% ---------------- 第1列
drawlib.box(ax, cx(1), 162, w, 21, C.data, 'NASA FIRMS 火点', {'2024年美国本土VIIRS双星', '识别24个最大火灾事件'});
drawlib.box(ax, cx(1), 136, w, 19, C.prep, '场景构造', {'相邻两次过境，1 km^2测绘格', '66个场景，80～542个任务'});
drawlib.box(ax, cx(1), 108, w, 21, C.data, 'PX4公开飞行日志', {'49.8万架次元数据', '任务飞行1.1万架次'});
drawlib.box(ax, cx(1), 82, w, 19, C.prep, '退出过程标定', {'非计划退出约0.05次/h', '续航、周转与轮换'});
drawlib.box(ax, cx(1), 54, w, 21, C.data, 'IASG空中监管规程', {'有人机3～4 h轮换', '交接检查单'});
drawlib.box(ax, cx(1), 28, w, 19, C.prep, '协调状态与交接', {'状态快照与变化速率', '有人机简报时间'});
drawlib.arrow(ax, [cx(1)+w/2 162; cx(1)+w/2 155]);
drawlib.arrow(ax, [cx(1)+w/2 108; cx(1)+w/2 101]);
drawlib.arrow(ax, [cx(1)+w/2 54; cx(1)+w/2 47]);

% ---------------- 第2列
drawlib.box(ax, cx(2), 162, w, 21, C.model, '事件触发', {'计划退出临近、随机失效', '平台到场、成员损失'});
drawlib.box(ax, cx(2), 126, w, 29, C.ours, '状态就绪度', {'信息陈旧度、位置时延', '期望任期、有人机态势时间', '→ 接管时长与切换代价'}, 'lw', 2.0);
drawlib.box(ax, cx(2), 90, w, 29, C.ours, '有界重构', {'强制集：联合接替指派', '预知集：按续航提前交接', '自愿集：收益超过代价才切换'}, 'lw', 2.0);
drawlib.box(ax, cx(2), 62, w, 21, C.model, '容量约束指派', {'多职能同时缺位', '匈牙利算法，毫秒级'});
drawlib.box(ax, cx(2), 28, w, 21, C.ref, '备份布置与状态同步', {'按风险、影响与陈旧度', '分配同步带宽'}, 'dash', true);
drawlib.arrow(ax, [cx(2)+w/2 162; cx(2)+w/2 155]);
drawlib.arrow(ax, [cx(2)+w/2 126; cx(2)+w/2 119]);
drawlib.arrow(ax, [cx(2)+w/2 90; cx(2)+w/2 83]);
drawlib.arrow(ax, [cx(2)+w/2 62; cx(2)+w/2 49]);
drawlib.arrow(ax, [cx(2) 38.5; 62.5 38.5; 62.5 131; cx(2) 131], 'dash', true);

% 第1列 -> 第2列
plot(ax, [cx(1)+w 58.5], [145.5 145.5], 'Color', C.edge, 'LineWidth', 1.1);
plot(ax, [cx(1)+w 58.5], [91.5 91.5], 'Color', C.edge, 'LineWidth', 1.1);
plot(ax, [58.5 58.5], [91.5 172.5], 'Color', C.edge, 'LineWidth', 1.1);
drawlib.arrow(ax, [58.5 172.5; cx(2) 172.5]);
drawlib.arrow(ax, [cx(1)+w 37.5; 60.5 37.5; 60.5 140; cx(2) 140]);

% ---------------- 第3列
drawlib.box(ax, cx(3), 162, w, 21, C.ref, '对照方法', {'被动接替、全局重算', '状态感知接替与计划交接'}, 'dash', true);
drawlib.box(ax, cx(3), 134, w, 21, C.valid, '配对仿真', {'公共随机数，66场景×3种子', '松耦合与强耦合'});
drawlib.box(ax, cx(3), 106, w, 21, C.valid, '消融与敏感性', {'去任期、去提前交接、去有界', '机队规模×非计划失效率'});
drawlib.box(ax, cx(3), 62, w, 21, C.phys, '理论核对', {'单职能抽象模型', '动态规划离线最优'});
drawlib.box(ax, cx(3), 28, w, 21, C.out, '评价指标', {'任务价值、职能空缺及来源', '切换次数、决策耗时'});
drawlib.arrow(ax, [cx(3)+w/2 162; cx(3)+w/2 155], 'dash', true);
drawlib.arrow(ax, [cx(3)+w/2 134; cx(3)+w/2 127]);
plot(ax, [cx(3)+w cx(3)+w+1.5; cx(3)+w+1.5 cx(3)+w+1.5]', [116.5 116.5; 116.5 38.5]', 'Color', C.edge, 'LineWidth', 1.1);
drawlib.arrow(ax, [cx(3)+w+1.5 38.5; cx(3)+w 38.5]);
drawlib.arrow(ax, [cx(2)+w 112; 119.5 112; 119.5 144.5; cx(3) 144.5]);
drawlib.arrow(ax, [cx(3) 72.5; 122.5 72.5; 122.5 97; cx(2)+w 97], 'dash', true);
drawlib.label(ax, cx(3)+3, 94.5, '自愿切换次数的竞争比界', 'fs', 9.5, 'ha', 'left');

% ---------------- 图例
drawlib.legendrow(ax, 6, 15, {'solid', '数据流'; 'dash', '对照或辅助输入'; C.data, '数据'; C.prep, '预处理'; C.model, '模型'; C.ours, '本文方法'}, 10);
drawlib.legendrow(ax, 6, 6, {C.ref, '对照与辅助'; C.valid, '验证'; C.phys, '理论'; C.out, '输出'}, 10);
drawlib.save(ax, '../figs/doc_fig2_flow.png');
