% 图：信息就绪度相图（同步带宽 × 状态规模）与续航预测误差鲁棒性
S = nstyle;
Ph = readtable('data/v3_phase.csv'); Pr = readtable('data/v3_pred.csv', 'TextType', 'string');
f = S.fig(17.8, 13);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'loose', 'Padding', 'compact');
Bs = unique(Ph.B_sync); Ss = unique(Ph.S_snap);
blab = arrayfun(@(b) sprintf('%g', b * 8 / 1000), Bs, 'UniformOutput', false);   % kbps
slab = {'50 KB', '200 KB', '800 KB', '3.2 MB'};
cm = [linspace(1, 0.84, 128)' linspace(1, 0.30, 128)' linspace(1, 0.12, 128)'];
% (a) 相图：理想同步相对不同步的价值增益
a = nexttile(tl);
Z = zeros(numel(Ss), numel(Bs));
for i = 1:numel(Ss), for j = 1:numel(Bs), Z(i, j) = Ph.d_ideal(Ph.S_snap == Ss(i) & Ph.B_sync == Bs(j)); end, end
imagesc(a, log10(max(Z, 0.1))); set(a, 'YDir', 'normal'); colormap(a, cm); clim(a, [-1 log10(20)]);
for i = 1:numel(Ss), for j = 1:numel(Bs)
    tc = [0.15 0.15 0.15]; if Z(i, j) > 3, tc = [1 1 1]; end
    text(a, j, i, sprintf('%.2f', Z(i, j)), 'HorizontalAlignment', 'center', 'FontName', 'Helvetica', 'FontSize', 7, 'Color', tc);
end, end
xticks(a, 1:numel(Bs)); xticklabels(a, blab); yticks(a, 1:numel(Ss)); yticklabels(a, slab);
xlabel(a, '同步带宽 (kbps)'); ylabel(a, '协调状态规模');
cb = colorbar(a); cb.FontSize = 7; cb.TickDirection = 'out'; cb.Box = 'off';
cb.Ticks = log10([0.1 0.3 1 3 10]); cb.TickLabels = {'0.1', '0.3', '1', '3', '10'}; cb.Label.String = '百分点（对数色标）'; cb.Label.FontSize = 7.5;
S.ax(a, 'a', '理想同步相对不同步的价值增益'); set(a, 'TickLength', [0 0]);
% (b) 数据塌缩：增益只取决于传输时间 = 状态规模 / 带宽
b = nexttile(tl); hold(b, 'on');
tx = Ph.S_snap ./ Ph.B_sync;
[ts, o] = sort(tx);
scatter(b, tx, Ph.d_ideal, 22, S.RBR, 'filled', 'MarkerEdgeColor', 'w');
scatter(b, tx, Ph.d_aoi, 22, S.DARK, 'filled', 'MarkerEdgeColor', 'w');
[u, ~, g] = unique(round(log10(tx), 3)); mu = accumarray(g, Ph.d_ideal, [], @mean); xu = 10 .^ u;
plot(b, xu, mu, '-', 'Color', S.RBR, 'LineWidth', 1.1);
mu2 = accumarray(g, Ph.d_aoi, [], @mean); plot(b, xu, mu2, '-', 'Color', S.DARK, 'LineWidth', 1.1);
set(b, 'XScale', 'log'); ylim(b, [-1 20]); xlim(b, [1 5e4]); yline(b, 0, '--', 'Color', [0.4 0.4 0.4], 'LineWidth', 0.6);
xticks(b, [1 10 100 1e3 1e4]); xticklabels(b, {'1', '10', '10^2', '10^3', '10^4'}); yticks(b, 0:5:20);
xlabel(b, '完整状态传输时间 = 状态规模 / 带宽 (s)'); ylabel(b, '价值增益（百分点）');
legend(b, {'理想同步', '风险加权同步'}, 'Location', 'northwest', 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(b, 'b', '20组设置塌缩到一条曲线');
% (c) 续航预测误差下的提升
c = nexttile(tl); hold(c, 'on');
mm = ["M2" "RBR"]; cols = {S.M2, S.RBR}; h = gobjects(2, 1);
for k = 1:2
    R = sortrows(Pr(Pr.method == mm(k), :), 'sigma_min');
    patch(c, [R.sigma_min; flipud(R.sigma_min)], [R.gain + R.ci; flipud(R.gain - R.ci)], cols{k}, 'FaceAlpha', 0.15, 'EdgeColor', 'none');
    h(k) = plot(c, R.sigma_min, R.gain, '-o', 'Color', cols{k}, 'MarkerFaceColor', cols{k}, 'MarkerEdgeColor', 'w', 'LineWidth', 1.4, 'MarkerSize', 5);
end
yline(c, 0, '--', 'Color', [0.4 0.4 0.4], 'LineWidth', 0.6);
xlabel(c, '续航预测误差标准差 (min)'); ylabel(c, '相对被动接替的提升（百分点）');
legend(c, h, {'状态感知接替', '本方案'}, 'Location', 'southwest', 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(c, 'c', '续航预测误差的影响');
% (d) 本方案的空缺构成随预测误差变化
d = nexttile(tl); hold(d, 'on');
R = sortrows(Pr(Pr.method == "RBR", :), 'sigma_min');
Y = [R.gap R.interrupted R.fail R.succ];
ar = area(d, R.sigma_min, Y, 'EdgeColor', 'w', 'LineWidth', 0.6);
ccol = [0.33 0.50 0.72; 0.93 0.62 0.32; 0.40 0.66 0.45; 0.75 0.75 0.75];
for q = 1:4, ar(q).FaceColor = ccol(q, :); end
xlabel(d, '续航预测误差标准差 (min)'); ylabel(d, '职能空缺（职能·h）'); ylim(d, [0 4]);
legend(d, {'轮换时无人可接', '交接未完成即离场', '协调者随机失效', '接替者途中失效'}, 'Location', 'north', 'NumColumns', 2, 'Box', 'off', 'FontSize', 7, 'FontName', S.FONT);
S.ax(d, 'd', '本方案的空缺构成');
S.save(f, '../figs/doc_t5_phase_pred.png');
