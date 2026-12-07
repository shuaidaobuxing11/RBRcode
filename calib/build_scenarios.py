"""由 FIRMS 火灾事件构造“应急测绘”任务场景（每个场景 = 某事件相邻两次过境组）。
- 1 km 网格；过境 k 的热点格 -> 任务开始即发布；过境 k+1 新出现的格 -> 任务期间陆续发布
  （按与过境 k 火区最近距离排序映射到 [0, 0.75H]，近似蔓延先后，属建模近似）；
- 两次过境均为热点的格 -> 在 H/2 发布一次复测任务；
- 价值 = 1 + ln(1 + 格内 FRP 之和[MW])；裁剪到以过境 k 火区中心为中心的 50x50 km。"""
import sys, glob, json
import numpy as np, pandas as pd
src, dst, H = sys.argv[1], sys.argv[2], float(sys.argv[3])
idx = pd.read_csv(f"{src}/events_index.csv")
meta = []
for r, e in enumerate(idx.itertuples(), 1):
    if e.span_km > 160:          # 跨度过大多为大量分散小火点（农业烧荒）拼接，不视为单一事件
        continue
    s = pd.read_csv(f"{src}/event_{r:02d}.csv")
    s["ts"] = pd.to_datetime(s.t).astype("int64") // 10**9
    pc = s.groupby("pas").agg(n=("ts", "size"), t0=("ts", "min"))
    pairs = []
    for a, b in zip(pc.index[:-1], pc.index[1:]):
        gap = (pc.t0[b] - pc.t0[a]) / 3600
        if pc.n[a] >= 150 and pc.n[b] >= 150 and 6 <= gap <= 18:
            pairs.append((a, b, gap))
    if not pairs:
        continue
    pairs = sorted(pairs, key=lambda p: -pc.n[p[0]])[:3]
    for (a, b, gap) in pairs:
        A, B = s[s.pas == a], s[s.pas == b]
        lat0, lon0 = A.latitude.median(), A.longitude.median()
        def km(df):
            return np.c_[(df.longitude - lon0) * 111.32 * np.cos(np.radians(lat0)), (df.latitude - lat0) * 110.57]
        def cells(df):
            xy = km(df); m = (np.abs(xy) <= 25).all(1)
            g = pd.DataFrame(dict(cx=np.floor(xy[m, 0]).astype(int), cy=np.floor(xy[m, 1]).astype(int), frp=df.frp.values[m]))
            return g.groupby(["cx", "cy"]).frp.sum()
        ca, cb = cells(A), cells(B)
        rows = []
        for (cx, cy), f in ca.items():
            rows.append((cx + .5, cy + .5, 0.0, 1 + np.log1p(f)))
        both = ca.index.intersection(cb.index)
        for (cx, cy) in both:
            rows.append((cx + .5, cy + .5, 0.5 * H, 1 + np.log1p(cb[(cx, cy)])))
        new = cb.index.difference(ca.index)
        if len(new):
            pa = np.array([[x + .5, y + .5] for x, y in ca.index]); pn = np.array([[x + .5, y + .5] for x, y in new])
            dmin = np.sqrt(((pn[:, None] - pa[None]) ** 2).sum(-1)).min(1)
            rank = dmin.argsort().argsort() / max(len(new) - 1, 1)
            for k, (cx, cy) in enumerate(new):
                rows.append((cx + .5, cy + .5, rank[k] * 0.75 * H, 1 + np.log1p(cb[(cx, cy)])))
        T = pd.DataFrame(rows, columns=["x_km", "y_km", "release_s", "value"])
        name = f"ev{r:02d}_p{a}"
        T.to_csv(f"{dst}/{name}.csv", index=False)
        meta.append(dict(name=name, event_rank=r, lat=round(lat0, 3), lon=round(lon0, 3), date=str(A.t.min())[:16], gap_h=round(gap, 1),
                         n_init=len(ca), n_revisit=len(both), n_new=len(new), n_tasks=len(T),
                         extent_km=round(float(np.ptp(T.x_km.values) + np.ptp(T.y_km.values)) / 2, 1)))
M = pd.DataFrame(meta); M.to_csv(f"{dst}/scenarios_index.csv", index=False)
print(M.to_string()); print("scenarios:", len(M), " tasks median:", M.n_tasks.median())
