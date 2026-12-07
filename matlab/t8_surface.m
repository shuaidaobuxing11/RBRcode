% 三维图一：本方案提升的响应曲面（强耦合，每格 11 个真实场景配对平均）
S = nstyle;
A = readtable('data/v3_surfA.csv'); B = readtable('data/v3_surfB.csv');
f = S.fig(17.8, 8.6);
cmA = [linspace(0.99, 0.62, 256)' linspace(0.90, 0.13, 256)' linspace(0.80, 0.05, 256)'];
cmB = [linspace(0.93, 0.07, 256)' linspace(0.96, 0.34, 256)' linspace(0.98, 0.54, 256)'];
cfg = {A, 'q_u', 'n_cu', '无人机协调质量 q', '协调无人机数量', '对被动接替的提升（百分点）', cmA, 'a', '本方案相对被动接替', 1; ...
       B, 'q_u', 'E_cu', '无人机协调质量 q', '协调无人机续航 (min)', '对状态感知接替的提升（百分点）', cmB, 'b', '本方案相对状态感知接替', 1 / 60};
pos = {[0.04 0.10 0.40 0.80], [0.54 0.10 0.40 0.80]};
for p = 1:2
    T = cfg{p, 1}; xs = unique(T.(cfg{p, 2})); ys = unique(T.(cfg{p, 3}));
    Z = zeros(numel(ys), numel(xs));
    for i = 1:numel(ys), for j = 1:numel(xs), Z(i, j) = T.gain(T.(cfg{p, 3}) == ys(i) & T.(cfg{p, 2}) == xs(j)); end, end
    ysc = ys * cfg{p, 10};
    [X, Y] = meshgrid(xs, ysc);
    [Xi, Yi] = meshgrid(linspace(min(xs), max(xs), 60), linspace(min(ysc), max(ysc), 60));
    % 二次响应面拟合（标准化坐标）：z = b0 + b1 u + b2 v + b3 u^2 + b4 uv + b5 v^2
    mu = [mean(X(:)) mean(Y(:))]; sg = [std(X(:)) std(Y(:))];
    U = (X(:) - mu(1)) / sg(1); Vv = (Y(:) - mu(2)) / sg(2);
    Dm = [ones(size(U)) U Vv U .^ 2 U .* Vv Vv .^ 2]; bcoef = Dm \ Z(:);
    fz = @(x, y) [ones(numel(x), 1) (x(:) - mu(1)) / sg(1) (y(:) - mu(2)) / sg(2) ((x(:) - mu(1)) / sg(1)) .^ 2 ...
        ((x(:) - mu(1)) / sg(1)) .* ((y(:) - mu(2)) / sg(2)) ((y(:) - mu(2)) / sg(2)) .^ 2] * bcoef;
    Zi = reshape(fz(Xi, Yi), size(Xi)); Zf = reshape(fz(X, Y), size(X));
    R2 = 1 - sum((Z(:) - Zf(:)) .^ 2) / sum((Z(:) - mean(Z(:))) .^ 2);
    a = axes(f, 'Position', pos{p}); hold(a, 'on');
    zfl = floor(min(Z(:)) - 0.8);
    [~, hc] = contourf(a, Xi, Yi, Zi, 10, 'LineColor', 'none'); hc.ZLocation = zfl; %#ok<NASGU>
    Cm = contourc(Xi(1, :), Yi(:, 1), Zi, 8); k = 1;
    while k < size(Cm, 2)
        n = Cm(2, k); plot3(a, Cm(1, k + 1:k + n), Cm(2, k + 1:k + n), zfl * ones(1, n), '-', 'Color', [1 1 1 0.8], 'LineWidth', 0.5); k = k + n + 1;
    end
    surf(a, Xi, Yi, Zi, 'EdgeColor', 'none', 'FaceColor', 'interp', 'FaceAlpha', 0.92, 'FaceLighting', 'gouraud', ...
        'AmbientStrength', 0.6, 'DiffuseStrength', 0.6, 'SpecularStrength', 0.1);
    for j = 1:numel(xs), yy = linspace(min(ysc), max(ysc), 60)'; plot3(a, xs(j) * ones(60, 1), yy, fz(xs(j) * ones(60, 1), yy), '-', 'Color', [1 1 1 0.6], 'LineWidth', 0.4); end
    for i = 1:numel(ysc), xx = linspace(min(xs), max(xs), 60)'; plot3(a, xx, ysc(i) * ones(60, 1), fz(xx, ysc(i) * ones(60, 1)), '-', 'Color', [1 1 1 0.6], 'LineWidth', 0.4); end
    % 实测格点与残差竖线
    for q = 1:numel(Z)
        plot3(a, [X(q) X(q)], [Y(q) Y(q)], [Zf(q) Z(q)], '-', 'Color', [0.2 0.2 0.2 0.6], 'LineWidth', 0.5);
    end
    scatter3(a, X(:), Y(:), Z(:), 9, [0.12 0.12 0.12], 'filled');
    text(a, 1.0, 0.98, sprintf('二次响应面拟合 R^2 = %.2f', R2), 'Units', 'normalized', 'HorizontalAlignment', 'right', 'FontName', S.FONT, 'FontSize', 7);
    colormap(a, cfg{p, 7}); clim(a, [min(Z(:)) max(Z(:))]);
    view(a, -52, 24); camlight(a, 'headlight'); lighting(a, 'gouraud');
    xlim(a, [min(xs) max(xs)]); ylim(a, [min(ysc) max(ysc)]); zlim(a, [zfl max(Z(:)) + 0.3]);
    set(a, 'FontName', S.FONT, 'FontSize', 7.5, 'LineWidth', 0.6, 'TickDir', 'out', 'Box', 'off', 'GridColor', [0.85 0.85 0.85], 'GridAlpha', 1);
    grid(a, 'on'); a.XGrid = 'on'; a.YGrid = 'on'; a.ZGrid = 'on';
    xlabel(a, cfg{p, 4}, 'FontSize', 8); ylabel(a, cfg{p, 5}, 'FontSize', 8); zlabel(a, '提升（百分点）', 'FontSize', 8);
    cb = colorbar(a, 'eastoutside'); cb.Position = [pos{p}(1) + pos{p}(3) + 0.005 0.30 0.010 0.40]; cb.FontSize = 7; cb.TickDirection = 'out'; cb.Box = 'off';
    text(a, 0, 1.06, cfg{p, 8}, 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, 'FontWeight', 'bold');
    text(a, 0.07, 1.06, cfg{p, 9}, 'Units', 'normalized', 'FontName', S.FONT, 'FontSize', 8);
end
exportgraphics(f, '../figs/doc_t8_surface.png', 'Resolution', 400, 'BackgroundColor', 'white'); close(f);
