% 图：逐场景提升分布、配对轨迹、空缺持续时间分布、空缺事件构成（强耦合）
S = nstyle;
G = readtable('data/v3_scen.csv', 'TextType', 'string'); H = G(G.coupling == "hold", :);
K = readtable('data/v3_km.csv', 'TextType', 'string'); Cn = readtable('data/v3_vac_counts.csv', 'TextType', 'string');
f = S.fig(17.8, 12.5);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'loose', 'Padding', 'compact');
meth = ["M0" "M1" "M2" "RBR"]; mlab = {'被动接替', '全局重算', '状态感知', '本方案'};
mcol = {S.M0, S.M1, S.M2, S.RBR};
% (a) 雨云图：本方案相对各对比方法的逐场景提升
a = nexttile(tl); hold(a, 'on');
gs = {H.g_m0, H.g_m1, H.g_m2};
for k = 1:3, S.raincloud(a, k, gs{k}, mcol{k}); end
yline(a, 0, '--', 'Color', [0.4 0.4 0.4], 'LineWidth', 0.6);
xlim(a, [0.5 3.6]); xticks(a, 1:3); xticklabels(a, {'对被动接替', '对全局重算', '对状态感知接替'});
ylabel(a, '本方案的提升（百分点）'); ylim(a, [-0.6 4.6]);
for k = 1:3
    text(a, k, 4.4, sprintf('%d/%d', sum(gs{k} > 0), numel(gs{k})), 'FontName', 'Helvetica', 'FontSize', 7, ...
        'HorizontalAlignment', 'center', 'Color', [0.3 0.3 0.3]);
end
S.ax(a, 'a', '66个场景的提升分布（数字为提升的场景数）');
% (b) 配对轨迹
b = nexttile(tl); hold(b, 'on');
V = [H.m0 H.m1 H.m2 H.rbr];
for i = 1:size(V, 1), plot(b, 1:4, V(i, :), '-', 'Color', [0.80 0.80 0.80 0.6], 'LineWidth', 0.5); end
mv = mean(V); se = 1.96 * std(V) / sqrt(size(V, 1));
plot(b, 1:4, mv, '-', 'Color', [0.2 0.2 0.2], 'LineWidth', 1.2);
for k = 1:4
    errorbar(b, k, mv(k), se(k), 'o', 'Color', mcol{k}, 'MarkerFaceColor', mcol{k}, 'MarkerEdgeColor', 'w', 'MarkerSize', 6, 'LineWidth', 1.2, 'CapSize', 0);
end
xlim(b, [0.6 4.4]); xticks(b, 1:4); xticklabels(b, mlab); set(b, 'XTickLabelRotation', 0); ylabel(b, '任务价值 (%)'); ylim(b, [10 75]);
S.ax(b, 'b', '逐场景配对轨迹（细线为单个场景）');
% (c) 每次任务中持续超过 t 的空缺次数
c = nexttile(tl); hold(c, 'on');
for k = 1:4
    tot = sum(Cn.per_run(Cn.method == meth(k)));
    r = K(K.method == meth(k), :);
    t = r.t_min; s = r.surv * tot; t(t <= 0) = 0.2;
    stairs(c, t, s, '-', 'Color', mcol{k}, 'LineWidth', 1.4);
end
set(c, 'XScale', 'log', 'YScale', 'log'); xlim(c, [0.3 400]); ylim(c, [0.01 50]);
xticks(c, [1 10 100]); yticks(c, [0.01 0.1 1 10]);
xlabel(c, '空缺持续时间 t (min)'); ylabel(c, '每次任务中超过 t 的空缺次数');
S.legendline(c, {S.M0, '-', 'none', '被动接替'; S.M1, '-', 'none', '全局重算'; S.M2, '-', 'none', '状态感知接替'; S.RBR, '-', 'none', '本方案'}, 'southwest');
S.ax(c, 'c', '空缺次数与持续时间');
% (d) 空缺事件按原因分解
d = nexttile(tl); hold(d, 'on');
causes = ["planned_gap" "interrupted" "fail" "succ_fail"]; clab = {'轮换时无人可接', '交接未完成即离场', '协调者随机失效', '接替者途中失效'};
ccol = [0.33 0.50 0.72; 0.93 0.62 0.32; 0.40 0.66 0.45; 0.75 0.75 0.75];
Y = zeros(4, 4);
for k = 1:4, for q = 1:4, Y(k, q) = Cn.per_run(Cn.method == meth(k) & Cn.cause == causes(q)); end, end
hb = barh(d, 4:-1:1, Y, 0.55, 'stacked', 'EdgeColor', 'w', 'LineWidth', 0.6);
for q = 1:4, hb(q).FaceColor = ccol(q, :); end
yticks(d, 1:4); yticklabels(d, fliplr(mlab)); xlabel(d, '每次任务的空缺次数'); xlim(d, [0 40]);
legend(d, hb, clab, 'Location', 'southeast', 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(d, 'd', '空缺事件构成');
S.save(f, '../figs/doc_t2_distribution.png');
