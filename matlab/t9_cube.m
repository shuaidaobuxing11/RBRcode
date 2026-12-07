% 三维图二：时空立方体（Park Fire 场景，同一组随机事件）。底面为测绘任务，竖柱为各扇区的时间轴，
% 柱上红色段为职能空缺、黄色段为交接中；三维折线为协调平台的飞行轨迹（粗线为正在承担职能）。
S = nstyle;
Pa = readtable('data/v3_cube_paths.csv', 'TextType', 'string');
Ro = readtable('data/v3_cube_roles.csv', 'TextType', 'string');
Ce = readtable('data/v3_cube_cent.csv', 'TextType', 'string');
Ta = readtable('data/v3_cube_tasks.csv', 'TextType', 'string');
f = S.fig(17.8, 10.6);
meth = ["M0" "RBR"]; mlab = {'被动接替', '本方案'}; L = {'a', 'b'};
pos = {[0.07 0.14 0.40 0.78], [0.57 0.14 0.40 0.78]};
secc = [0.80 0.86 0.93; 0.93 0.86 0.80; 0.84 0.92 0.85; 0.94 0.90 0.80; 0.88 0.85 0.93; 0.88 0.88 0.88];
for p = 1:2
    a = axes(f, 'Position', pos{p}); hold(a, 'on');
    T = Ta(Ta.method == meth(p), :); C = Ce(Ce.method == meth(p), :);
    R = Ro(Ro.method == meth(p), :); P = Pa(Pa.method == meth(p), :);
    % 底面：测绘任务（按扇区着色）
    for k = 0:5
        m = T.sec == k;
        scatter3(a, T.x(m) / 1000, T.y(m) / 1000, zeros(sum(m), 1), 9, secc(k + 1, :) * 0.85, 's', 'filled');
    end
    % 扇区时间柱与空缺/交接区间
    vac = 0;
    for j = 0:5
        cx = C.cx(C.role == j) / 1000; cy = C.cy(C.role == j) / 1000;
        plot3(a, [cx cx], [cy cy], [0 8], '-', 'Color', [0.55 0.55 0.55], 'LineWidth', 0.6);
        Rj = sortrows(R(R.role == j, :), 't'); tt = Rj.t / 3600;
        isv = Rj.mode == "vacant" | Rj.mode == "takeover"; ish = Rj.mode == "switch";
        vac = vac + sum(isv) / 60;
        for q = {isv, S.GAP, 3.2; ish, S.HO, 3.2}'
            msk = q{1}; d = diff([0; msk; 0]); s0 = find(d == 1); s1 = find(d == -1) - 1;
            for k = 1:numel(s0)
                plot3(a, [cx cx], [cy cy], [tt(s0(k)) min(tt(s1(k)) + 1 / 60, 8)], '-', 'Color', q{2}, 'LineWidth', q{3});
            end
        end
    end
    % 协调平台轨迹
    ids = unique(P.pid);
    for i = ids'
        Q = sortrows(P(P.pid == i, :), 't');
        t = Q.t / 3600; x = Q.x / 1000; y = Q.y / 1000; hold_ = Q.nroles > 0;
        brk = [1; find(diff(Q.t) > 61 | diff(hold_) ~= 0) + 1; height(Q) + 1];
        col = S.UAV * 0.85; if Q.kind(1) == 2, col = S.MAN; end
        for k = 1:numel(brk) - 1
            ix = brk(k):min(brk(k + 1), height(Q));
            if brk(k + 1) <= height(Q) && Q.t(brk(k + 1)) - Q.t(brk(k + 1) - 1) > 61, ix = brk(k):brk(k + 1) - 1; end
            if numel(ix) < 2, continue; end
            if hold_(ix(1))
                plot3(a, x(ix), y(ix), t(ix), '-', 'Color', col, 'LineWidth', 1.5);
            end
        end
    end
    view(a, -38, 22); xr = [min(T.x) max(T.x)] / 1000 + [-2 2]; yr = [min(T.y) max(T.y)] / 1000 + [-2 2]; xlim(a, xr); ylim(a, yr); zlim(a, [0 8]);
    set(a, 'FontName', S.FONT, 'FontSize', 7.5, 'LineWidth', 0.6, 'TickDir', 'out', 'Box', 'off', 'GridColor', [0.88 0.88 0.88], 'GridAlpha', 1, ...
        'XTick', -20:5:20, 'YTick', -20:5:20, 'ZTick', 0:2:8);
    grid(a, 'on');
    xlabel(a, '东向 (km)', 'FontSize', 8); ylabel(a, '北向 (km)', 'FontSize', 8); zlabel(a, '任务时间 (h)', 'FontSize', 8);
    text(a, 0, 1.03, L{p}, 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, 'FontWeight', 'bold');
    text(a, 0.07, 1.03, sprintf('%s：职能空缺 %.1f 职能·h', mlab{p}, vac), 'Units', 'normalized', 'FontName', S.FONT, 'FontSize', 8);
end
% 图例
lg = axes(f, 'Position', [0.08 0.0 0.86 0.04]); hold(lg, 'on'); axis(lg, 'off'); xlim(lg, [0 100]); ylim(lg, [0 1]);
it = {S.MAN, '-', 1.4, '有人机轨迹（承担职能）'; S.UAV * 0.85, '-', 1.4, '协调无人机轨迹（承担职能）'; S.GAP, '-', 3.2, '职能空缺'; S.HO, '-', 3.2, '交接中'};
xs = [0 27 58 76];
for k = 1:4
    plot(lg, [xs(k) xs(k) + 4], [0.5 0.5], it{k, 2}, 'Color', it{k, 1}, 'LineWidth', it{k, 3});
    text(lg, xs(k) + 5, 0.5, it{k, 4}, 'FontName', S.FONT, 'FontSize', 7.5, 'VerticalAlignment', 'middle');
end
exportgraphics(f, '../figs/doc_t9_cube.png', 'Resolution', 400, 'BackgroundColor', 'white'); close(f);
