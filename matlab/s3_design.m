% 说明图3 各设计选择在真实数据下的实测效果（相对关闭该设计）
S = figstyle;
E = readtable('data/story_design_effects.csv', 'TextType', 'string');
keys = ["bound" "pro" "vol" "tenure" "brt" "sync"];
lab = {'对自愿切换设界', '按续航提前交接', '收益超过代价才自愿切换', '按质量与任期选接替者', ...
       '提前换到长任期平台（原方案B）', '风险加权状态同步（原方案A）'};
f = S.fig(17.5, 7.2);
a = axes(f); hold(a, 'on');
y = 1:6; off = 0.18;
for c = 1:2
    cp = ["base" "hold"]; cp = cp(c);
    v = zeros(1, 6); e = v;
    for k = 1:6
        r = E(E.coupling == cp & E.key == keys(k), :); v(k) = r.d; e(k) = r.ci;
    end
    col = S.BL; yy = 7 - y + off; if c == 2, col = S.OR; yy = 7 - y - off; end
    h(c) = barh(a, yy, v, 0.34, 'FaceColor', col, 'EdgeColor', 'none'); %#ok<SAGROW>
    S.errh(a, yy, v, e);
end
xline(a, 0, '-', 'Color', S.DK, 'LineWidth', 0.8);
yline(a, 2.5, ':', 'Color', S.GY, 'LineWidth', 1.0);
yticks(a, 1:6); yticklabels(a, fliplr(lab)); xlim(a, [-0.75 1.3]);
xlabel(a, '采用该设计带来的任务价值变化（百分点）');
legend(a, h, {'松耦合', '强耦合'}, 'Location', 'southeast', 'Box', 'off', 'FontSize', 8);
S.ax(a);
S.save(f, '../figs/doc_s3_design.png');
