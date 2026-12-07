"""
理论核对：单职能“持有者选择”抽象模型 + 离线最优（动态规划，精确）。

模型（离散时间，1 分钟/步，地平线 H）：
  平台 i 在若干在场窗口内可用（续航轮换）；随机失效会在窗口内把平台永久截断（在线策略事先不知道）。
  持有者为 i 时每分钟收益 q_i；空缺时收益 0。
  原持有者在线时的计划/自愿切换：一次性损失 dp*q_new + kappa（kappa = 扰动价格）。
  原持有者离开（计划窗口结束且未提前交接，或失效）后重新接管：一次性损失 de*q_new + kappa（de > dp）。
  kappa 对每一次持有者变更都计（修正：v2.0 只对计划/自愿切换计，导致 OPT 故意放任空缺来规避 kappa）。
离线最优 OPT：已知全部窗口与失效时刻，DP 精确求解（上界，带“先知”）。
在线策略（都在计划窗口结束前 dp+1 分钟做计划交接）：
  LR  不做自愿切换；
  GR  只要有更高质量者可用就立即切换；
  BRS ski-rental：对“最佳替代者”累计遗憾 (q_b-q_h)，达到 dp*q_b+kappa 才切换（不用预测）；
  BRT 任期感知：比较“现在切换”与“保持到现任计划退出再交接”的期望价值（推导见报告），只在正收益时切换。
"""
import numpy as np
import pandas as pd
from multiprocessing import Pool


def make_instance(rng, H=480, n_u=4, n_m=1, E_u=(60, 100), off_u=(25, 40), E_m=(180, 240), off_m=(60, 90),
                  lam_u=0.05 / 60, q_u=0.85, q_m=1.0):
    n = n_u + n_m
    q = np.array([q_u] * n_u + [q_m] * n_m)
    avail = np.zeros((n, H + 1), bool)
    pend = np.full((n, H + 1), -1)            # 在线可知：当前窗口的计划结束时刻
    for k in range(n):
        man = k >= n_u
        E = E_m if man else E_u; O = off_m if man else off_u; lam = 0.0 if man else lam_u
        t = -rng.uniform(0, E[1] + O[1])
        ft = rng.exponential(1 / lam) if lam > 0 else np.inf
        while t < H:
            e = rng.uniform(*E); o = rng.uniform(*O)
            a, b = int(np.ceil(max(t, 0.0))), int(np.floor(min(t + e, H)))
            if b > a:
                pend[k, a:b] = b
                bb = int(min(b, np.floor(ft))) if ft > a else a
                avail[k, a:bb] = True
            t += e + o
    return dict(q=q, avail=avail, pend=pend, H=H, lam=np.where(q < 1, lam_u, 0.0))


def opt_value(I, dp, de, kappa):
    q, A, H = I["q"], I["avail"], I["H"]
    n = len(q); NEG = -1e18
    V = np.full(n + 1, NEG); V[n] = 0.0           # 状态 n = 空缺
    for t in range(H):
        cur = V.copy()
        for i in range(n):                          # 持有者不可用 -> 被迫空缺
            if cur[i] > NEG and not A[i, t]:
                cur[n] = max(cur[n], cur[i]); cur[i] = NEG
        newV = np.full(n + 1, NEG)
        for j in range(n):
            if not A[j, t]:
                continue
            best_other = max([cur[i] for i in range(n) if i != j] + [NEG])
            cand = max(cur[j], best_other - dp * q[j] - kappa, cur[n] - de * q[j] - kappa)
            newV[j] = cand + q[j]
        newV[n] = cur[n]
        V = newV
    return float(V.max())


def online_value(I, pol, dp, de, kappa):
    q, A, P, H, lam = I["q"], I["avail"], I["pend"], I["H"], I["lam"]
    n = len(q); qbar = q.min()            # 接续质量保守取最低质量（与 sim2 v2.1 的 TA 修正一致）
    def ten(i, t):
        T = max(P[i, t] - t, 0)
        return T if lam[i] <= 0 else (1 - np.exp(-lam[i] * T)) / lam[i]
    T_typ = 80.0
    def togo(j, t):                                  # 选 j 接替时的近似价值-to-go（含预期后续交接代价）
        rem = H - t; T = min(ten(j, t), rem)
        n_ho = (1.0 + (rem - T) / T_typ) if T < rem - 1 else 0.0
        return q[j] * T + qbar * (rem - T) - n_ho * (dp * qbar + kappa)
    def pick(t, excl=-1):
        c = [j for j in range(n) if A[j, t] and j != excl and P[j, t] - t > dp + 2]
        if not c:
            c = [j for j in range(n) if A[j, t] and j != excl]
        if not c:
            return -1
        if pol == "GR":
            return max(c, key=lambda j: (q[j], P[j, t]))
        return max(c, key=lambda j: togo(j, t))
    h = -1; val = 0.0; regret = 0.0; sw = 0
    for t in range(H):
        if h >= 0 and not A[h, t]:
            h = -1
        if h < 0:
            j = pick(t)
            if j >= 0:
                val -= de * q[j] + kappa; h = j; sw += 1
        else:
            if P[h, t] - t <= dp + 1:                 # 计划交接（所有策略相同）
                j = pick(t, excl=h)
                if j >= 0:
                    val -= dp * q[j] + kappa; h = j; sw += 1; regret = 0.0
            c = [j for j in range(n) if A[j, t] and j != h and P[j, t] - t > dp + 2]
            if h >= 0 and c and pol != "LR":
                if pol == "GR":
                    b = max(c, key=lambda j: q[j])
                    if q[b] > q[h]:
                        val -= dp * q[b] + kappa; h = b; sw += 1
                elif pol == "BRS":
                    b = max(c, key=lambda j: q[j])
                    if q[b] > q[h]:
                        regret += q[b] - q[h]
                        if regret >= dp * q[b] + kappa:
                            val -= dp * q[b] + kappa; h = b; sw += 1; regret = 0.0
                    else:
                        regret = 0.0
                elif pol == "BRT":
                    rem = H - t; Th = ten(h, t)
                    def gain(j):
                        Tb = min(ten(j, t), rem)
                        if Th < Tb:                     # 现任反正要交接：提前切换不增加交接次数
                            return (q[j] - q[h]) * Th - kappa
                        extra = dp * qbar if (Tb < rem and Th > Tb) else 0.0
                        return (q[j] - q[h]) * Tb - dp * q[j] - kappa - extra
                    b = max(c, key=gain)
                    if gain(b) > 0:
                        val -= dp * q[b] + kappa; h = b; sw += 1
        if h >= 0:
            val += q[h]
    return val, sw


def job(a):
    seed, dp, de, kappa, nm, lam_u, qu = a
    rng = np.random.default_rng(seed)
    I = make_instance(rng, n_m=nm, lam_u=lam_u, q_u=qu)
    o = opt_value(I, dp, de, kappa)
    row = dict(seed=seed, dp=dp, de=de, kappa=kappa, n_m=nm, lam_u=lam_u, q_u=qu, OPT=o)
    for pol in ["LR", "GR", "BRS", "BRT"]:
        v, sw = online_value(I, pol, dp, de, kappa)
        row[pol] = v; row[pol + "_sw"] = sw
    return row


if __name__ == "__main__":
    jobs = [(s, dp, de, k, nm, lu, qu) for s in range(40) for dp in [1, 5] for de in [5, 15]
            for k in [0.0, 5.0, 20.0] for nm in [1, 2] for lu in [0.05 / 60, 0.2 / 60] for qu in [0.6, 0.85]]
    with Pool(12) as pool:
        R = pd.DataFrame(pool.map(job, jobs, chunksize=8))
    R.to_csv("results/v2_theory.csv", index=False)
    pols = ["LR", "GR", "BRS", "BRT"]
    for p in pols:
        R[p + "_loss"] = (R["OPT"] - R[p]) / 480 * 100     # 相对离线最优的损失，占地平线（满质量持有 480 min）的百分比
    print("instances", len(R))
    print(R.groupby(["q_u", "kappa"])[[p + "_loss" for p in pols]].mean().round(2).to_string())
    print(R.groupby(["q_u", "kappa"])[[p + "_sw" for p in pols]].mean().round(1).to_string())
    print("p95 loss:", {p: round(R[p + "_loss"].quantile(0.95), 2) for p in pols}, " max:", {p: round(R[p + "_loss"].max(), 2) for p in pols})
