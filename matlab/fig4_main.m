% 图4 主要结果（66 个真实场景 × 3 个随机种子，配对比较）
S = figstyle;
M = readtable('data/main_summary.csv', 'TextType', 'string');
V = readtable('data/main_vacancy.csv', 'TextType', 'string');
W = readtable('data/main_switches.csv', 'TextType', 'string');
P = readtable('data/scatter_hold.csv');
f = S.fig(17.5, 12.5);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'compact', 'Padding', 'compact');

% (a) 相对被动接替的任务价值提升
a = nexttile(tl); hold(a, 'on');
meth = ["UB" "RBR" "M2" "M1"]; lab = {'理想连续上限', '本文 RBR', '状态感知接替', '事件触发全局重算'};
y = 1:4; off = 0.18;
for c = 1:2
    cp = ["base" "hold"]; cp = cp(c);
    v = zeros(1, 4); e = v;
    for k = 1:4
        r = M(M.coupling == cp & M.method == meth(k), :); v(k) = r.d_m0; e(k) = r.ci_m0;
    end
    col = S.BL; yy = y + off; if c == 2, col = S.OR; yy = y - off; end
    h(c) = barh(a, yy, v, 0.34, 'FaceColor', col, 'EdgeColor', 'none'); %#ok<SAGROW>
    S.errh(a, yy, v, e);
end
yticks(a, y); yticklabels(a, lab); xlabel(a, '任务价值提升（百分点）'); xlim(a, [0 3.2]);
legend(a, h, {'松耦合', '强耦合'}, 'Location', 'northeast', 'Box', 'off', 'FontSize', 8);
S.ax(a, '(a) 相对被动接替的任务价值提升');

% (b) 职能空缺及其来源
b = nexttile(tl); hold(b, 'on');
mm = ["M0" "M1" "M2" "RBR"]; ml = {'被动\newline接替', '全局\newline重算', '状态感知\newline接替', '本文\newlineRBR'};
Y = zeros(4, 4);
for k = 1:4
    r = V(V.coupling == "hold" & V.method == mm(k), :); Y(k, :) = [r.gap r.interrupted r.fail r.succ];
end
hb = bar(b, Y, 0.6, 'stacked', 'EdgeColor', 'w', 'LineWidth', 0.8);
cols = [S.BL; S.OR; S.GR; S.AM];
for k = 1:4, hb(k).FaceColor = cols(k, :); end
xticks(b, 1:4); xticklabels(b, ml); set(b, 'XTickLabelRotation', 0, 'TickLabelInterpreter', 'tex'); ylim(b, [0 5.6]); ylabel(b, '职能空缺（职能·h / 8 h 任务）');
legend(b, {'轮换时无人可接', '交接未完成即离场', '协调者随机失效', '接替者途中失效'}, 'Location', 'northeast', 'Box', 'off', 'FontSize', 8);
S.ax(b, '(b) 职能空缺及其来源');

% (c) 逐场景配对比较（强耦合）
c = nexttile(tl); hold(c, 'on');
lo = 25; hi = 70;
plot(c, [lo hi], [lo hi], '-', 'Color', S.GY, 'LineWidth', 0.9);
scatter(c, P.m0, P.m1, 16, S.GY, 'filled', 'MarkerFaceAlpha', 0.75);
scatter(c, P.m0, P.rbr, 16, S.OR, 'filled');
xlim(c, [lo hi]); ylim(c, [lo hi]); axis(c, 'square');
xlabel(c, '被动接替的任务价值 (%)'); ylabel(c, '对比方法的任务价值 (%)');
legend(c, {'y = x', '全局重算', '本文 RBR'}, 'Location', 'southeast', 'Box', 'off', 'FontSize', 8);
S.ax(c, '(c) 66 个场景的配对比较（强耦合）');

% (d) 交接次数构成
d = nexttile(tl); hold(d, 'on');
Z = zeros(4, 3);
for k = 1:4
    r = W(W.coupling == "hold" & W.method == mm(k), :); Z(k, :) = [r.emerg r.planned r.voluntary];
end
hd = bar(d, Z, 0.6, 'stacked', 'EdgeColor', 'w', 'LineWidth', 0.8);
cols = [S.GR; S.BL; S.OR];
for k = 1:3, hd(k).FaceColor = cols(k, :); end
xticks(d, 1:4); xticklabels(d, ml); set(d, 'XTickLabelRotation', 0, 'TickLabelInterpreter', 'tex'); ylim(d, [0 100]); ylabel(d, '每次任务的交接次数');
legend(d, {'失效后接管', '按续航计划交接', '自愿切换'}, 'Location', 'northeast', 'Box', 'off', 'FontSize', 8);
S.ax(d, '(d) 交接次数构成');
S.save(f, '../figs/doc_fig4_main.png');
