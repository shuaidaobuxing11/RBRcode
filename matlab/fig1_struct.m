% 图1 有人/无人机协同组织结构与协调职能（结构图，风格同图2）
C = drawlib.C;
cman = [0.894 0.416 0.180]; cuav = [0.239 0.616 0.878]; crole = C.ours; cmem = C.prep; ccmd = C.phys; ccand = C.ref;
ax = drawlib.canvas(18, 14.6);
% 层标签
drawlib.label(ax, 6, 131, '指挥层', 'fs', 12, 'bold', true, 'color', [0 0 0], 'rot', 90);
drawlib.label(ax, 6, 92, '协调层', 'fs', 12, 'bold', true, 'color', [0 0 0], 'rot', 90);
drawlib.label(ax, 6, 40, '执行层', 'fs', 12, 'bold', true, 'color', [0 0 0], 'rot', 90);
plot(ax, [12 178], [119 119], ':', 'Color', [0.5 0.5 0.5], 'LineWidth', 0.8);
plot(ax, [12 178], [61 61], ':', 'Color', [0.5 0.5 0.5], 'LineWidth', 0.8);

% 指挥层
drawlib.box(ax, 50, 122, 80, 18, ccmd, '地面指挥所', {'接收各扇区汇聚成果，下达任务优先级'});

% 协调层：职能承担者
drawlib.box(ax, 14, 68, 66, 44, cman, '有人机 M1（容量3）', {'在场剩余 2.1 h', '离场时 r_1～r_3 需同时接替'}, 'tfs', 10.5, 'fs', 9.5, 'top', true);
rx = [16 37.5 59];
for k = 1:3
    drawlib.box(ax, rx(k), 71, 19, 17, crole, sprintf('职能 r_%d', k), {sprintf('扇区%d协调', k)}, 'tfs', 9.5, 'fs', 8.5);
end
ux = [84 106 128]; remain = [48 75 31];
for k = 1:3
    drawlib.box(ax, ux(k), 68, 20, 44, cuav, sprintf('U%d', k), {'续航剩余', sprintf('%d min', remain(k))}, 'tfs', 10.5, 'fs', 9.5, 'top', true);
    drawlib.box(ax, ux(k) + 0.5, 71, 19, 17, crole, sprintf('职能 r_%d', k + 3), {sprintf('扇区%d协调', k + 3)}, 'tfs', 9.5, 'fs', 8.5);
end
% 候选平台
drawlib.box(ax, 152, 98, 26, 14, ccand, 'U4 在空待命', {'可接 r_4～r_6'}, 'dash', true, 'tfs', 9.5, 'fs', 8.5);
drawlib.box(ax, 152, 82, 26, 14, ccand, 'M2 在途', {'可接 r_1～r_3'}, 'dash', true, 'tfs', 9.5, 'fs', 8.5);
drawlib.box(ax, 152, 66, 26, 14, ccand, 'U5 换电中', {'约 15 min 后可用'}, 'dash', true, 'tfs', 9.5, 'fs', 8.5);

% 执行层：扇区
sx = 14 + (0:5) * 27.5;
for k = 1:6
    drawlib.box(ax, sx(k), 22, 25, 30, cmem, sprintf('扇区 %d', k), {'测绘无人机×3', '火点测绘格'}, 'tfs', 10, 'fs', 9);
end
% 职能 -> 扇区（分派与汇聚）
rc = [rx + 9.5, ux + 10];
for k = 1:6
    xs = rc(k); xe = sx(k) + 12.5;
    drawlib.arrow(ax, [xs 71; xs 61; xe 61; xe 52]);
end
% 承担者 -> 指挥所（成果中继）
drawlib.arrow(ax, [47 112; 47 115.5; 62 115.5; 62 122]);
for k = 1:3
    xs = ux(k) + 10;
    plot(ax, [xs xs], [112 115.5], 'Color', C.edge, 'LineWidth', 1.1);
end
plot(ax, [94 138], [115.5 115.5], 'Color', C.edge, 'LineWidth', 1.1);
drawlib.arrow(ax, [118 115.5; 118 122]);
% 候选 -> 职能（接替关系，虚线）
drawlib.arrow(ax, [152 105; 148 105], 'dash', true);
drawlib.arrow(ax, [152 89; 148 89], 'dash', true);
drawlib.arrow(ax, [152 73; 148 73], 'dash', true);

% 图例
drawlib.legendrow(ax, 14, 11, {'solid', '分派、汇聚与中继'; 'dash', '接替关系与状态同步'; cman, '有人机'; cuav, '协调无人机'}, 10);
drawlib.legendrow(ax, 14, 3, {crole, '协调职能'; cmem, '测绘扇区'; ccand, '候选平台'; ccmd, '指挥所'}, 10);
drawlib.save(ax, '../figs/doc_fig1_struct.png');
