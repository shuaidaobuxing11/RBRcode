"""
sim2：真实数据驱动的有人/无人机“协调职能（角色）重构”仿真 —— 正式大规模实验前的预验证版本。

场景（应急测绘，导师规划中的“应急测绘”任务）：
  任务 = NASA FIRMS VIIRS 2024 真实火点构造的 1 km² 测绘格（calib/build_scenarios.py），
  信息价值随时间衰减 v*exp(-(t_done - release)/tau_v)。
  K 个扇区（按初始火点 k-means），每扇区 m 架多旋翼测绘无人机（成员），扇区需要一个“协调职能”：
  给成员分派测绘格、汇聚进度。协调者可以是有人机（容量 cap_m 个扇区、质量 q_m）或
  具备中继/协调能力的固定翼无人机（容量 1、质量 q_u）。

平台退出（全部来自真实数据或公开规程，见 calib/params.md）：
  计划退出：续航/在场时间耗尽 -> 返航、周转、再返回（无人机电池；有人机约 3-4 h 轮换，IASG 2017）；
  非计划退出：无人机故障（PX4 公开日志任务飞行的失效保护率），有人机被调往更高优先级事件（假设，扫描）。

就绪度（readiness）三个维度：
  信息：候选者手中协调状态副本的陈旧字节数 D（快照 S_snap，变更按 tau_c 指数累积）；
  位置：进入扇区通信半径所需飞行时间；
  认知：有人机接替者需要建立态势（与 D 成比例，sa_warm..sa_cold）。
接管时长：
  紧急（原协调者已失联）= v0 + a_re*m + max(移动, 轮询成员重建 D) + 认知；之前还有检测时延 d_det；
  计划（原协调者在线）  = 准备期 max(移动, D/B_direct) + 认知（原协调者继续工作） + 重关联停顿 v0 + a_re*m。

被比较的“自愿重构”策略（强制接替规则相同，以隔离贡献）：
  LR   只在必须时接替（计划退出前交接、失效后接替）
  GR   每次角色相关事件都按质量全局重算（导师规划中的“全局重算”基线）
  GRH  GR + 固定改进阈值 eps（迟滞，强基线）
  PER  每 period 秒按“计入切换代价”的目标周期重算（强基线）
  BRC  事件触发、计入切换代价、收益按剩余任务时长计（上一轮预实验中的 BR）
  BRS  ski-rental：累计遗憾达到切换代价才切换（不用任何预测，最坏情况 2-竞争）
  GRT  消融：任期感知、但不计切换代价的全局重算
  BRT  候选方法：就绪度 + 任期（续航与失效率给出的期望任期）感知的有界重构
强制接替规则 forced：CAP（能力优先）/ SAR（最短接管时间）/ TA（候选：就绪度+任期）
状态同步 sync：NONE / RRF（固定备份轮询，导师思路）/ RRA（自适应备份轮询）/
               AOI（候选：按 风险×影响×陈旧度 的指数调度 + 相关失效感知的备份布置）/ IDEAL（参照）
"""
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from pathlib import Path

SCN = Path(__file__).parent / "data" / "firms" / "scenarios"
BIG = 1e12
AIR, RTB, GROUND, OUT, DEAD = 0, 1, 2, 3, 4
MEM, CU, MAN = 0, 1, 2

P = dict(
    H=8 * 3600.0, dt=10.0, K=6, m=3, n_cu=9, n_m=2,
    v_mem=12.0, v_cu=18.0, v_m=70.0,                    # m/s
    work_km2=900.0,                                     # 每 km² 测绘作业时间 (s)
    E_mem=2400.0, E_cu=6000.0, E_m=4 * 3600.0,          # 可用续航 (s)
    swap_mem=300.0, turn_cu=900.0, turn_m=2700.0,       # 地面周转 (s)
    reserve=120.0, d_base_cu=3000.0, d_base_m=60000.0, d_stage_mem=2000.0,
    lam_mem=0.05, lam_cu=0.05, lam_m=0.03,              # 非计划退出率 (/h)
    q_m=1.0, q_u=0.85, cap_m=3, cap_u=1,
    S_snap=200e3, tau_c=600.0, B_sync=2000.0, B_direct=8000.0, B_poll=2000.0, a_poll=3.0,
    v0=15.0, a_re=2.0, d_det=10.0, R_u=5000.0, R_m=15000.0, sa_warm=120.0, sa_cold=600.0,
    tau_v=7200.0, queue=2, alloc_period=30.0, check_period=300.0,
    policy="BRT", forced="TA", sync="AOI", eps=0.1, period=1800.0, eta_plan=0.5,
    stagger=True,
    eta_sw=0.8,          # 交接准备期若涉及有人机（人工交接简报），原协调者分派质量折减（假设）
    relay=True,          # 协调者承担“信息汇聚/中继”：成果需经扇区协调者送达指挥所，空缺期间积压
    kappa=0.0,           # 每次自愿切换的扰动价格（成员·秒），用于画“价值-切换次数”前沿
    gap_risk=300.0, T_typ=4800.0,   # 任期代价中的交接缺口风险(s)与典型任期(s)，取自预验证统计（约 18% 交接出现缺口×约 25 min）
    pred_err=0.0,        # 续航（计划退出时刻）预测误差的标准差 (s)，每个架次抽一次
    planned_ho=True,     # 计划交接：已知续航即将耗尽时提前交接（False = 纯被动接替，即“退出后再接管”）
    relief=False,        # 候选：接替可用性就绪——预测轮换缺口，安排空闲协调无人机提前换电以便按时回场
    hold=False,          # 强耦合：扇区无在岗协调者时成员原地等待（IASG：复杂空中作业须持续空中监管）
    oracle="none",       # 上限分析：cont=职能永不空缺(虚拟协调者 q_u) / qual=协调质量恒为1 / both
)


def load_scenario(name):
    return pd.read_csv(SCN / f"{name}.csv")


def kmeans(X, K, rng, iters=40):
    C = X[rng.choice(len(X), K, replace=False)].copy()
    for _ in range(iters):
        lab = np.argmin(((X[:, None] - C[None]) ** 2).sum(-1), 1)
        for k in range(K):
            if (lab == k).any():
                C[k] = X[lab == k].mean(0)
    return C


class Sim2:
    def __init__(self, tasks, seed, **kw):
        c = dict(P); c.update(kw); self.c = c
        # 公共随机数：按实体类别拆分独立随机流，改变某类平台数量不会扰动其他实体的随机性（配对比较）
        rs = [np.random.default_rng(x) for x in np.random.SeedSequence(seed).spawn(9)]   # 子流按序号确定，增加第9个不影响前8个
        rng, r_mem, r_cu, r_man, f_mem, f_cu, f_man, r_geo, r_pred = rs
        self.r_pred = r_pred
        K, m = c["K"], c["m"]
        # ---------------- 任务与扇区 ----------------
        xy = tasks[["x_km", "y_km"]].values * 1000.0
        init = tasks.release_s.values <= 0
        self.cent = kmeans(xy[init] if init.sum() >= K else xy, K, rng)
        self.t_xy = xy
        self.t_sec = np.argmin(((xy[:, None] - self.cent[None]) ** 2).sum(-1), 1)
        self.t_rel = tasks.release_s.values.astype(float)
        self.t_val = tasks.value.values.astype(float)
        self.t_work = np.full(len(xy), c["work_km2"])
        self.t_prog = np.zeros(len(xy)); self.t_done = np.zeros(len(xy), bool)
        self.t_taken = np.zeros(len(xy), bool)
        self.center = xy.mean(0)
        ext = np.ptp(xy, 0).max() / 2
        ang = r_geo.uniform(0, 2 * np.pi)
        self.base_cu = self.center + (0.5 * ext + c["d_base_cu"]) * np.array([np.cos(ang), np.sin(ang)])
        self.base_m = self.center + c["d_base_m"] * np.array([np.cos(ang + 0.5), np.sin(ang + 0.5)])
        # ---------------- 平台 ----------------
        kind, home, speed, E, turn, lam = [], [], [], [], [], []
        sec = []
        for j in range(K):
            d = r_geo.uniform(0, 2 * np.pi)
            stage = self.cent[j] + c["d_stage_mem"] * np.array([np.cos(d), np.sin(d)])
            for _ in range(m):
                kind.append(MEM); home.append(stage); speed.append(c["v_mem"]); E.append(c["E_mem"])
                turn.append(c["swap_mem"]); lam.append(c["lam_mem"]); sec.append(j)
        for _ in range(c["n_cu"]):
            kind.append(CU); home.append(self.base_cu); speed.append(c["v_cu"]); E.append(c["E_cu"])
            turn.append(c["turn_cu"]); lam.append(c["lam_cu"]); sec.append(-1)
        for _ in range(c["n_m"]):
            kind.append(MAN); home.append(self.base_m); speed.append(c["v_m"]); E.append(c["E_m"])
            turn.append(c["turn_m"]); lam.append(c["lam_m"]); sec.append(-1)
        self.n = n = len(kind)
        self.kind = np.array(kind); self.home = np.array(home, float); self.speed = np.array(speed)
        self.E = np.array(E); self.turn = np.array(turn); self.lam = np.array(lam) / 3600.0
        self.sec = np.array(sec)
        self.cap = np.where(self.kind == MAN, c["cap_m"], np.where(self.kind == CU, c["cap_u"], 0))
        self.q = np.where(self.kind == MAN, c["q_m"], c["q_u"]).astype(float)
        self.R = np.where(self.kind == MAN, c["R_m"], c["R_u"]).astype(float)
        self.pos = np.zeros((n, 2)); self.status = np.full(n, AIR); self.erem = np.zeros(n)
        self.ready_at = np.zeros(n); self.target = np.zeros((n, 2))
        # 初始状态：错开（IASG：Stagger aircraft refueling so all aircraft are not down simultaneously）
        for i in range(n):
            if self.kind[i] == MEM:
                self.pos[i] = self.home[i] + r_mem.normal(0, 300, 2)
                self.erem[i] = self.E[i] * (r_mem.uniform(0.35, 1.0) if c["stagger"] else 1.0)
            elif self.kind[i] == CU:      # 分层错开：相位均匀铺开（模拟有计划的轮换）
                self.pos[i] = self.center + r_cu.normal(0, 3000, 2)
                r = (i - K * m + r_cu.uniform()) / c["n_cu"]
                self.erem[i] = self.E[i] * ((0.25 + 0.75 * r) if c["stagger"] else 1.0)
        man = np.where(self.kind == MAN)[0]
        for r, i in enumerate(man):
            if r == 0:          # 第一架有人机开场即在场
                self.pos[i] = self.center.copy(); self.erem[i] = self.E[i] * (r_man.uniform(0.45, 0.9) if c["stagger"] else 1.0)
            else:               # 其余有人机在 [0.5h, 3h] 内陆续到场（接力）
                self.status[i] = GROUND; self.pos[i] = self.home[i].copy(); self.erem[i] = self.E[i]
                self.ready_at[i] = r_man.uniform(1800, 3 * 3600) if c["stagger"] else 0.0
        self.target[:] = self.pos
        # 非计划退出：预抽样泊松事件时刻（仅在空中时生效，公共随机数）
        fr = {MEM: f_mem, CU: f_cu, MAN: f_man}
        u = [fr[self.kind[i]].exponential(1.0, 40) for i in range(n)]     # 单位率指数，按率缩放：λ 改变时序列同调
        self.fail_seq = [np.cumsum(u[i] / self.lam[i]) if self.lam[i] > 0 else np.array([np.inf]) for i in range(n)]
        self.fail_ptr = np.zeros(n, int)
        self.pred_e = np.array([r_pred.normal(0, c["pred_err"]) if c["pred_err"] > 0 else 0.0 for _ in range(n)])
        self.vac_log = []
        # ---------------- 成员任务队列 ----------------
        self.queue = [[] for _ in range(n)]       # [(task, q_alloc)]
        # ---------------- 角色 ----------------
        self.holder = -np.ones(K, int); self.pend = -np.ones(K, int)
        self.mode = np.array(["vacant"] * K, dtype=object)
        self.pend_done = np.zeros(K); self.pause_from = np.full(K, np.inf)
        self.vac_start = np.zeros(K); self.detect_at = np.zeros(K)
        self.sync_t = np.full((n, K), -np.inf)     # 副本“等效同步时刻”
        self.last_rr = np.zeros(K)
        self.regret = np.zeros(K)                 # BRS 累计遗憾
        self.deputy = -np.ones(K, int); self.standby = -np.ones(K, int)
        self.vac_cause = ["initial"] * K
        self.met = dict(vac_planned_gap=0.0, vac_fail=0.0, vac_succ_fail=0.0, vac_interrupted=0.0, vac_initial=0.0,
                        vacancy=0.0, vac_events=0, early_swaps=0, emerg=0, planned=0, voluntary=0, pause=0.0,
                        lost_bytes=0.0, sync_bytes=0.0, replans=0, nohandover=0)
        self.t = 0.0
        self.rng = rng
        self._initial_roles()

    # ================================================================ 工具
    def dist(self, a, b):
        return float(np.hypot(*(a - b)))

    def ttb(self, i):
        return self.dist(self.pos[i], self.home[i]) / self.speed[i]

    def exit_at(self, i):
        """计划退出（必须返航）时刻的预测。"""
        if self.status[i] not in (AIR, OUT):
            return self.t
        return self.t + max(self.erem[i] - self.ttb(i) - self.c["reserve"] + self.pred_e[i], 0.0)

    def held(self, i):
        return int((self.holder == i).sum() + (self.pend == i).sum())

    def stale(self, i, j):
        if self.holder[j] == i and self.mode[j] in ("ok", "switch"):
            return 0.0
        dt = self.t - self.sync_t[i, j]
        return self.c["S_snap"] * (1.0 - np.exp(-dt / self.c["tau_c"])) if np.isfinite(dt) else self.c["S_snap"]

    def set_stale(self, i, j, D):
        D = max(D, 0.0)
        S = self.c["S_snap"]
        self.sync_t[i, j] = self.t if D <= 1e-6 else self.t + self.c["tau_c"] * np.log(1 - min(D, S * (1 - 1e-12)) / S)

    def nmem(self, j):
        return int(((self.sec == j) & (self.status != DEAD)).sum())

    def w(self, j):
        """扇区价值流速代理：在空可工作的成员数（规划用）。"""
        return 0.5 + float(((self.sec == j) & (self.status == AIR)).sum())

    def move_time(self, i, j):
        return max(0.0, self.dist(self.pos[i], self.cent[j]) - self.R[i]) / self.speed[i]

    def sa_time(self, i, D):
        if self.kind[i] != MAN:
            return 0.0
        c = self.c
        return c["sa_warm"] + (c["sa_cold"] - c["sa_warm"]) * D / c["S_snap"]

    def dur_emerg(self, i, j):
        c = self.c; D = self.stale(i, j)
        info = (c["a_poll"] * self.nmem(j) + D / c["B_poll"]) if D > 1.0 else 0.0
        return c["v0"] + c["a_re"] * self.nmem(j) + max(self.move_time(i, j), info) + self.sa_time(i, D)

    def dur_planned(self, i, j):
        """返回 (准备期, 重关联停顿)。"""
        c = self.c; D = self.stale(i, j)
        prep = max(self.move_time(i, j), D / c["B_direct"]) + self.sa_time(i, D)
        return prep, c["v0"] + c["a_re"] * self.nmem(j)

    def tenure(self, i):
        """期望任期：min(计划在场剩余, 任务剩余) 经失效率折扣。"""
        T = max(min(self.exit_at(i) - self.t, self.c["H"] - self.t), 0.0)
        lam = self.lam[i]
        return T if lam <= 0 else (1 - np.exp(-lam * T)) / lam

    def eligible(self, extra_ok=0.0):
        """可承担角色的候选：协调能力平台、在空或在途、剩余在场时间足够。"""
        out = []
        for i in np.where((self.kind != MEM) & ((self.status == AIR) | (self.status == OUT)))[0]:
            if self.exit_at(i) - self.t > 600.0 + extra_ok:
                out.append(int(i))
        return out

    def _lsa(self, roles, cands, costfn, slots_of=None):
        slots = []
        for i in cands:
            k = (self.cap[i] - self.held(i)) if slots_of is None else slots_of(i)
            slots += [i] * max(int(k), 0)
        if not slots or not roles:
            return {}
        M = np.array([[costfn(i, j) for i in slots] for j in roles])
        r, s = linear_sum_assignment(M)
        return {roles[a]: slots[b] for a, b in zip(r, s) if M[a, b] < BIG / 2}

    # ================================================================ 强制接替规则
    def forced_cost(self, i, j, emergency):
        c = self.c; rule = c["forced"]
        if rule == "CAP":
            return (1 - self.q[i]) * 1e6 + self.dist(self.pos[i], self.cent[j])
        dur = self.dur_emerg(i, j) if emergency else sum(self.dur_planned(i, j))
        if rule == "SAR":
            return dur + 1e-3 * (1 - self.q[i])
        # TA：接管损失 + 任期感知代价（见 tenure_cost）
        cost = self.w(j) * dur * (1 - c["eta_plan"] if emergency else 0.3)
        return cost + self.tenure_cost(i, j)

    def tenure_cost(self, i, j):
        """任期感知代价 = 任期内质量损失 + 任期结束后（保守地假设由协调无人机接续）的质量损失
        + 预期后续交接代价（每次交接：重关联停顿 + 交接缺口风险 gap_risk），次数 ≈ 1 + 剩余/典型任期。
        修正记录：v2.0 用“平均质量”作接续质量，会让质量低于平均的候选偏好短任期（预验证中发现）。"""
        c = self.c; wj = self.w(j); Hrem = c["H"] - self.t; ten = self.tenure(i)
        v = (1 - self.q[i]) * wj * ten + (1 - c["q_u"]) * wj * max(Hrem - ten, 0.0)
        if ten < Hrem - 60:
            c_ho = wj * (c["v0"] + c["a_re"] * self.nmem(j) + c["gap_risk"])
            v += c_ho * (1.0 + max(Hrem - ten, 0.0) / c["T_typ"])
        return v

    def choose_successors(self, roles, emergency, exclude=()):
        cands = [i for i in self.eligible() if i not in exclude]
        return self._lsa(list(roles), cands, lambda i, j: self.forced_cost(i, j, emergency))

    # ================================================================ 初始角色
    def _initial_roles(self):
        roles = list(range(self.c["K"]))
        res = self._lsa(roles, self.eligible(), lambda i, j: (1 - self.q[i]) * 1e5 + self.dist(self.pos[i], self.cent[j]))
        for j, i in res.items():
            self.holder[j] = i; self.mode[j] = "ok"; self.sync_t[i, j] = 0.0
        for j in roles:
            if self.holder[j] < 0:
                self.mode[j] = "vacant"; self.vac_start[j] = 0.0; self.detect_at[j] = 0.0
        # 导师思路的固定备份：开场时最近的其他具备能力平台
        for j in roles:
            cand = [i for i in np.where(self.kind != MEM)[0] if i != self.holder[j]]
            self.deputy[j] = min(cand, key=lambda i: (1 - self.q[i]) * 1e5 + self.dist(self.pos[i], self.cent[j]))

    # ================================================================ 角色状态转移
    def start_takeover(self, j, i, emergency=True):
        dur = self.dur_emerg(i, j)
        D = self.stale(i, j)
        self.met["lost_bytes"] += D
        self.pend[j] = i; self.pend_done[j] = self.t + dur; self.mode[j] = "takeover"
        self.met["emerg"] += 1

    def start_switch(self, j, i, voluntary):
        prep, pause = self.dur_planned(i, j)
        self.pend[j] = i; self.mode[j] = "switch"
        self.pause_from[j] = self.t + prep; self.pend_done[j] = self.t + prep + pause
        self.met["voluntary" if voluntary else "planned"] += 1
        if voluntary:
            self.regret[j] = 0.0

    def complete(self, j):
        i = self.pend[j]
        if self.mode[j] == "takeover":
            d = self.t - self.vac_start[j]
            self.met["vacancy"] += d; self.met["vac_events"] += 1
            self.met["vac_" + self.vac_cause[j]] += d
            self.vac_log.append((self.vac_cause[j], d, 0))
        else:
            self.met["pause"] += self.pend_done[j] - self.pause_from[j]
        self.holder[j] = i; self.pend[j] = -1; self.mode[j] = "ok"; self.pause_from[j] = np.inf
        self.sync_t[i, j] = self.t
        # 新协调者重新规划：未开工的排队任务退回、重新分派（真实的“改派”扰动）
        for k in np.where((self.sec == j))[0]:
            if len(self.queue[k]) > 1:
                for (tk, _) in self.queue[k][1:]:
                    self.t_taken[tk] = False
                self.met["replans"] += len(self.queue[k]) - 1
                self.queue[k] = self.queue[k][:1]
        return True

    def holder_leaves(self, i, planned):
        """平台 i 离开（计划返航或失效）。"""
        c = self.c
        for j in np.where(self.holder == i)[0]:
            self.holder[j] = -1
            self.vac_start[j] = self.t
            self.vac_cause[j] = "fail" if not planned else "planned_gap"
            if self.mode[j] == "switch":           # 交接未完成：接替者转为接管，期间计为空缺
                self.vac_cause[j] = "interrupted" if planned else "fail"
                s = self.pend[j]
                if not planned:                    # 原协调者失联：剩余状态只能向成员轮询重建
                    self.pend_done[j] = self.t + c["d_det"] + self.dur_emerg(s, j)
                self.mode[j] = "takeover"
                self.pause_from[j] = np.inf
            else:
                self.mode[j] = "vacant"
                self.detect_at[j] = self.t + (0.0 if planned else c["d_det"])
                if planned:
                    self.met["nohandover"] += 1
        for j in np.where(self.pend == i)[0]:
            self.pend[j] = -1
            if self.mode[j] == "switch":
                self.mode[j] = "ok"; self.pause_from[j] = np.inf
            elif self.mode[j] == "takeover":
                self.mode[j] = "vacant"; self.detect_at[j] = self.t + (0.0 if planned else c["d_det"])
                self.vac_cause[j] = "succ_fail"

    # ================================================================ 平台动力学
    def step_platforms(self, ev):
        c = self.c; dt = c["dt"]
        for i in range(self.n):
            st = self.status[i]
            if st == DEAD:
                continue
            if st == GROUND:
                if self.t >= self.ready_at[i]:
                    self.status[i] = OUT; self.erem[i] = self.E[i]
                    self.pred_e[i] = self.r_pred.normal(0, self.c["pred_err"]) if self.c["pred_err"] > 0 else 0.0
                    self.target[i] = self.station(i)
                continue
            # 非计划退出（仅在空中）
            fs = self.fail_seq[i]
            while self.fail_ptr[i] < len(fs) and fs[self.fail_ptr[i]] < self.t - dt:
                self.fail_ptr[i] += 1
            if self.fail_ptr[i] < len(fs) and fs[self.fail_ptr[i]] <= self.t:
                self.fail_ptr[i] += 1
                self.kill(i); ev.append(("fail", i)); continue
            self.erem[i] -= dt
            if st == AIR and self.erem[i] - self.ttb(i) - c["reserve"] <= 0:
                self.status[i] = RTB; self.target[i] = self.home[i]
                self.release_queue(i)
                if self.kind[i] != MEM:
                    self.holder_leaves(i, planned=True); ev.append(("exit", i))
            if self.status[i] in (AIR, OUT) and self.kind[i] != MEM:
                self.target[i] = self.station(i)
            # 移动
            d = self.target[i] - self.pos[i]; L = np.hypot(*d); stp = self.speed[i] * dt
            self.pos[i] = self.target[i].copy() if L <= stp else self.pos[i] + d / L * stp
            if self.status[i] == RTB and L <= stp:
                self.status[i] = GROUND; self.ready_at[i] = self.t + self.turn[i]
            elif self.status[i] == OUT and np.hypot(*(self.target[i] - self.pos[i])) < 1.0:
                self.status[i] = AIR
                if self.kind[i] != MEM:
                    ev.append(("join", i))

    def station(self, i):
        if self.kind[i] == MEM:
            return self.home[i]
        js = np.where((self.holder == i) | (self.pend == i))[0]
        return self.cent[js].mean(0) if len(js) else self.center

    def kill(self, i):
        self.status[i] = DEAD
        self.release_queue(i)
        if self.kind[i] != MEM:
            self.holder_leaves(i, planned=False)

    def release_queue(self, i):
        for (tk, _) in self.queue[i]:
            self.t_taken[tk] = False
        self.queue[i] = []

    # ================================================================ 成员执行与分派
    def coordinating(self, j):
        if self.mode[j] == "ok":
            return self.holder[j]
        if self.mode[j] == "switch" and self.t < self.pause_from[j]:
            return self.holder[j]
        return -2 if self.c["oracle"] in ("cont", "both") else -1

    def allocate(self):
        c = self.c
        rel = (self.t_rel <= self.t) & ~self.t_done & ~self.t_taken
        for j in range(c["K"]):
            h = self.coordinating(j)
            if h == -1:
                continue
            avail = np.where(rel & (self.t_sec == j))[0]
            for k in np.where((self.sec == j) & (self.status == AIR))[0]:
                while len(self.queue[k]) < c["queue"] and len(avail):
                    p = self.t_xy[self.queue[k][-1][0]] if self.queue[k] else self.pos[k]
                    tt = np.hypot(*(self.t_xy[avail] - p).T) / self.speed[k] + self.t_work[avail] - self.t_prog[avail]
                    val = self.t_val[avail] * np.exp(-(self.t - self.t_rel[avail]) / c["tau_v"])
                    b = int(np.argmax(val / tt))
                    qa = self.q[h] if h >= 0 else c["q_u"]
                    if h >= 0 and self.mode[j] == "switch" and (self.kind[h] == MAN or self.kind[self.pend[j]] == MAN):
                        qa *= c["eta_sw"]
                    if c["oracle"] in ("qual", "both"):
                        qa = 1.0
                    tk = int(avail[b]); self.queue[k].append((tk, qa)); self.t_taken[tk] = True
                    avail = np.delete(avail, b)

    def step_members(self):
        c = self.c; dt = c["dt"]
        held_sec = set(j for j in range(c["K"]) if self.coordinating(j) == -1) if c["hold"] else set()
        for k in np.where((self.kind == MEM) & (self.status == AIR))[0]:
            if self.sec[k] in held_sec:
                self.target[k] = self.pos[k]; continue
            if not self.queue[k]:
                self.target[k] = self.home[k] if np.hypot(*(self.pos[k] - self.home[k])) > 3000 else self.pos[k]
                continue
            tk, qa = self.queue[k][0]
            self.target[k] = self.t_xy[tk]
            if np.hypot(*(self.pos[k] - self.t_xy[tk])) < 1.0:
                self.t_prog[tk] += qa * dt
                if self.t_prog[tk] >= self.t_work[tk]:
                    self.t_done[tk] = True
                    self.queue[k].pop(0)
                    if c["relay"]:
                        self.undelivered[self.sec[k]].append(tk)
                    else:
                        self.got += self.t_val[tk] * np.exp(-(self.t - self.t_rel[tk]) / c["tau_v"])
        if c["relay"]:
            for j in range(c["K"]):
                if self.undelivered[j] and self.coordinating(j) != -1:
                    for tk in self.undelivered[j]:
                        self.got += self.t_val[tk] * np.exp(-(self.t - self.t_rel[tk]) / c["tau_v"])
                    self.undelivered[j] = []

    # ================================================================ 状态同步（就绪度）
    def update_standby(self):
        c = self.c; K = c["K"]
        sb = -np.ones(K, int)
        if c["sync"] == "RRA":
            for j in range(K):
                if self.mode[j] in ("ok", "switch") and self.holder[j] >= 0:
                    r = self.choose_successors([j], emergency=True, exclude=(self.holder[j],))
                    sb[j] = r.get(j, -1)
        elif c["sync"] == "AOI":
            # 相关失效感知：同一协调者承担的全部职能，必须同时有互不冲突的接替者
            for v in set(self.holder[self.holder >= 0].tolist()):
                roles = [j for j in range(K) if self.holder[j] == v and self.mode[j] in ("ok", "switch")]
                if roles:
                    r = self.choose_successors(roles, emergency=True, exclude=(v,))
                    for j in roles:
                        sb[j] = r.get(j, -1)
        self.standby = sb

    def replicate(self):
        c = self.c; K = c["K"]; mode = c["sync"]
        if mode == "NONE":
            return
        if mode == "IDEAL":
            ok = (self.kind != MEM) & (self.status != DEAD)
            for j in range(K):
                if self.mode[j] in ("ok", "switch"):
                    self.sync_t[ok, j] = self.t
            return
        budget = c["B_sync"] * c["dt"]
        tgt = self.deputy if mode == "RRF" else self.standby
        while budget > 1.0:
            best, bj = -1.0, -1
            for j in range(K):
                s = tgt[j]
                if self.mode[j] not in ("ok", "switch") or s < 0 or self.status[s] not in (AIR, OUT) or s == self.holder[j]:
                    continue
                D = self.stale(s, j)
                if D <= 1.0:
                    continue
                if mode in ("RRF", "RRA"):
                    score = self.t - self.last_rr[j] + 1e-9 * D
                else:
                    v = self.holder[j]
                    haz = self.lam[v] + 1.0 / max(self.exit_at(v) - self.t, 60.0)
                    # 位置瓶颈时信息再新也无用：仅当信息时间是瓶颈（或接替者为有人机）才给全权重
                    info = c["a_poll"] * self.nmem(j) + D / c["B_poll"]
                    gain = 1.0 if (info > self.move_time(s, j) or self.kind[s] == MAN) else 0.1
                    score = haz * self.w(j) * gain * D
                if score > best:
                    best, bj = score, j
            if bj < 0:
                break
            s = tgt[bj]; D = self.stale(s, bj); x = min(D, budget)
            self.set_stale(s, bj, D - x); budget -= x
            self.met["sync_bytes"] += x; self.last_rr[bj] = self.t

    # ================================================================ 自愿重构策略
    def switch_cost(self, i, j):
        prep, pause = self.dur_planned(i, j)
        return self.w(j) * (pause + 0.1 * prep) + 0.5 * self.w(j) * self.c["v0"] + self.c["kappa"]

    def reoptimize(self, kind):
        c = self.c; pol = c["policy"]; K = c["K"]
        roles = [j for j in range(K) if self.mode[j] == "ok"]
        if not roles or pol == "LR":
            return
        cur = {j: int(self.holder[j]) for j in roles}
        Hrem = c["H"] - self.t
        for j in roles:
            self.holder[j] = -1                      # 暂时释放，以便全局重算
        cands = sorted(set(self.eligible()) | set(cur.values()))
        cands = [i for i in cands if self.status[i] in (AIR, OUT)]
        if pol in ("GR", "GRH"):
            eps = c["eps"] if pol == "GRH" else 0.0
            f = lambda i, j: ((1 - self.q[i]) + (eps if i != cur[j] else 0.0)) * self.w(j) * Hrem \
                + 1e-3 * self.dist(self.pos[i], self.cent[j]) - (1e-3 if i == cur[j] else 0.0)
        elif pol == "GRT":                           # 消融：任期感知但不计切换代价
            f = lambda i, j: self.tenure_cost(i, j) - (1e-3 if i == cur[j] else 0.0)
        elif pol in ("BRC", "PER"):
            f = lambda i, j: (1 - self.q[i]) * self.w(j) * Hrem * 0.3 + (self.switch_cost(i, j) if i != cur[j] else 0.0) \
                - (1e-3 if i == cur[j] else 0.0)
        elif pol == "BRT":
            f = lambda i, j: self.tenure_cost(i, j) + (self.switch_cost(i, j) if i != cur[j] else 0.0) \
                - (1e-3 if i == cur[j] else 0.0)
        else:
            raise ValueError(pol)
        res = self._lsa(roles, cands, f)
        for j in roles:
            self.holder[j] = cur[j]
        for j in roles:
            i = res.get(j, cur[j])
            if i != cur[j] and self.held(i) < self.cap[i]:
                self.start_switch(j, i, voluntary=True)

    def ski_rental(self):
        """BRS：对每个职能累计“最佳可用替代者”的质量遗憾，达到切换代价即切换。"""
        c = self.c
        cands = self.eligible()
        for j in range(c["K"]):
            if self.mode[j] != "ok":
                continue
            u = self.holder[j]
            alts = [i for i in cands if i != u and self.held(i) < self.cap[i]]
            if not alts:
                self.regret[j] = 0.0; continue
            b = max(alts, key=lambda i: (self.q[i], -self.dist(self.pos[i], self.cent[j])))
            gap = self.q[b] - self.q[u]
            if gap <= 0:
                self.regret[j] = 0.0; continue
            self.regret[j] += gap * self.w(j) * c["check_period"]
            if self.regret[j] >= self.switch_cost(b, j):
                self.start_switch(j, b, voluntary=True)

    # ================================================================ 计划交接与空缺处理
    def planned_handovers(self):
        c = self.c
        for j in range(c["K"]):
            if self.mode[j] != "ok":
                continue
            u = self.holder[j]
            left = self.exit_at(u) - self.t
            if left > 3600:
                continue
            r = self.choose_successors([j], emergency=False, exclude=(u,))
            if j not in r:
                continue
            i = r[j]
            prep, pause = self.dur_planned(i, j)
            if left <= prep + pause + 120.0:
                self.start_switch(j, i, voluntary=False)

    def relief_planner(self):
        """预测“计划退出时无人可接”的缺口，并让注定无法覆盖该缺口的空闲协调无人机提前换电。"""
        c = self.c
        free_air = [k for k in np.where((self.kind == CU) & (self.status == AIR))[0] if self.held(k) == 0]
        exits = sorted([(self.exit_at(self.holder[j]), j) for j in range(c["K"])
                        if self.mode[j] == "ok" and self.holder[j] >= 0])
        claimed = set()
        for X, j in exits:
            if X - self.t > 3 * 3600:
                break
            # 已有可用供给：X 时刻在场、之后还能撑 30 min、容量空闲
            sup = None
            for k in np.where((self.kind != MEM) & (self.status != DEAD))[0]:
                if k in claimed or k == self.holder[j] or self.held(k) >= self.cap[k]:
                    continue
                if self.status[k] in (AIR, OUT):
                    ok = self.exit_at(k) > X + 1800
                else:                                   # RTB/GROUND：预计回场时刻
                    back = (self.ready_at[k] if self.status[k] == GROUND else self.t + self.ttb(k) + self.turn[k]) \
                        + self.dist(self.home[k], self.cent[j]) / self.speed[k]
                    ok = back < X - 300
                if ok:
                    sup = k; break
            if sup is not None:
                claimed.add(sup); continue
            # 预测缺口：找一架空闲在空、但自身撑不过 X+30min 的协调无人机，若现在换电能赶回则提前换电
            best = None
            for k in free_air:
                if k in claimed or self.exit_at(k) > X + 1800:
                    continue
                back = self.t + self.ttb(k) + self.turn[k] + self.dist(self.home[k], self.cent[j]) / self.speed[k]
                if back < X - 300 and (best is None or back < best[0]):
                    best = (back, k)
            if best is not None:
                k = best[1]
                self.status[k] = RTB; self.target[k] = self.home[k]; claimed.add(k)
                self.met["early_swaps"] += 1

    def fill_vacancies(self):
        need = [j for j in range(self.c["K"]) if self.mode[j] == "vacant" and self.detect_at[j] <= self.t]
        if not need:
            return
        res = self.choose_successors(need, emergency=True)
        for j, i in res.items():
            self.start_takeover(j, i)

    # ================================================================ 主循环
    def run(self):
        c = self.c
        K = c["K"]; dt = c["dt"]
        self.got = 0.0
        self.undelivered = [[] for _ in range(K)]
        nsteps = int(c["H"] / dt)
        next_alloc = 0.0; next_check = 0.0; next_period = c["period"]; next_sb = 0.0
        self.update_standby()
        for s in range(nsteps):
            self.t = t = s * dt
            ev = []
            self.step_platforms(ev)
            # 接管/交接完成
            for j in range(K):
                if self.mode[j] in ("takeover", "switch") and self.pend_done[j] <= t and self.pend[j] >= 0:
                    self.complete(j); ev.append(("done", j))
            self.fill_vacancies()
            if t >= next_alloc:
                if c["planned_ho"]:
                    self.planned_handovers()
                self.allocate(); next_alloc = t + c["alloc_period"]
            # 就绪度：备份布置与同步
            if c["relief"] and int(t) % 60 == 0:
                self.relief_planner()
            if c["sync"] in ("RRA", "AOI") and (t >= next_sb or ev):
                self.update_standby(); next_sb = t + 60.0
            self.replicate()
            # 自愿重构
            pol = c["policy"]
            role_ev = [e for e in ev if e[0] in ("join", "exit", "fail", "done")]
            if pol in ("GR", "GRH", "GRT", "BRC", "BRT") and role_ev:
                self.reoptimize("event")
            if pol == "BRT" and t >= next_check:
                self.reoptimize("check")
            if pol == "PER" and t >= next_period:
                self.reoptimize("period"); next_period = t + c["period"]
            if pol == "BRS" and t >= next_check:
                self.ski_rental()
            if t >= next_check:
                next_check = t + c["check_period"]
            self.step_members()
        self.t = c["H"]
        for j in range(K):
            if self.mode[j] in ("vacant", "takeover"):
                self.met["vacancy"] += c["H"] - self.vac_start[j]
                self.vac_log.append((self.vac_cause[j], c["H"] - self.vac_start[j], 1))   # 1 = 截尾
                self.met["vac_" + self.vac_cause[j]] += c["H"] - self.vac_start[j]
        m = dict(self.met)
        m["value"] = self.got / self.t_val.sum()
        m["done_frac"] = float(self.t_done.mean())
        m["switches"] = m["voluntary"] + m["planned"] + m["emerg"]
        return m
