% 图：真实火灾事件分布与场景异质性（提升与场景规模无关）
S = nstyle;
E = readtable('data/v3_eventmap.csv'); G = readtable('data/v3_scen.csv', 'TextType', 'string');
H = G(G.coupling == "hold", :);
f = S.fig(17.8, 11.5);
% (a) 事件地图
a = axes(f, 'Position', [0.02 0.08 0.52 0.86]);
mapped = exist('axesm', 'file') == 2 && exist('shaperead', 'file') == 2;
if mapped
axesm('MapProjection', 'eqdconic', 'MapLatLimit', [31 50], 'MapLonLimit', [-126 -96], 'Frame', 'off', 'Grid', 'off', ...
      'MeridianLabel', 'off', 'ParallelLabel', 'off');
st = shaperead('usastatelo', 'UseGeoCoords', true);
geoshow([st.Lat], [st.Lon], 'Color', [0.70 0.70 0.70], 'LineWidth', 0.5);
for k = 1:numel(st)
    geoshow(st(k).Lat, st(k).Lon, 'DisplayType', 'polygon', 'FaceColor', [0.965 0.965 0.955], 'EdgeColor', [0.72 0.72 0.72], 'LineWidth', 0.4);
end
else
    sample = load(fullfile(matlabroot, 'toolbox', 'matlab', 'demos', 'usastates.mat'));
    hold(a, 'on');
    for k = 1:numel(sample.usastates)
        st = sample.usastates(k);
        plot(a, st.Lon, st.Lat, 'Color', [0.70 0.70 0.70], 'LineWidth', 0.5);
    end
    xlim(a, [-126 -96]); ylim(a, [31 50]); daspect(a, [1 / cosd(40), 1, 1]);
end
cm = [linspace(0.99, 0.62, 256)' linspace(0.86, 0.16, 256)' linspace(0.72, 0.05, 256)'];
cl = [0.8 3.2]; ci = round(1 + 255 * min(max((E.gain - cl(1)) / diff(cl), 0), 1));
[~, ord] = sort(E.tasks, 'descend');
for k = ord'
    if mapped
        scatterm(E.lat(k), E.lon(k), 12 + E.tasks(k) / 6, cm(ci(k), :), 'filled', 'MarkerEdgeColor', [0.2 0.2 0.2], 'LineWidth', 0.4);
    else
        scatter(a, E.lon(k), E.lat(k), 12 + E.tasks(k) / 6, cm(ci(k), :), 'filled', 'MarkerEdgeColor', [0.2 0.2 0.2], 'LineWidth', 0.4);
    end
end
if mapped, tightmap; end
axis(a, 'off');
colormap(a, cm); clim(a, cl);
cb = colorbar(a, 'southoutside'); cb.Position = [0.10 0.10 0.30 0.018]; cb.FontName = S.FONT; cb.FontSize = 7; cb.TickDirection = 'out';
cb.Label.String = '本方案相对被动接替的提升（百分点）'; cb.Label.FontSize = 7.5; cb.Box = 'off';
text(a, 0, 1.02, 'a', 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, 'FontWeight', 'bold');
text(a, 0.06, 1.02, '22个真实火灾事件（圆点大小为任务数）', 'Units', 'normalized', 'FontName', S.FONT, 'FontSize', 8);
% (b)(c)(d) 提升与场景特征
feat = {H.n_tasks, H.extent_km, H.m0}; xl = {'测绘任务数', '任务区范围 (km)', '被动接替的任务价值 (%)'};
L = {'b', 'c', 'd'};
for k = 1:3
    b = axes(f, 'Position', [0.64 0.75 - (k - 1) * 0.325 0.33 0.19]); hold(b, 'on');
    x = feat{k}; y = H.g_m0;
    scatter(b, x, y, 10, S.RBR, 'filled', 'MarkerFaceAlpha', 0.75);
    p = polyfit(x, y, 1); xx = linspace(min(x), max(x), 50); yy = polyval(p, xx);
    n = numel(x); res = y - polyval(p, x); se = sqrt(sum(res .^ 2) / (n - 2)) * sqrt(1 / n + (xx - mean(x)) .^ 2 / sum((x - mean(x)) .^ 2));
    patch(b, [xx fliplr(xx)], [yy + 1.96 * se fliplr(yy - 1.96 * se)], S.RBR, 'FaceAlpha', 0.12, 'EdgeColor', 'none');
    plot(b, xx, yy, '-', 'Color', S.RBR, 'LineWidth', 1.1);
    r = corrcoef(midrank(x), midrank(y)); rho = r(1, 2);
    text(b, 0.98, 0.95, sprintf('\\rho = %.2f', rho), 'Units', 'normalized', 'HorizontalAlignment', 'right', 'FontName', 'Helvetica', 'FontSize', 7.5);
    ylim(b, [0 4]); xlabel(b, xl{k}); ylabel(b, '提升（百分点）');
    S.ax(b, L{k});
end
S.save(f, '../figs/doc_t6_events.png');

function result = midrank(values)
    [~, ~, groups] = unique(values);
    counts = accumarray(groups, 1);
    ranks = cumsum(counts) - (counts - 1) / 2;
    result = ranks(groups);
end
