classdef nstyle
    % 顶刊风格数据图模板：细坐标轴、无外框无网格、刻度朝外、粗体小写面板字母、每种方法固定颜色
    properties (Constant)
        FONT = 'PingFang SC';
        FS = 7.5;                                   % 刻度字号
        M0  = [0.62 0.62 0.62];                     % 被动接替
        M1  = [0.49 0.38 0.67];                     % 全局重算
        M2  = [0.16 0.56 0.54];                     % 状态感知接替
        RBR = [0.84 0.30 0.12];                     % 本方案
        UB  = [0.10 0.10 0.10];                     % 理想上限
        LIGHT = [0.55 0.71 0.86];                   % 松耦合（浅）
        DARK  = [0.13 0.30 0.53];                   % 强耦合（深）
        INK = [0.15 0.15 0.15];
        MAN = [0.17 0.30 0.50];                     % 有人机承担
        UAV = [0.60 0.74 0.88];                     % 无人机承担
        GAP = [0.84 0.30 0.12];                     % 职能空缺
        HO  = [0.96 0.76 0.40];                     % 交接中
    end
    methods (Static)
        function f = fig(wcm, hcm)
            f = figure('Units', 'centimeters', 'Position', [2 2 wcm hcm], 'Color', 'w', 'Visible', 'off', 'Renderer', 'painters');
        end
        function a = ax(a, letter, ttl)
            set(a, 'FontName', nstyle.FONT, 'FontSize', nstyle.FS, 'Box', 'off', 'TickDir', 'out', 'LineWidth', 0.6, ...
                'TickLength', [0.018 0.018], 'XColor', nstyle.INK, 'YColor', nstyle.INK, 'XGrid', 'off', 'YGrid', 'off', ...
                'XMinorTick', 'off', 'YMinorTick', 'off', 'Color', 'none');
            a.XLabel.FontSize = 8; a.YLabel.FontSize = 8;
            if nargin > 2 && ~isempty(ttl)
                title(a, ttl, 'FontName', nstyle.FONT, 'FontSize', 8, 'FontWeight', 'normal', 'Color', nstyle.INK);
                a.TitleHorizontalAlignment = 'left';
            end
            if nargin > 1 && ~isempty(letter)
                text(a, -0.17, 1.015, letter, 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, ...
                    'FontWeight', 'bold', 'HorizontalAlignment', 'left', 'VerticalAlignment', 'bottom', 'Color', [0 0 0]);
            end
        end
        function raincloud(a, x, d, col, w)
            % 竖向雨云图：右侧半小提琴 + 箱线 + 左侧抖动散点
            if nargin < 5, w = 0.35; end
            d = d(:); d = d(~isnan(d));
            span = max(d) - min(d);
            yy = linspace(min(d) - 0.1 * span, max(d) + 0.1 * span, 200);
            if exist('ksdensity', 'file') == 2
                fy = ksdensity(d, yy);
            else
                bandwidth = max(1.06 * std(d) * numel(d)^(-1/5), eps);
                fy = mean(exp(-0.5 * ((yy - d) / bandwidth).^2), 1);
            end
            fy = fy / max(fy) * w;
            patch(a, [x + 0.04 + fy, x + 0.04 * ones(size(fy))], [yy fliplr(yy)], col, 'FaceAlpha', 0.35, 'EdgeColor', col, 'LineWidth', 0.6);
            q = quantile(d, [0.25 0.5 0.75]);
            patch(a, x + [-0.03 0.03 0.03 -0.03], [q(1) q(1) q(3) q(3)], col, 'EdgeColor', 'none');
            plot(a, x + [-0.06 0.06], [q(2) q(2)], 'w-', 'LineWidth', 1.4);
            rng(3); jx = x - 0.12 - 0.12 * rand(size(d));
            scatter(a, jx, d, 7, col, 'filled', 'MarkerFaceAlpha', 0.7);
        end
        function legendline(a, items, loc)
            % items: {颜色, 线型, 标记, 文本}
            h = gobjects(size(items, 1), 1);
            for k = 1:size(items, 1)
                h(k) = plot(a, nan, nan, items{k, 2}, 'Color', items{k, 1}, 'Marker', items{k, 3}, 'MarkerFaceColor', items{k, 1}, ...
                    'MarkerEdgeColor', 'none', 'MarkerSize', 4.5, 'LineWidth', 1.3);
            end
            legend(a, h, items(:, 4), 'Location', loc, 'Box', 'off', 'FontSize', 7, 'FontName', nstyle.FONT);
        end
        function save(f, fn)
            exportgraphics(f, fn, 'Resolution', 400, 'BackgroundColor', 'white'); close(f);
        end
    end
end
