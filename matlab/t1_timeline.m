% 图：同一场景、同一组随机事件下，被动接替与本方案的职能承担时间线及累计任务价值
S = nstyle;
T = readtable('data/v3_trace.csv', 'TextType', 'string');
f = S.fig(17.8, 13.5);
meth = ["M0" "RBR"]; mlab = {'被动接替', '本方案'};
pos = {[0.11 0.72 0.86 0.22], [0.11 0.45 0.86 0.22]};
L = {'a', 'b'};
for p = 1:2
    a = axes(f, 'Position', pos{p}); hold(a, 'on');
    D = T(T.method == meth(p), :);
    for j = 0:5
        R = D(D.role == j, :); R = sortrows(R, 't');
        tt = R.t / 3600; n = height(R);
        k0 = 1;
        for k = 2:n + 1
            if k == n + 1 || R.holder(k) ~= R.holder(k0) || R.mode(k) ~= R.mode(k0)
                t0 = tt(k0); t1 = tt(min(k, n)); if k == n + 1, t1 = 8; end
                md = R.mode(k0);
                if md == "vacant" || md == "takeover"
                    col = S.GAP;
                elseif md == "switch"
                    col = S.HO;
                elseif R.kind(k0) == 2
                    col = S.MAN;
                else
                    col = S.UAV;
                end
                rectangle(a, 'Position', [t0, 5 - j - 0.36, max(t1 - t0, 1e-3), 0.72], 'FaceColor', col, 'EdgeColor', 'none');
                if k <= n && R.holder(k) ~= R.holder(k0)
                    plot(a, [tt(k) tt(k)], 5 - j + [-0.36 0.36], '-', 'Color', 'w', 'LineWidth', 0.8);
                end
                k0 = k;
            end
        end
    end
    vac = sum(D.mode == "vacant" | D.mode == "takeover") / 60;   % 60 s 采样 -> 职能·h
    xlim(a, [0 8]); ylim(a, [-0.6 5.6]); yticks(a, 0:5); yticklabels(a, {'职能6', '职能5', '职能4', '职能3', '职能2', '职能1'});
    if p == 2, xlabel(a, '任务时间 (h)'); else, set(a, 'XTickLabel', []); end
    S.ax(a, '', sprintf('%s：职能空缺 %.1f 职能·h，任务价值 %.1f%%', mlab{p}, vac, 100 * D.value(1)));
    text(a, -0.075, 1.015, L{p}, 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, 'FontWeight', 'bold', 'VerticalAlignment', 'bottom');
    a.YAxis.TickLength = [0 0];
end
% 图例
lg = axes(f, 'Position', [0.11 0.335 0.86 0.03]); hold(lg, 'on'); axis(lg, 'off'); xlim(lg, [0 100]); ylim(lg, [0 1]);
items = {S.MAN, '有人机承担'; S.UAV, '协调无人机承担'; S.HO, '交接中'; S.GAP, '职能空缺'};
x = 0;
for k = 1:4
    rectangle(lg, 'Position', [x 0.2 3 0.6], 'FaceColor', items{k, 1}, 'EdgeColor', 'none');
    text(lg, x + 4, 0.5, items{k, 2}, 'FontName', S.FONT, 'FontSize', 7.5, 'VerticalAlignment', 'middle'); x = x + 20;
end
% (c) 累计送达的任务价值
c = axes(f, 'Position', [0.11 0.07 0.38 0.20]); hold(c, 'on');
mm = ["M0" "M1" "M2" "RBR"]; cols = {S.M0, S.M1, S.M2, S.RBR};
for k = 1:4
    D = T(T.method == mm(k) & T.role == 0, :); D = sortrows(D, 't');
    plot(c, D.t / 3600, 100 * D.got / D.total_val(1), '-', 'Color', cols{k}, 'LineWidth', 1.3);
end
xlim(c, [0 8]); xlabel(c, '任务时间 (h)'); ylabel(c, '累计任务价值 (%)');
S.legendline(c, {S.M0, '-', 'none', '被动接替'; S.M1, '-', 'none', '全局重算'; S.M2, '-', 'none', '状态感知接替'; S.RBR, '-', 'none', '本方案'}, 'northwest');
S.ax(c, 'c', '累计送达的任务价值');
% (d) 本方案相对被动接替的累计差值
d = axes(f, 'Position', [0.60 0.07 0.37 0.20]); hold(d, 'on');
A = sortrows(T(T.method == "M0" & T.role == 0, :), 't'); B = sortrows(T(T.method == "RBR" & T.role == 0, :), 't');
dd = 100 * (B.got - A.got) / A.total_val(1);
area(d, A.t / 3600, dd, 'FaceColor', S.RBR, 'FaceAlpha', 0.25, 'EdgeColor', S.RBR, 'LineWidth', 1.1);
yline(d, 0, '-', 'Color', [0.4 0.4 0.4], 'LineWidth', 0.6);
xlim(d, [0 8]); xlabel(d, '任务时间 (h)'); ylabel(d, '累计差值（百分点）');
S.ax(d, 'd', '本方案 − 被动接替');
S.save(f, '../figs/doc_t1_timeline.png');
