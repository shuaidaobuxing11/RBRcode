% 说明图2 上一轮抽象预实验与真实数据预验证的对比，以及职能空缺来源
S = figstyle;
T = readtable('data/story_pilot_vs_real.csv', 'TextType', 'string');
V = readtable('data/story_vacancy_sources.csv');
f = S.fig(17.5, 12);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'compact', 'Padding', 'compact');
% (a) 有界重构的收益
a = nexttile(tl); hold(a, 'on');
B = T(T.panel == "B", :); n = height(B);
xpos = [1 2 3 4 5.6 6.6];
for k = 1:n
    col = S.GY; if B.group(k) == "真实数据", col = S.OR; end
    bar(a, xpos(k), B.d(k), 0.7, 'FaceColor', col, 'EdgeColor', 'none');
    plot(a, [xpos(k) xpos(k)], B.d(k) + [-1 1] * B.ci(k), 'k-', 'LineWidth', 0.9);
end
yline(a, 0, '-', 'Color', S.DK, 'LineWidth', 0.8);
xticks(a, xpos); xticklabels(a, {'b=0.1', 'b=0.2', '扩规模', '多事件', '松耦合', '强耦合'});
set(a, 'TickLabelInterpreter', 'tex', 'XTickLabelRotation', 0); xlim(a, [0.3 7.3]); ylim(a, [-1.5 7.5]);
ylabel(a, '任务价值变化（百分点）');
text(a, 2.5, 7.0, '上一轮抽象预实验', 'FontName', S.FONT, 'FontSize', 8, 'HorizontalAlignment', 'center', 'Color', [0.35 0.35 0.35]);
text(a, 6.1, 7.0, '真实数据', 'FontName', S.FONT, 'FontSize', 8, 'HorizontalAlignment', 'center', 'Color', S.OR);
S.ax(a, '(a) 有界重构相对只做必要接替');
% (b) 状态同步对职能空缺的影响
b = nexttile(tl); hold(b, 'on');
A = T(T.panel == "A", :);
p1 = A.d(A.group == "上一轮"); p2 = A.d(A.group == "真实数据");
rng(1);
scatter(b, 1 + 0.12 * randn(size(p1)), p1, 26, S.GY, 'filled');
scatter(b, 2 + 0.12 * randn(size(p2)), p2, 26, S.OR, 'filled');
plot(b, [0.75 1.25], [mean(p1) mean(p1)], 'k-', 'LineWidth', 1.6);
plot(b, [1.75 2.25], [mean(p2) mean(p2)], 'k-', 'LineWidth', 1.6);
yline(b, 0, '-', 'Color', S.DK, 'LineWidth', 0.8);
xticks(b, [1 2]); xticklabels(b, {'上一轮抽象预实验', '真实数据'}); set(b, 'XTickLabelRotation', 0); xlim(b, [0.4 2.6]); ylim(b, [-40 10]);
ylabel(b, '职能空缺变化 (%)');
S.ax(b, '(b) 风险加权状态同步的作用');
% (c) 职能空缺来源（真实数据）
c = nexttile(tl, 3, [1 2]); hold(c, 'on');
Y = [V.vac_planned_gap V.vac_interrupted V.vac_fail V.vac_succ_fail];
hb = bar(c, Y, 0.62, 'stacked', 'EdgeColor', 'w', 'LineWidth', 0.8);
cols = [S.BL; S.OR; S.GR; S.AM];
for k = 1:4, hb(k).FaceColor = cols(k, :); end
lab = arrayfun(@(n, l) sprintf('%d架协调无人机\\newline失效率 %.2g/h', n, l), V.n_cu, V.lam_cu, 'UniformOutput', false);
xticks(c, 1:height(V)); xticklabels(c, lab); set(c, 'TickLabelInterpreter', 'tex', 'XTickLabelRotation', 0);
ylabel(c, '职能空缺（职能·h）'); ylim(c, [0 9.5]); set(c, 'FontSize', 8);
legend(c, {'轮换时无人可接', '交接未完成即离场', '协调者随机失效', '接替者途中失效'}, 'Location', 'northeast', 'Box', 'off', 'FontSize', 8);
S.ax(c, '(c) 职能空缺来源（真实数据）');
S.save(f, '../figs/doc_s2_pilot_vs_real.png');
