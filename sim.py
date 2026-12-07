"""
有人/无人机协同中“协调职能（角色）接续”小规模仿真（预实验用，非最终模型）。

场景：Solomon VRPTW 算例的客户点 -> 区域巡检任务（位置、时间窗、价值）；
任务按 k-means 分成 K 个编队区域，每个编队 4 架无人机执行任务，
每个编队需要一个“协调职能”（进度汇聚/监控），可由有人机（容量 2、质量 1.0）
或具备协调能力的无人机（容量 1、质量 0.75）承担。

协调者维护一份随时间增长的“协调状态日志”（进度确认、待办、协同承诺）。
其他平台可以持有副本（通过有限的同步时隙更新）。协调者退出后：
  检测时延 + max(机动入网时间, 状态获取时间) + 成员重关联 + 核验 = 职能空缺时长；
  副本之后缺失的条目需向成员逐个轮询重建（慢），其中“仅协调者持有”的协同承诺会丢失。
空缺期间编队效率降为 eta_vac。

三组实验：
  A. 职能接续：CAP(能力优先) / FIX(固定备份) / SAR(状态感知接续, 即导师第5章思路) /
     SRP(主动接替就绪：风险加权同步 + 相关失效感知的备份布置, 候选创新) / IDEAL(副本永远最新, 参照下界)
  B. 重构代价：LR(只修补空缺) / GR(每次事件全局重算) / BR(计入切换代价的有界重构, 候选创新)
  C. 故障预告：NONE(不用预警) / TRUST(完全信任预警, 提前切换) / ROBUST(预警只用于预热备份, 候选创新)
"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from pathlib import Path

DATA = Path(__file__).parent / "data" / "solomon" / "raw" / "In"
BIG = 1e6


def load_solomon(name):
    rows = []
    started = False
    for line in (DATA / f"{name}.txt").read_text().splitlines():
        parts = line.split()
        if len(parts) == 7 and all(p.replace('.', '', 1).isdigit() for p in parts):
            rows.append([float(p) for p in parts])
            started = True
        elif started and not parts:
            continue
    a = np.array(rows)
    depot, cust = a[0], a[1:]
    return dict(xy=cust[:, 1:3], demand=cust[:, 3], ready=cust[:, 4], due=cust[:, 5],
                service=cust[:, 6], horizon=depot[5])


DEFAULT = dict(
    T=600, K=6, m_per_group=4, n_manned=2, n_spare=2,
    d_det=4.0, v0=2.0, a_re=0.5, a_poll=1.0, bw_r=1.5, bw_x=30.0, R=20.0,
    speed_m=4.0, speed_u=2.0, r_entry=0.4, rho=0.25, eta_vac=0.35, eta_sw=0.8,
    q_m=1.0, q_u=0.75, lam_m=0.0012, lam_u=0.0006, load=1.8, gamma=0.3,
    b=0.1,                       # 同步时隙 / 单位时间（全系统）
    method="SAR",                # CAP FIX SAR SRP IDEAL
    switch_policy="none",        # none global bounded (实验B)
    events_B=False,              # 实验B：新平台加入 + 能力降级
    pred_policy="none",          # none trust robust (实验C)
    pred_frac=0.0, pred_W=40.0, pred_sigma=0.0, fa_rate=0.0,
    standby_period=25, degrade_p=0.5, n_join=1,
)


def kmeans(X, K, rng, iters=30):
    C = X[rng.choice(len(X), K, replace=False)]
    for _ in range(iters):
        lab = np.argmin(((X[:, None] - C[None]) ** 2).sum(-1), 1)
        for k in range(K):
            if (lab == k).any():
                C[k] = X[lab == k].mean(0)
    return lab, C


class Sim:
    def __init__(self, inst, seed, **kw):
        c = dict(DEFAULT); c.update(kw); self.c = c
        rng = np.random.default_rng(seed)           # 场景与事件的公共随机数（各方法相同）
        T, K, m = c["T"], c["K"], c["m_per_group"]
        # ---------- 任务 ----------
        sc = T / inst["horizon"]
        lab, cent = kmeans(inst["xy"].copy(), K, rng)
        self.cent = cent
        self.t_group = lab
        self.t_ready = inst["ready"] * sc
        self.t_due = inst["due"] * sc
        self.t_val = inst["demand"]
        n_uav_members = K * m
        raw = inst["service"] * sc
        win = np.minimum(self.t_due - self.t_ready, T)
        # 服务量标定：总工作量 = load * 成员总产能 * 平均窗口覆盖率
        target = c["load"] * n_uav_members * T * np.clip(win.mean() / T, 0.05, 1.0)
        self.t_rem = raw / raw.sum() * target
        self.t_done = np.zeros(len(raw), bool)
        # ---------- 平台 ----------
        kinds, pos, cap, q, capable, grp, rate, speed = [], [], [], [], [], [], [], []
        for j in range(K):
            for k in range(m):
                kinds.append(1); pos.append(cent[j] + rng.normal(0, 5, 2)); grp.append(j)
                cap.append(1 if k == 0 else 0); capable.append(k == 0); q.append(c["q_u"]); rate.append(1.0)
                speed.append(c["speed_u"])
        for _ in range(c["n_spare"]):
            kinds.append(1); pos.append(rng.uniform(25, 75, 2)); grp.append(-1); cap.append(1)
            capable.append(True); q.append(c["q_u"]); rate.append(0.0); speed.append(c["speed_u"])
        for _ in range(c["n_manned"]):
            kinds.append(0); pos.append(rng.uniform(20, 80, 2)); grp.append(-1); cap.append(2)
            capable.append(True); q.append(c["q_m"]); rate.append(0.0); speed.append(c["speed_m"])
        n_extra = c["n_join"] if c["events_B"] else 0            # 实验B：后续加入的一架有人机
        for _ in range(n_extra):
            kinds.append(0); pos.append(rng.uniform(20, 80, 2)); grp.append(-1); cap.append(2)
            capable.append(True); q.append(c["q_m"]); rate.append(0.0); speed.append(c["speed_m"])
        self.n = n = len(kinds)
        self.kind = np.array(kinds); self.pos = np.array(pos); self.cap = np.array(cap)
        self.q = np.array(q, float); self.capable = np.array(capable); self.grp = np.array(grp)
        self.rate = np.array(rate); self.speed = np.array(speed)
        self.alive = np.ones(n, bool)
        lam = np.where(self.kind == 0, c["lam_m"], c["lam_u"])
        self.exit_t = rng.exponential(1.0 / lam)
        self.join_t = np.zeros(n)
        for jj in range(n - n_extra, n):
            self.join_t[jj] = rng.uniform(150, 300) if n_extra == 1 else rng.uniform(80, 450)
            self.alive[jj] = False
            self.exit_t[jj] = self.join_t[jj] + rng.exponential(1.0 / c["lam_m"])
        self.degrade_t = np.full(n, np.inf)
        if c["events_B"]:
            for i in np.where(self.capable)[0]:
                if rng.random() < c["degrade_p"]:
                    self.degrade_t[i] = rng.uniform(50, 500)
        # 故障预警（实验C）：真实预警 + 误报
        self.warn = []    # (warn_time, platform, predicted_exit, is_true)
        u1 = rng.random(n); noise = rng.normal(0, 1, n)
        for i in range(n):
            if self.exit_t[i] < T and u1[i] < c["pred_frac"]:
                # 预警提前量不确定：tw = 退出时刻 - W + sigma*噪声；tw 晚于退出则预警无用
                tw = max(0.0, self.exit_t[i] - c["pred_W"] + c["pred_sigma"] * noise[i])
                if tw < self.exit_t[i]:
                    self.warn.append((tw, i, tw + c["pred_W"], True))
        nfa = rng.poisson(c["fa_rate"] * T, n)
        for i in range(n):
            for _ in range(nfa[i]):
                w = rng.uniform(0, T - c["pred_W"])
                if w + c["pred_W"] < self.exit_t[i]:
                    self.warn.append((w, i, w + c["pred_W"], False))
        self.warn.sort()
        # ---------- 角色/状态 ----------
        self.L = np.zeros(K)                       # 协调状态日志长度
        self.h = np.zeros((n, K))                  # 副本已同步到的位置
        self.holder = -np.ones(K, int)
        self.mode = np.array(["ok"] * K, dtype=object)   # ok / vacant / takeover / switch
        self.vac_start = np.zeros(K); self.L_fail = np.zeros(K); self.detect_at = np.zeros(K)
        self.pend = -np.ones(K, int); self.pend_done = np.zeros(K); self.pend_lost = np.zeros(K)
        self.suspect_until = np.full(n, -1.0)
        self.risk_boost = np.ones(n)
        self.credit = 0.0
        self.m = dict(vacancy=0.0, events=0, lost=0.0, switches=0, sync=0, sw_time=0.0,
                      vac_list=[], fa_switch=0)
        self._initial_assignment()
        self.dep = self._fixed_deputies()
        self.standby = self.dep.copy()
        self.rng = rng

    # ----------------------------------------------------------------- utils
    def members(self, j):
        return np.where((self.grp == j) & self.alive)[0]

    def held(self, i):
        return int((self.holder == i).sum() + (self.pend == i).sum())

    def remcap(self, i):
        return self.cap[i] - self.held(i)

    def dist(self, i, j):
        return float(np.linalg.norm(self.pos[i] - self.cent[j]))

    def eligible(self, t):
        return [i for i in range(self.n) if self.alive[i] and self.capable[i]
                and self.suspect_until[i] < t]

    def move_time(self, i, j):
        return max(0.0, self.dist(i, j) - self.c["R"]) / self.speed[i]

    def state_time(self, i, j, Lf, excl=-1):
        """返回 (取得状态所需时间, 使用到的副本位置)。"""
        c = self.c
        nm = len(self.members(j))
        def recon(M):
            return 0.0 if M <= 1e-9 else c["a_poll"] * nm + M / c["bw_r"]
        best_t, best_h = recon(Lf - self.h[i, j]), self.h[i, j]
        for k in np.where(self.alive & (self.h[:, j] > self.h[i, j]))[0]:
            if k == i or k == excl:
                continue
            hk = min(self.h[k, j], Lf)
            tk = 0.5 + np.linalg.norm(self.pos[i] - self.pos[k]) / 40 + (hk - self.h[i, j]) / c["bw_x"] + recon(Lf - hk)
            if tk < best_t:
                best_t, best_h = tk, hk
        return best_t, best_h

    def takeover(self, i, j, Lf):
        st, hu = self.state_time(i, j, Lf)
        dur = self.c["v0"] + self.c["a_re"] * len(self.members(j)) + max(self.move_time(i, j), st)
        return dur, hu

    def qual_cost(self, i, t):
        return (1 - self.q[i]) * max(self.c["T"] - t, 0) * self.c["gamma"]

    def _assign(self, roles, cands, costfn):
        """带容量的联合指派：候选按剩余容量复制成多个槽位。"""
        slots = []
        for i in cands:
            slots += [i] * max(self.remcap(i), 0)
        if not slots or not roles:
            return {}
        M = np.array([[costfn(i, j) for i in slots] for j in roles])
        r, s = linear_sum_assignment(M)
        return {roles[a]: slots[b] for a, b in zip(r, s) if M[a, b] < BIG / 2}

    def _initial_assignment(self):
        roles = list(range(self.c["K"]))
        cands = [i for i in self.eligible(0)]
        res = self._assign(roles, cands, lambda i, j: self.qual_cost(i, 0) + self.dist(i, j))
        for j, i in res.items():
            self.holder[j] = i
        self.h[self.holder[self.holder >= 0], np.where(self.holder >= 0)[0]] = 0

    def _fixed_deputies(self):
        dep = -np.ones(self.c["K"], int)
        for j in range(self.c["K"]):
            best, bc = -1, BIG
            for i in self.eligible(0):
                if i == self.holder[j]:
                    continue
                cc = (1 - self.q[i]) * 1000 + self.dist(i, j)
                if cc < bc:
                    best, bc = i, cc
            dep[j] = best
        return dep

    # ------------------------------------------------------------- standby (SRP)
    def hazard(self, i):
        lam = self.c["lam_m"] if self.kind[i] == 0 else self.c["lam_u"]
        return lam * self.risk_boost[i]

    def update_standby(self, t):
        """相关失效感知的备份布置：对每个协调者 v，它承担的所有职能需同时有不冲突的接替者。"""
        K = self.c["K"]
        sb = -np.ones(K, int)
        if self.c["method"] == "SAR_AD":      # 消融基线：备份失效后按能力重选，不考虑容量/相关失效
            for j in range(K):
                if self.mode[j] != "ok":
                    continue
                cands = [i for i in self.eligible(t) if i != self.holder[j]]
                if cands:
                    sb[j] = min(cands, key=lambda i: (1 - self.q[i]) * 1000 + self.dist(i, j))
            self.standby = sb
            return
        for v in set(self.holder[self.holder >= 0].tolist()):
            roles = [j for j in range(K) if self.holder[j] == v and self.mode[j] == "ok"]
            cands = [i for i in self.eligible(t) if i != v]
            if not roles:
                continue
            def cost(i, j):
                fresh = self.c["v0"] + self.c["a_re"] * len(self.members(j)) + self.move_time(i, j)
                return (1 - self.c["eta_vac"]) * fresh + self.qual_cost(i, t) + 2000 * self.hazard(i)
            res = self._assign(roles, cands, cost)
            for j in roles:
                if j in res:
                    sb[j] = res[j]
                else:
                    bi = min(cands, key=lambda i: cost(i, j)) if cands else -1
                    sb[j] = bi
        self.standby = sb

    # ------------------------------------------------------------- replication
    def replicate(self, t):
        c = self.c
        K = c["K"]
        if c["method"] == "CAP":
            return
        if c["method"] == "IDEAL":
            for j in range(K):
                if self.mode[j] == "ok":
                    self.h[self.alive & self.capable, j] = self.L[j]
            return
        self.credit += c["b"]
        while self.credit >= 1.0:
            self.credit -= 1.0
            best, bj = -1.0, -1
            for j in range(K):
                if self.mode[j] != "ok":
                    continue
                s = self.dep[j] if c["method"] in ("FIX", "SAR") else self.standby[j]  # SRP/SRP_RR 用自适应备份
                if s < 0 or not self.alive[s]:
                    continue
                stale = self.L[j] - self.h[s, j]
                if c["method"] in ("FIX", "SAR", "SRP_RR", "SAR_AD"):
                    score = t - getattr(self, "_last_sync", np.zeros(K))[j] + 1e-6 * stale  # 轮询
                else:
                    v = self.holder[j]
                    score = self.hazard(v) * (len(self.members(j)) + 1) * stale   # 风险加权
                if score > best:
                    best, bj = score, j
            if bj < 0:
                break
            s = self.dep[bj] if c["method"] in ("FIX", "SAR") else self.standby[bj]
            self.h[s, bj] = self.L[bj]
            if not hasattr(self, "_last_sync"):
                self._last_sync = np.zeros(K)
            self._last_sync[bj] = t
            self.m["sync"] += 1

    # ------------------------------------------------------------- succession
    def decide(self, t, roles):
        c = self.c
        meth = c["method"]
        cands = self.eligible(t)
        chosen = {}
        if meth == "FIX":
            for j in roles:
                d = self.dep[j]
                if d >= 0 and self.alive[d] and self.remcap(d) - sum(1 for v in chosen.values() if v == d) > 0 \
                        and self.suspect_until[d] < t:
                    chosen[j] = d
        rest = [j for j in roles if j not in chosen]
        if rest:
            # 暂时占用已选槽位
            for j, i in chosen.items():
                self.pend[j] = i
            if meth in ("CAP", "FIX"):
                costfn = lambda i, j: (1 - self.q[i]) * 1000 + self.dist(i, j)
            else:
                costfn = lambda i, j: (1 - c["eta_vac"]) * self.takeover(i, j, self.L_fail[j])[0] + self.qual_cost(i, t)
            chosen.update(self._assign(rest, cands, costfn))
            for j in chosen:
                self.pend[j] = -1
        for j, i in chosen.items():
            dur, hu = self.takeover(i, j, self.L_fail[j])
            self.pend[j] = i
            self.pend_done[j] = t + dur
            self.pend_lost[j] = c["rho"] * max(self.L_fail[j] - hu, 0)
            self.mode[j] = "takeover"

    def fail_platform(self, i, t):
        self.alive[i] = False
        for j in np.where(self.holder == i)[0]:
            if self.mode[j] == "switch":       # 交接中的旧协调者退出：转为由已选接替者紧急接管
                self.holder[j] = -1
                self.mode[j] = "takeover"
                self.vac_start[j] = t
                self.L_fail[j] = self.L[j]
                dur, hu = self.takeover(self.pend[j], j, self.L[j])
                self.pend_done[j] = t + dur
                self.pend_lost[j] = self.c["rho"] * max(self.L[j] - hu, 0)
                self.m["events"] += 1
                continue
            self.holder[j] = -1
            self.mode[j] = "vacant"
            self.vac_start[j] = t
            self.L_fail[j] = self.L[j]
            self.detect_at[j] = t + self.c["d_det"]
            self.m["events"] += 1
        for j in np.where(self.pend == i)[0]:   # 接替者在接管途中退出
            self.pend[j] = -1
            if self.mode[j] == "takeover":
                self.mode[j] = "vacant"
                self.detect_at[j] = t + self.c["d_det"]
            elif self.mode[j] == "switch":       # 计划交接对象退出：旧协调者继续
                self.mode[j] = "ok"

    # ------------------------------------------------------------- voluntary switch (B / C)
    def switch_cost(self, i, j):
        st, _ = self.state_time(i, j, self.L[j])
        st = min(st, (self.L[j] - self.h[i, j]) / self.c["bw_x"] + 1.0)   # 旧协调者在线，可直接传
        return self.c["v0"] + self.c["a_re"] * len(self.members(j)) + max(self.move_time(i, j), st)

    def start_switch(self, j, i, t):
        dur = self.switch_cost(i, j)
        self.pend[j] = i
        self.pend_done[j] = t + dur
        self.pend_lost[j] = 0.0
        self.mode[j] = "switch"
        self.m["switches"] += 1
        self.m["sw_time"] += dur

    def reoptimize(self, t, bounded):
        K = self.c["K"]
        roles = [j for j in range(K) if self.mode[j] == "ok"]
        if not roles:
            return
        cur = {j: self.holder[j] for j in roles}
        for j in roles:                         # 释放当前占用，以便全局重算
            self.holder[j] = -1
        cands = self.eligible(t)
        def cost(i, j):
            base = self.qual_cost(i, t) + self.dist(i, j) * 0.05
            if i != cur[j] and bounded:
                base += (1 - self.c["eta_sw"]) * self.switch_cost(i, j) + 0.5 * self.c["v0"]
            return base - (1e-3 if i == cur[j] else 0)
        res = self._assign(roles, cands, cost)
        for j in roles:
            self.holder[j] = cur[j]
        for j in roles:
            i = res.get(j, cur[j])
            if i != cur[j]:
                self.start_switch(j, i, t)

    # ------------------------------------------------------------- main loop
    def run(self):
        c = self.c
        T, K = c["T"], c["K"]
        meth = c["method"]
        widx = 0
        total_val = self.t_val.sum()
        got = 0.0
        next_sb = 0
        for t in range(T):
            ev = False
            # 加入 / 降级事件
            for i in np.where((self.join_t > 0) & (self.join_t <= t) & (self.join_t > t - 1))[0]:
                self.alive[i] = True; ev = True
            for i in np.where((self.degrade_t <= t) & (self.degrade_t > t - 1))[0]:
                self.q[i] *= 0.55; ev = True
            # 预警
            while widx < len(self.warn) and self.warn[widx][0] <= t:
                wt, v, pt, true = self.warn[widx]; widx += 1
                if not self.alive[v]:
                    continue
                pol = c["pred_policy"]
                if pol == "none":
                    continue
                self.suspect_until[v] = pt + 10
                roles_v = [j for j in range(K) if self.holder[j] == v and self.mode[j] == "ok"]
                if pol == "trust" and roles_v:
                    for j in roles_v:
                        cands = [i for i in self.eligible(t) if i != v]
                        if not cands:
                            continue
                        i = min(cands, key=lambda i: (1 - c["eta_sw"]) * self.switch_cost(i, j)
                                + self.qual_cost(i, t) + (BIG if self.remcap(i) <= 0 else 0))
                        if self.remcap(i) > 0:
                            self.start_switch(j, i, t)
                            if not true:
                                self.m["fa_switch"] += 1
                elif pol == "robust":
                    self.risk_boost[v] = 50.0
                    next_sb = t                    # 立即重排备份并预热
            # 退出事件
            for i in np.where(self.alive & (self.exit_t <= t))[0]:
                self.fail_platform(i, t); ev = True
            # 预警过期
            self.risk_boost[(self.suspect_until < t)] = 1.0
            # 空缺决策
            need = [j for j in range(K) if self.mode[j] == "vacant" and self.detect_at[j] <= t]
            if need:
                self.decide(t, need)
            # 接管/交接完成
            for j in range(K):
                if self.mode[j] in ("takeover", "switch") and self.pend_done[j] <= t:
                    i = self.pend[j]
                    if self.mode[j] == "takeover":
                        dur = t - self.vac_start[j]
                        self.m["vacancy"] += dur; self.m["vac_list"].append(dur)
                        self.m["lost"] += self.pend_lost[j]
                    self.holder[j] = i; self.pend[j] = -1; self.mode[j] = "ok"
                    self.h[i, j] = self.L[j]
                    ev = True
            # 备份布置与同步
            if meth in ("SRP", "SRP_RR", "SAR_AD") and (t >= next_sb or ev):
                self.update_standby(t); next_sb = t + c["standby_period"]
            self.replicate(t)
            # 主动重构（实验B）
            if c["switch_policy"] != "none" and ev:
                self.reoptimize(t, bounded=(c["switch_policy"] == "bounded"))
            # 状态增长
            for j in range(K):
                self.L[j] += c["r_entry"] * len(self.members(j))
                if self.mode[j] in ("ok", "switch") and self.holder[j] >= 0:
                    self.h[self.holder[j], j] = self.L[j]
            # 任务执行
            for j in range(K):
                mem = self.members(j)
                if len(mem) == 0:
                    continue
                if self.mode[j] == "ok":
                    eff = self.q[self.holder[j]]
                elif self.mode[j] == "switch":
                    eff = c["eta_sw"] * self.q[self.holder[j]]
                else:
                    eff = c["eta_vac"]
                capa = sum(self.rate[i] * (0.5 if i in self.holder or i in self.pend else 1.0) for i in mem) * eff
                idx = np.where((self.t_group == j) & ~self.t_done & (self.t_ready <= t) & (self.t_due >= t))[0]
                for k in idx[np.argsort(self.t_due[idx])]:
                    if capa <= 0:
                        break
                    use = min(capa, self.t_rem[k]); self.t_rem[k] -= use; capa -= use
                    if self.t_rem[k] <= 1e-9:
                        self.t_done[k] = True; got += self.t_val[k]
        # 截尾：仍空缺的职能
        for j in range(K):
            if self.mode[j] in ("vacant", "takeover"):
                d = T - self.vac_start[j]
                self.m["vacancy"] += d; self.m["vac_list"].append(d)
        vl = self.m["vac_list"]
        return dict(task_value=got / total_val, vacancy=self.m["vacancy"], events=self.m["events"],
                    mean_vac=float(np.mean(vl)) if vl else 0.0, lost=self.m["lost"],
                    switches=self.m["switches"], sw_time=self.m["sw_time"], sync=self.m["sync"],
                    fa_switch=self.m["fa_switch"])
