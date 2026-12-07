"""为 MATLAB 作图导出数据：PX4 任务飞行时长、示例场景（Park Fire）任务格与扇区划分。"""
import json, sys
sys.path.insert(0, ".")
import numpy as np, pandas as pd
from sim2 import Sim2, load_scenario
d = json.load(open("data/px4/dbinfo.json"))
MR = {"Quadrotor", "Hexarotor", "Octorotor"}
FW = {"Fixed Wing", "VTOL Standard", "Tiltrotor VTOL", "Two-rotor VTOL (Tailsitter)", "Quad-rotor VTOL (Tailsitter)"}
rows = []
for x in d:
    t = x.get("mav_type"); dur = x.get("duration_s") or 0
    md = sum(s for m, s in (x.get("flight_mode_durations") or []) if m == 3)
    if dur >= 600 and md >= 300 and (t in MR or t in FW):
        rows.append((1 if t in MR else 2, dur / 60))
pd.DataFrame(rows, columns=["type", "dur_min"]).to_csv("matlab/data/px4_durations.csv", index=False)
cal = json.load(open("calib/px4_calib.json"))
R = [("多旋翼 失效保护", cal["multirotor"]["failsafe_per_h"], *cal["multirotor"]["failsafe_ci"]),
     ("多旋翼 系统坠毁", cal["multirotor"]["crash_per_h"], *cal["multirotor"]["crash_ci"]),
     ("固定翼/垂起 失效保护", cal["fixedwing_vtol"]["failsafe_per_h"], *cal["fixedwing_vtol"]["failsafe_ci"]),
     ("Predator（军用大型）", 32 / 1e5, 32 / 1e5, 32 / 1e5)]
pd.DataFrame(R, columns=["name", "rate", "lo", "hi"]).to_csv("matlab/data/px4_rates.csv", index=False)
T = load_scenario("ev05_p1")
s = Sim2(T, 0)
pd.DataFrame(dict(x=s.t_xy[:, 0] / 1000, y=s.t_xy[:, 1] / 1000, rel=s.t_rel / 3600, sec=s.t_sec + 1, val=s.t_val)).to_csv("matlab/data/scenario_ev05.csv", index=False)
pd.DataFrame(dict(x=s.cent[:, 0] / 1000, y=s.cent[:, 1] / 1000)).to_csv("matlab/data/scenario_ev05_cent.csv", index=False)
pd.DataFrame(dict(x=[s.base_cu[0] / 1000, s.base_m[0] / 1000], y=[s.base_cu[1] / 1000, s.base_m[1] / 1000])).to_csv("matlab/data/scenario_ev05_base.csv", index=False)
print(len(rows), "flights;", len(T), "tasks")
