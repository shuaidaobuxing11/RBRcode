% 说明图4 创新点定位：代表性工作与本文的能力对比（实心=具备，半实心=部分，空心=不具备）
C = drawlib.C;
rows = {'Notomista 等, T-RO 2022', 'Ramachandran 等, IROS 2019', 'Wang 等 (ROMA), ICML 2020', ...
        'Liu 等, IEEE/ACM ToN 2022', 'Ongaro 等 (Raft), ATC 2014', 'Bredereck 等, AAAI 2020', ...
        'Bullinger 等, AAAI 2024', 'Bhattacharya 等, ICML 2025', '本文 RBR'};
cols = {'失效后\newline重构', '协调职能\newline单独决策', '接替代价\newline依就绪度', '利用可\newline预知退出', ...
        '多职能\newline同时接替', '改动次数\newline有界', '真实退出\newline数据标定'};
M = [2 0 0 1 0 0 0;
     2 0 0 0 0 0 0;
     0 1 0 0 0 0 0;
     2 1 0 0 0 0 0;
     2 2 1 0 0 0 0;
     0 0 0 0 0 2 0;
     0 0 0 0 0 1 0;
     0 0 0 0 0 2 0;
     2 2 2 2 2 1 2];
ax = drawlib.canvas(18, 11.5);
x0 = 62; dx = 18; y0 = 92; dy = 9;
rectangle(ax, 'Position', [2 y0 - 8 * dy - dy / 2 176 dy], 'FaceColor', [0.93 0.95 0.98], 'EdgeColor', 'none');
for j = 1:numel(cols)
    text(ax, x0 + (j - 1) * dx, 106, cols{j}, 'FontName', drawlib.FONT, 'FontSize', 9, 'HorizontalAlignment', 'center', ...
        'VerticalAlignment', 'middle', 'Interpreter', 'tex', 'FontWeight', 'bold');
end
plot(ax, [2 178], [99 99], 'k-', 'LineWidth', 1.0);
for i = 1:numel(rows)
    yy = y0 - (i - 1) * dy;
    fw = 'normal'; if i == numel(rows), fw = 'bold'; end
    text(ax, 4, yy, rows{i}, 'FontName', drawlib.FONT, 'FontSize', 9.5, 'VerticalAlignment', 'middle', 'FontWeight', fw);
    for j = 1:numel(cols)
        cx = x0 + (j - 1) * dx; r = 2.6; th = linspace(0, 2 * pi, 60);
        col = C.ours;
        if M(i, j) == 2
            patch(ax, cx + r * cos(th), yy + r * sin(th), col, 'EdgeColor', col, 'LineWidth', 1.1);
        elseif M(i, j) == 1
            patch(ax, cx + r * cos(th), yy + r * sin(th), 'w', 'EdgeColor', col, 'LineWidth', 1.1);
            t2 = linspace(pi / 2, 3 * pi / 2, 30);
            patch(ax, [cx + r * cos(t2) cx], [yy + r * sin(t2) yy], col, 'EdgeColor', 'none');
        else
            patch(ax, cx + r * cos(th), yy + r * sin(th), 'w', 'EdgeColor', [0.55 0.55 0.55], 'LineWidth', 1.0);
        end
    end
end
plot(ax, [2 178], [y0 - 8.5 * dy y0 - 8.5 * dy], 'k-', 'LineWidth', 1.0);
drawlib.save(ax, '../figs/doc_s4_matrix.png');
