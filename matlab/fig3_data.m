% 图3 数据与参数标定：(a) Park Fire 场景  (b) PX4 任务飞行时长  (c) 非计划退出率
S = figstyle;
T = readtable('data/scenario_ev05.csv'); Cn = readtable('data/scenario_ev05_cent.csv');
D = readtable('data/px4_durations.csv');
R = readtable('data/px4_rates.csv', 'Encoding', 'UTF-8', 'TextType', 'string');
f = S.fig(17.5, 11);
tl = tiledlayout(f, 2, 2, 'TileSpacing', 'compact', 'Padding', 'compact');

% (a) 场景
a = nexttile(tl, 1, [2 1]); hold(a, 'on');
pal = [S.BL; S.OR; S.GR; S.AM; 0.55 0.35 0.75; 0.35 0.35 0.35];
init = T.rel <= 0;
for k = 1:6
    m = T.sec == k;
    scatter(a, T.x(m & init), T.y(m & init), 14, pal(k, :), 's', 'filled');
    scatter(a, T.x(m & ~init), T.y(m & ~init), 14, pal(k, :), 's', 'LineWidth', 0.6);
end
plot(a, Cn.x, Cn.y, 'kx', 'MarkerSize', 7, 'LineWidth', 1.3);
axis(a, 'equal'); xlim(a, [-17 17]); ylim(a, [-17 17]);
xlabel(a, '东向 (km)'); ylabel(a, '北向 (km)');
S.ax(a, '(a) Park Fire 场景，2024-07-25');

% (b) 任务飞行时长
b = nexttile(tl, 2); hold(b, 'on');
for t = 1:2
    x = sort(D.dur_min(D.type == t)); y = (1:numel(x))' / numel(x);
    col = S.OR; if t == 2, col = S.BL; end
    plot(b, x, y, '-', 'Color', col, 'LineWidth', 1.6);
end
xline(b, 40, '--', 'Color', S.OR, 'LineWidth', 1.0); xline(b, 100, '--', 'Color', S.BL, 'LineWidth', 1.0);
set(b, 'XScale', 'log'); xlim(b, [10 200]); ylim(b, [0 1]); xticks(b, [10 20 50 100 200]);
xlabel(b, '单架次时长 (min)'); ylabel(b, '累积比例');
legend(b, {sprintf('多旋翼 n=%d', sum(D.type == 1)), sprintf('固定翼/垂起 n=%d', sum(D.type == 2))}, ...
    'Location', 'southeast', 'FontSize', 7.5, 'Box', 'off');
S.ax(b, '(b) PX4 公开日志任务飞行时长');

% (c) 非计划退出率（横向）
c = nexttile(tl, 4); hold(c, 'on');
fill(c, [0.01 0.15 0.15 0.01], [0.5 0.5 4.5 4.5], [0.92 0.92 0.92], 'EdgeColor', 'none');
xline(c, 0.05, '-', 'Color', S.GY, 'LineWidth', 1.0);
cols = [S.OR; S.OR; S.BL; S.DK];
yy = [4 3 2 1];
for k = 1:height(R)
    if R.hi(k) > R.lo(k)
        plot(c, [max(R.lo(k), 1e-4) R.hi(k)], [yy(k) yy(k)], '-', 'Color', cols(k, :), 'LineWidth', 1.3);
    end
    plot(c, R.rate(k), yy(k), 'o', 'MarkerFaceColor', cols(k, :), 'MarkerEdgeColor', 'w', 'MarkerSize', 6.5);
end
set(c, 'XScale', 'log'); xlim(c, [1e-4 1]); ylim(c, [0.5 4.5]);
yticks(c, 1:4); yticklabels(c, {'Predator 参照', '固定翼 失效保护', '多旋翼 系统坠毁', '多旋翼 失效保护'});
xticks(c, [1e-4 1e-3 1e-2 1e-1 1]);
xlabel(c, '非计划退出率 (次/h)');
S.ax(c, '(c) 非计划退出率与 95% 置信区间');
S.save(f, '../figs/doc_fig3_data.png');
