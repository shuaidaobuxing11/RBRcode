classdef drawlib
    % 流程图/结构图绘制工具：圆角框（粗体标题 + 说明行）、实线/虚线箭头、图例
    properties (Constant)
        FONT = 'Songti SC';
        C = struct( ...
            'data',  [0.894 0.416 0.180], ...   % 数据
            'prep',  [0.851 0.851 0.851], ...   % 预处理
            'model', [0.239 0.616 0.878], ...   % 模型
            'ours',  [0.122 0.306 0.475], ...   % 本文方法
            'ref',   [0.659 0.831 0.949], ...   % 对照
            'valid', [0.478 0.800 0.361], ...   % 验证
            'phys',  [0.910 0.722 0.290], ...   % 物理/规则
            'out',   [0.361 0.102 0.310], ...   % 输出
            'edge',  [0.15 0.15 0.15]);
    end
    methods (Static)
        function ax = canvas(wcm, hcm)
            % 1 个数据单位 = 1 mm
            f = figure('Units', 'centimeters', 'Position', [2 2 wcm hcm], 'Color', 'w', 'Visible', 'off', ...
                'PaperUnits', 'centimeters', 'PaperSize', [wcm hcm]);
            ax = axes(f, 'Position', [0 0 1 1]); hold(ax, 'on');
            axis(ax, [0 wcm * 10 0 hcm * 10]); axis(ax, 'off'); set(ax, 'DataAspectRatio', [1 1 1]);
        end
        function box(ax, x, y, w, h, fc, ttl, lines, varargin)
            % x,y 为左下角
            p = inputParser; addParameter(p, 'dash', false); addParameter(p, 'fs', 9.5); addParameter(p, 'tfs', 10.5);
            addParameter(p, 'lw', 1.1); addParameter(p, 'tcolor', []); addParameter(p, 'top', false);
            parse(p, varargin{:}); o = p.Results;
            ls = '-'; if o.dash, ls = '--'; end
            rectangle(ax, 'Position', [x y w h], 'Curvature', [min(0.12, 1.6/w) min(0.12, 1.6/h)], 'FaceColor', fc, ...
                'EdgeColor', drawlib.C.edge, 'LineWidth', o.lw, 'LineStyle', ls);
            tc = o.tcolor; if isempty(tc), if mean(fc) < 0.4, tc = [1 1 1]; else, tc = [0 0 0]; end, end
            n = numel(lines); lh = o.fs * 0.47; th = o.tfs * 0.52;   % 行高（mm）
            top = y + h / 2 + (th + n * lh) / 2;
            if o.top, top = y + h - 1.5; end
            text(ax, x + w / 2, top - th / 2, ttl, 'FontName', drawlib.FONT, 'FontSize', o.tfs, 'FontWeight', 'bold', ...
                'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle', 'Color', tc);
            for k = 1:n
                text(ax, x + w / 2, top - th - lh * (k - 0.5), lines{k}, 'FontName', drawlib.FONT, ...
                    'FontSize', o.fs, 'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle', 'Color', tc, 'Interpreter', 'tex');
            end
        end
        function arrow(ax, P, varargin)
            % P: N x 2 折线顶点，最后一段画箭头
            p = inputParser; addParameter(p, 'dash', false); addParameter(p, 'lw', 1.1); addParameter(p, 'head', 2.4);
            parse(p, varargin{:}); o = p.Results;
            ls = '-'; if o.dash, ls = '--'; end
            d = P(end, :) - P(end - 1, :); d = d / norm(d); nrm = [-d(2) d(1)];
            tip = P(end, :); base = tip - o.head * d;
            Q = P; Q(end, :) = base;
            plot(ax, Q(:, 1), Q(:, 2), 'Color', drawlib.C.edge, 'LineWidth', o.lw, 'LineStyle', ls);
            hw = o.head * 0.45;
            patch(ax, [tip(1) base(1) + hw * nrm(1) base(1) - hw * nrm(1)], [tip(2) base(2) + hw * nrm(2) base(2) - hw * nrm(2)], ...
                drawlib.C.edge, 'EdgeColor', 'none');
        end
        function label(ax, x, y, s, varargin)
            p = inputParser; addParameter(p, 'fs', 9.5); addParameter(p, 'bold', false); addParameter(p, 'ha', 'center');
            addParameter(p, 'rot', 0); addParameter(p, 'color', [0.25 0.25 0.25]);
            parse(p, varargin{:}); o = p.Results;
            fw = 'normal'; if o.bold, fw = 'bold'; end
            text(ax, x, y, s, 'FontName', drawlib.FONT, 'FontSize', o.fs, 'FontWeight', fw, 'HorizontalAlignment', o.ha, ...
                'VerticalAlignment', 'middle', 'Rotation', o.rot, 'Color', o.color, 'Interpreter', 'tex');
        end
        function legendrow(ax, x, y, items, fs)
            % items: {类型, 文本}；类型为 'solid' / 'dash' / 颜色
            for k = 1:size(items, 1)
                t = items{k, 1}; s = items{k, 2};
                if ischar(t) && strcmp(t, 'solid')
                    drawlib.arrow(ax, [x y; x + 11 y], 'head', 2.2); x = x + 13;
                elseif ischar(t) && strcmp(t, 'dash')
                    drawlib.arrow(ax, [x y; x + 11 y], 'dash', true, 'head', 2.2); x = x + 13;
                else
                    rectangle(ax, 'Position', [x y - 2.2 8 4.4], 'Curvature', [0.3 0.3], 'FaceColor', t, ...
                        'EdgeColor', drawlib.C.edge, 'LineWidth', 0.9); x = x + 10;
                end
                h = text(ax, x, y, s, 'FontName', drawlib.FONT, 'FontSize', fs, 'VerticalAlignment', 'middle');
                e = get(h, 'Extent'); x = e(1) + e(3) + 5;
            end
        end
        function save(ax, fn)
            exportgraphics(ancestor(ax, 'figure'), fn, 'Resolution', 300, 'BackgroundColor', 'white');
            close(ancestor(ax, 'figure'));
        end
    end
end
