% 图：价值—切换次数 Pareto 前沿（各策略族扫描其旋钮参数）
S = nstyle;
P = readtable('data/v3_pareto.csv', 'TextType', 'string');
f = S.fig(17.8, 7.6);
tl = tiledlayout(f, 1, 2, 'TileSpacing', 'loose', 'Padding', 'compact');
fam = ["GRH" "PER" "BRC" "BRT" "BRS"];
flab = {'全局重算+迟滞阈值', '周期重算', '计入切换代价的重算', '任期感知提前切换', '本方案（累计遗憾阈值）'};
fcol = {S.M1, S.M2, [0.55 0.55 0.55], [0.30 0.50 0.75], S.RBR};
fmk = {'s', 'd', '^', 'v', 'o'};
yv = {'dv', 'dvac'}; ev = {'dv_ci', 'dvac_ci'}; yl = {'相对只做必要接替的价值变化（百分点）', '相对只做必要接替的空缺变化（职能·h）'}; L = {'a', 'b'};
tt = {'价值与自愿切换次数', '空缺与自愿切换次数'};
for q = 1:2
    a = nexttile(tl); hold(a, 'on'); h = gobjects(6, 1);
    for k = 1:numel(fam)
        R = sortrows(P(P.policy == fam(k), :), 'vol');
        y = R.(yv{q});
        errorbar(a, R.vol, y, R.(ev{q}), 'Color', fcol{k}, 'LineStyle', 'none', 'CapSize', 0, 'LineWidth', 0.7);
        lw = 1.1; ms = 5; if fam(k) == "BRS", lw = 1.8; ms = 6; end
        h(k) = plot(a, R.vol, y, '-', 'Color', fcol{k}, 'Marker', fmk{k}, 'MarkerFaceColor', fcol{k}, 'MarkerEdgeColor', 'w', ...
            'MarkerSize', ms, 'LineWidth', lw);
    end
    R = P(P.policy == "LR", :);
    h(6) = plot(a, R.vol, R.(yv{q}), 'ks', 'MarkerFaceColor', 'k', 'MarkerSize', 6);
    yline(a, 0, '--', 'Color', [0.45 0.45 0.45], 'LineWidth', 0.6);
    xlabel(a, '每次任务的自愿切换次数'); ylabel(a, yl{q}); xlim(a, [-2 46]);
    if q == 1
        legend(a, h, [flab, {'只做必要接替'}], 'Location', 'southwest', 'Box', 'off', 'FontSize', 6.8, 'FontName', S.FONT);
    end
    S.ax(a, L{q}, tt{q});
end
S.save(f, '../figs/doc_t3_pareto.png');
