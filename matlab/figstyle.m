classdef figstyle
    % 数据图统一风格（参照参考稿：面板标题左上、图例在上、橙/蓝主色、浅网格、无外框）
    properties (Constant)
        FONT = 'PingFang SC';
        OR = [0.906 0.427 0.204];   % 橙
        BL = [0.184 0.490 0.851];   % 蓝
        GR = [0.157 0.627 0.443];   % 绿
        AM = [0.910 0.627 0.098];   % 琥珀
        GY = [0.55 0.55 0.55];      % 灰
        DK = [0.20 0.20 0.20];
    end
    methods (Static)
        function f = fig(wcm, hcm)
            f = figure('Units', 'centimeters', 'Position', [2 2 wcm hcm], 'Color', 'w', 'Visible', 'off');
        end
        function ax(a, ttl)
            % 与 nstyle 一致的顶刊风格：无网格、刻度朝外、粗体字母 + 标题
            set(a, 'FontName', figstyle.FONT, 'FontSize', 7.5, 'Box', 'off', 'XGrid', 'off', 'YGrid', 'off', ...
                'LineWidth', 0.6, 'XColor', [0.15 0.15 0.15], 'YColor', [0.15 0.15 0.15], 'TickDir', 'out', ...
                'TickLength', [0.015 0.015], 'XMinorGrid', 'off', 'YMinorGrid', 'off', 'XMinorTick', 'off', 'YMinorTick', 'off', 'Color', 'none');
            a.XLabel.FontSize = 8; a.YLabel.FontSize = 8;
            if nargin > 1
                tok = regexp(ttl, '^\(([a-z])\)\s*(.*)$', 'tokens', 'once');
                if ~isempty(tok)
                    title(a, tok{2}, 'FontName', figstyle.FONT, 'FontSize', 8, 'FontWeight', 'normal');
                    text(a, -0.17, 1.015, tok{1}, 'Units', 'normalized', 'FontName', 'Helvetica', 'FontSize', 11, ...
                        'FontWeight', 'bold', 'VerticalAlignment', 'bottom');
                else
                    title(a, ttl, 'FontName', figstyle.FONT, 'FontSize', 8, 'FontWeight', 'normal');
                end
                a.TitleHorizontalAlignment = 'left';
            end
        end
        function errh(a, y, x, e, col)
            % 水平误差棒
            for k = 1:numel(y)
                plot(a, [x(k) - e(k) x(k) + e(k)], [y(k) y(k)], '-', 'Color', [0.15 0.15 0.15], 'LineWidth', 0.9);
                plot(a, [x(k) - e(k) x(k) - e(k)], y(k) + [-0.09 0.09], '-', 'Color', [0.15 0.15 0.15], 'LineWidth', 0.9);
                plot(a, [x(k) + e(k) x(k) + e(k)], y(k) + [-0.09 0.09], '-', 'Color', [0.15 0.15 0.15], 'LineWidth', 0.9);
            end
        end
        function save(f, fn)
            exportgraphics(f, fn, 'Resolution', 300, 'BackgroundColor', 'white'); close(f);
        end
    end
end
