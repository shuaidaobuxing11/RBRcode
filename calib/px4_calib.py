"""PX4 Flight Review 公开日志元数据 -> 小型无人机非计划退出率 / 架次时长 标定。
模式与故障标签编号取自 PX4/flight_review app/plot_app/config_tables.py。"""
import json, sys
import numpy as np
from scipy.stats import chi2
d = json.load(open(sys.argv[1]))
MR = {"Quadrotor", "Hexarotor", "Octorotor"}
FW = {"Fixed Wing", "VTOL Standard", "Tiltrotor VTOL", "Two-rotor VTOL (Tailsitter)", "Quad-rotor VTOL (Tailsitter)"}
RATED = {"good", "great", "unsatisfactory", "crash_sw_hw", "crash_pilot", "BRAVO!", "BRAWO!"}
def poisson_ci(k, a=0.05):
    lo = 0.0 if k == 0 else chi2.ppf(a / 2, 2 * k) / 2
    return lo, chi2.ppf(1 - a / 2, 2 * k + 2) / 2
out = {}
for name, S in [("multirotor", MR), ("fixedwing_vtol", FW)]:
    pop = []
    for x in d:
        if x.get("mav_type") not in S:
            continue
        dur = x.get("duration_s") or 0
        md = sum(t for m, t in (x.get("flight_mode_durations") or []) if m == 3)
        if dur >= 600 and md >= 300:
            pop.append(x)
    hrs = sum(x["duration_s"] for x in pop) / 3600
    seq = [[m for m, t in (x.get("flight_mode_durations") or []) if t > 2] for x in pop]
    term = sum(1 for s in seq if 13 in s)                    # Terminate
    desc = sum(1 for s in seq if 12 in s)                    # Descend（无定位时的失效保护下降）
    # 任务中断：Mission 之后出现 RTL/Land，再之后又回到 Mission（说明先前返航非计划结束）——保守下界
    def interrupted(s):
        for a in range(len(s)):
            if s[a] == 3:
                for b in range(a + 1, len(s)):
                    if s[b] in (5, 18, 12, 13):
                        return True
                return False
        return False
    rtl_after_mission = sum(1 for s in seq if interrupted(s))
    rated = [x for x in pop if x.get("rating") in RATED]
    rh = sum(x["duration_s"] for x in rated) / 3600
    crash = sum(1 for x in rated if x["rating"] == "crash_sw_hw")
    lab_hw = sum(1 for x in pop if set(x.get("error_labels") or []) & {4, 5, 6})
    durs = np.array([x["duration_s"] for x in pop]) / 60
    r = dict(flights=len(pop), hours=round(hrs, 1),
             terminate=term, descend=desc,
             failsafe_per_h=round((term + desc) / hrs, 5), failsafe_ci=[round(v / hrs, 5) for v in poisson_ci(term + desc)],
             rated_flights=len(rated), rated_hours=round(rh, 1), crash_sw_hw=crash,
             crash_per_h=round(crash / rh, 5) if rh else None, crash_ci=[round(v / rh, 5) for v in poisson_ci(crash)] if rh else None,
             labeled_hw_sw_sensor=lab_hw,
             mission_then_rtl_land_frac=round(rtl_after_mission / len(pop), 3),
             dur_min_p=dict(zip(["p10", "p25", "p50", "p75", "p90", "p99"], np.percentile(durs, [10, 25, 50, 75, 90, 99]).round(1).tolist())))
    out[name] = r
    print(name, json.dumps(r, ensure_ascii=False))
json.dump(out, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
