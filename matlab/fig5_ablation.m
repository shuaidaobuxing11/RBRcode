% 图5 消融与敏感性
S = figstyle;
M = readtable('data/main_summary.csv', 'TextType', 'string');
E = readtable('data/sens.csv');
f = S.fig(17.5, 11.5);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'compact', 'Padding', 'compact');

% (a) 消融：相对完整方法的变化
a = nexttile(tl, 1, [1 2]); hold(a, 'on');
meth = ["A_noSync" "A_noTen" "A_noVol" "A_noPro" "A_unb"];
lab = {'去掉状态同步调度', '接替不计任期', '不做自愿切换', '不按续航提前交接', '自愿切换不设界'};
y = 1:5; off = 0.18;
for c = 1:2
    cp = ["base" "hold"]; cp = cp(c);
    v = zeros(1, 5); e = v;
    for k = 1:5
        r = M(M.coupling == cp & M.method == meth(k), :); v(k) = r.d_rbr; e(k) = r.ci_rbr;
    end
    col = S.BL; yy = y + off; if c == 2, col = S.OR; yy = y - off; end
    h(c) = barh(a, yy, v, 0.34, 'FaceColor', col, 'EdgeColor', 'none'); %#ok<SAGROW>
    S.errh(a, yy, v, e);
end
xline(a, 0, '-', 'Color', S.DK, 'LineWidth', 0.8);
yticks(a, y); yticklabels(a, lab); xlabel(a, '相对完整方法的任务价值变化（百分点）'); xlim(a, [-1.3 0.15]);
legend(a, h, {'松耦合', '强耦合'}, 'Location', 'southwest', 'Box', 'off', 'FontSize', 8);
S.ax(a, '(a) 消融实验');

% (b)(c) 敏感性：机队规模 × 非计划退出率（强耦合）
ncu = [6 9 12]; cols = [S.GY; S.BL; S.OR]; mk = {'s', 'o', '^'};
b = nexttile(tl, 3); hold(b, 'on');
c = nexttile(tl, 4); hold(c, 'on');
for k = 1:3
    r = E(E.n_cu == ncu(k), :);
    errorbar(b, r.lam, r.dv, r.dv_ci, ['-' mk{k}], 'Color', cols(k, :), 'MarkerFaceColor', cols(k, :), ...
        'MarkerEdgeColor', 'w', 'LineWidth', 1.4, 'MarkerSize', 6, 'CapSize', 4);
    plot(c, r.lam, r.vac_red, ['-' mk{k}], 'Color', cols(k, :), 'MarkerFaceColor', cols(k, :), ...
        'MarkerEdgeColor', 'w', 'LineWidth', 1.4, 'MarkerSize', 6);
end
set(b, 'XScale', 'log'); set(c, 'XScale', 'log');
xticks(b, [0.01 0.05 0.15]); xticks(c, [0.01 0.05 0.15]); xlim(b, [0.008 0.19]); xlim(c, [0.008 0.19]);
ylim(b, [0 3.6]); ylim(c, [0 90]);
xlabel(b, '无人机非计划退出率 (次/h)'); ylabel(b, '任务价值提升（百分点）');
xlabel(c, '无人机非计划退出率 (次/h)'); ylabel(c, '职能空缺减少 (%)');
legend(b, {'协调无人机 6 架', '9 架', '12 架'}, 'Location', 'southwest', 'Box', 'off', 'FontSize', 8);
S.ax(b, '(b) 本文方法相对被动接替的提升');
S.ax(c, '(c) 职能空缺的减少比例');
S.save(f, '../figs/doc_fig5_ablation.png');
