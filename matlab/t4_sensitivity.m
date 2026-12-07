% 图：全局敏感性（拉丁超立方 400 组参数 × 2 个场景），偏秩相关系数与偏依赖
S = nstyle;
Pc = readtable('data/v3_prcc.csv', 'TextType', 'string');
J = readtable('data/v3_lhs_samples.csv');
nm = ["q_u" "lam_cu" "lam_m" "n_cu" "B_sync" "S_snap" "sa_cold" "tau_v" "E_cu" "E_m" "eta_sw" "hold"];
lab = {'无人机协调质量', '无人机失效率', '有人机调离率', '协调无人机数量', '同步带宽', '状态规模', ...
       '有人机冷态势时间', '信息价值衰减时间', '协调无人机续航', '有人机在场时长', '交接期分派效率', '强耦合'};
f = S.fig(17.8, 13);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'loose', 'Padding', 'compact');
tg = ["g_m0" "g_m2"]; tt = {'对被动接替提升的影响因素', '对状态感知接替提升的影响因素'};
for q = 1:2
    a = nexttile(tl); hold(a, 'on');
    R = Pc(Pc.target == tg(q), :);
    [~, o] = sort(abs(R.prcc)); R = R(o, :);
    labs = cell(height(R), 1);
    for k = 1:height(R)
        labs{k} = lab{find(nm == R.param(k))};
        col = S.LIGHT; if R.prcc(k) > 0, col = S.RBR; end
        if R.lo(k) <= 0 && R.hi(k) >= 0, col = [0.82 0.82 0.82]; end
        barh(a, k, R.prcc(k), 0.62, 'FaceColor', col, 'EdgeColor', 'none');
        plot(a, [R.lo(k) R.hi(k)], [k k], '-', 'Color', [0.25 0.25 0.25], 'LineWidth', 0.7);
    end
    xline(a, 0, '-', 'Color', [0.3 0.3 0.3], 'LineWidth', 0.6);
    yticks(a, 1:height(R)); yticklabels(a, labs); xlim(a, [-1 1]); xlabel(a, '偏秩相关系数（95% 自助区间）');
    a.YAxis.TickLength = [0 0];
    S.ax(a, char('a' + q - 1), tt{q});
end
% (c) 400 组参数下提升的分布
c = nexttile(tl); hold(c, 'on');
edges = -1.5:0.25:6;
histogram(c, J.g_m2, edges, 'FaceColor', S.M2, 'FaceAlpha', 0.55, 'EdgeColor', 'w');
histogram(c, J.g_m0, edges, 'FaceColor', S.RBR, 'FaceAlpha', 0.55, 'EdgeColor', 'w');
xline(c, 0, '--', 'Color', [0.4 0.4 0.4], 'LineWidth', 0.6);
xlabel(c, '本方案的提升（百分点）'); ylabel(c, '参数组数');
legend(c, {sprintf('对状态感知接替（%d%%为正）', round(100 * mean(J.g_m2 > 0))), sprintf('对被动接替（%d%%为正）', round(100 * mean(J.g_m0 > 0)))}, ...
    'Location', 'northeast', 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(c, 'c', '400组随机参数下的提升分布');
% (d) 偏依赖：按影响最大的两个参数分箱
d = nexttile(tl); hold(d, 'on');
R = Pc(Pc.target == "g_m0", :); [~, o] = sort(abs(R.prcc), 'descend'); top = R.param(o(1:2));
cols = {S.RBR, S.DARK};
for k = 1:2
    x = J.(top(k)); y = J.g_m0;
    qs = quantile(x, linspace(0, 1, 6)); mx = zeros(5, 1); my = mx; ey = mx;
    for b = 1:5
        m = x >= qs(b) & x <= qs(b + 1); mx(b) = (b - 0.5) / 5; my(b) = mean(y(m)); ey(b) = 1.96 * std(y(m)) / sqrt(sum(m));
    end
    errorbar(d, mx, my, ey, '-o', 'Color', cols{k}, 'MarkerFaceColor', cols{k}, 'MarkerEdgeColor', 'w', 'LineWidth', 1.3, 'CapSize', 0, 'MarkerSize', 5);
end
xlim(d, [0 1]); xticks(d, [0.1 0.5 0.9]); xticklabels(d, {'低', '中', '高'});
xlabel(d, '参数取值（按五分位分箱）'); ylabel(d, '对被动接替的提升（百分点）');
legend(d, {lab{find(nm == top(1))}, lab{find(nm == top(2))}}, 'Location', 'northwest', 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(d, 'd', '影响最大的两个参数的偏依赖');
S.save(f, '../figs/doc_t4_sensitivity.png');
