% 说明图5 推进路线
C = drawlib.C;
ax = drawlib.canvas(18, 6.4);
w = 40.5; gap = 5; y = 24; h = 34; x0 = 3;
xs = x0 + (0:3) * (w + gap);
drawlib.box(ax, xs(1), y, w, h, C.phys, '理论补强', {'多职能容量耦合下', '的切换次数界', '与离线最优的差距'}, 'fs', 9, 'tfs', 10.5);
drawlib.box(ax, xs(2), y, w, h, C.ours, '方法补强', {'接替可用性规划', '空闲平台何时换电', '缩小0.61 pp差距'}, 'fs', 9, 'tfs', 10.5, 'lw', 2.0);
drawlib.box(ax, xs(3), y, w, h, C.valid, '正式实验', {'多年份多地区火点', '增加区域巡检场景', '调参与测试分离'}, 'fs', 9, 'tfs', 10.5);
drawlib.box(ax, xs(4), y, w, h, C.out, '成文投稿', {'AAAI等CCF-A', '公开仿真与数据', '同步整理为第5章'}, 'fs', 9, 'tfs', 10.5);
for k = 1:3
    drawlib.arrow(ax, [xs(k)+w y+h/2; xs(k+1) y+h/2]);
end
drawlib.box(ax, x0, 3, 177, 14, C.prep, '已完成：选题分析、真实数据标定、仿真与预验证、初步结果', {}, 'tfs', 10);
drawlib.arrow(ax, [xs(1)+w/2 17; xs(1)+w/2 y]);
drawlib.save(ax, '../figs/doc_s5_roadmap.png');
