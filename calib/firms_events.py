"""NASA FIRMS VIIRS(S-NPP + NOAA-20) 2024 美国火点 -> 客观选取最大的若干火灾事件，并导出“相邻两次过境”的任务快照。
事件识别：按 0.02° 网格 + 日期做空间-时间连通（8 邻域、相邻 2 天内连通），按检测点总数排序。"""
import sys, json
import numpy as np, pandas as pd
from scipy import ndimage
df = pd.concat([pd.read_csv(f, usecols=["latitude", "longitude", "acq_date", "acq_time", "satellite", "frp", "confidence", "daynight", "type"]) for f in sys.argv[1].split(",")], ignore_index=True)
df = df[(df.type == 0) & (df.confidence != "l")]                       # 仅植被火、去掉低置信度
df = df[(df.longitude > -125) & (df.longitude < -66) & (df.latitude > 24) & (df.latitude < 50)]   # 本土
df["t"] = pd.to_datetime(df.acq_date + " " + df.acq_time.astype(str).str.zfill(4), format="%Y-%m-%d %H%M", utc=True)
df["day"] = (df.t - pd.Timestamp("2024-01-01", tz="UTC")).dt.days
g = 0.02
df["gx"] = ((df.longitude + 125) / g).astype(int); df["gy"] = ((df.latitude - 24) / g).astype(int)
# 粗网格 3D 体素连通（x, y, day）；为控制内存按 0.06° 先聚合
cx, cy = df.gx // 3, df.gy // 3
vol = np.zeros((cx.max() + 2, cy.max() + 2, df.day.max() + 3), bool)
vol[cx, cy, df.day] = True
st = np.ones((3, 3, 3), bool)
lab, n = ndimage.label(vol, structure=st)
df["ev"] = lab[cx, cy, df.day]
sizes = df.groupby("ev").size().sort_values(ascending=False)
top = sizes.head(int(sys.argv[3])).index
rows = []
for e in top:
    s = df[df.ev == e]
    # 过境（overpass）：同一事件内按时间间隔 > 3h 切分
    ts = (s.t.astype("int64") // 10**9).values
    tt = np.sort(np.unique(ts))
    passes, cur = [], [tt[0]]
    for a, b in zip(tt[:-1], tt[1:]):
        if (b - a) / 3600 > 3:
            passes.append(cur); cur = []
        cur.append(b)
    passes.append(cur)
    s = s.assign(pas=np.searchsorted(np.array([p[0] for p in passes]), ts, side="right") - 1)
    pc = s.groupby("pas").size()
    rows.append(dict(ev=int(e), n=len(s), start=str(s.t.min())[:16], end=str(s.t.max())[:16],
                     lat=round(s.latitude.mean(), 3), lon=round(s.longitude.mean(), 3),
                     span_km=round(111 * max(s.latitude.max() - s.latitude.min(),
                                             (s.longitude.max() - s.longitude.min()) * np.cos(np.radians(s.latitude.mean()))), 1),
                     passes=len(pc), max_pass=int(pc.max())))
    s.to_csv(f"{sys.argv[2]}/event_{len(rows):02d}.csv", index=False)
ev = pd.DataFrame(rows)
ev.to_csv(f"{sys.argv[2]}/events_index.csv", index=False)
print(ev.to_string())
