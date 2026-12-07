"""sim2 代码正确性验证（V0）。运行：.venv/bin/python -m pytest -q test_sim2.py  或  .venv/bin/python test_sim2.py"""
import numpy as np
from sim2 import Sim2, load_scenario, AIR, DEAD, MEM, MAN, CU

SC = "ev05_p1"


class Checked(Sim2):
    """每步检查不变量的子类。"""
    def step_members(self):
        super().step_members()
        K = self.c["K"]
        for j in range(K):
            h, p, m = self.holder[j], self.pend[j], self.mode[j]
            if m == "ok":
                assert h >= 0 and p == -1, (self.t, j, m, h, p)
            elif m == "switch":
                assert h >= 0 and p >= 0 and h != p, (self.t, j, m, h, p)
            elif m == "takeover":
                assert h == -1 and p >= 0, (self.t, j, m, h, p)
            elif m == "vacant":
                assert h == -1 and p == -1, (self.t, j, m, h, p)
            if h >= 0:
                assert self.status[h] != DEAD and self.kind[h] != MEM
            if p >= 0:
                assert self.status[p] != DEAD and self.kind[p] != MEM
        for i in range(self.n):
            assert self.held(i) <= self.cap[i], (self.t, i, self.held(i), self.cap[i])
        seen = set()
        for k in range(self.n):
            for (tk, qa) in self.queue[k]:
                assert tk not in seen and self.t_taken[tk] and not self.t_done[tk]
                assert 0 < qa <= 1.0
                seen.add(tk)
        assert seen == set(np.where(self.t_taken & ~self.t_done)[0].tolist())


def run(**kw):
    return Sim2(load_scenario(SC), 3, **kw).run()


def test_invariants_all_policies():
    T = load_scenario(SC)
    for pol in ["LR", "GR", "GRH", "GRT", "BRC", "BRS", "BRT", "PER"]:
        for kw in [dict(), dict(hold=True, sync="RRF", forced="CAP"), dict(sync="IDEAL", forced="SAR", lam_cu=0.2)]:
            r = Checked(T, 1, policy=pol, **kw).run()
            assert 0 <= r["value"] <= 1
            parts = sum(r[k] for k in ["vac_planned_gap", "vac_fail", "vac_succ_fail", "vac_interrupted", "vac_initial"])
            assert abs(parts - r["vacancy"]) < 1e-6, (pol, kw, parts, r["vacancy"])


def test_determinism():
    a, b = run(policy="BRT"), run(policy="BRT")
    assert a == b


def test_common_random_numbers():
    T = load_scenario(SC)
    s1, s2 = Sim2(T, 7, policy="LR"), Sim2(T, 7, policy="GR", sync="NONE")
    assert all(np.array_equal(x, y) for x, y in zip(s1.fail_seq, s2.fail_seq))
    assert np.array_equal(s1.erem, s2.erem) and np.array_equal(s1.cent, s2.cent)


def test_takeover_formulas():
    s = Sim2(load_scenario(SC), 0)
    c = s.c
    j = 0
    i = [k for k in range(s.n) if s.kind[k] == CU and s.holder[0] != k][0]
    s.pos[i] = s.cent[j].copy()                     # 在扇区中心：移动时间 0
    s.sync_t[i, j] = -np.inf                        # 冷副本：陈旧 = 整个快照
    nm = s.nmem(j)
    exp_e = c["v0"] + c["a_re"] * nm + (c["a_poll"] * nm + c["S_snap"] / c["B_poll"])
    assert abs(s.dur_emerg(i, j) - exp_e) < 1e-6
    prep, pause = s.dur_planned(i, j)
    assert abs(prep - c["S_snap"] / c["B_direct"]) < 1e-6 and abs(pause - (c["v0"] + c["a_re"] * nm)) < 1e-6
    s.sync_t[i, j] = s.t                            # 热副本
    assert abs(s.dur_emerg(i, j) - (c["v0"] + c["a_re"] * nm)) < 1e-6
    m = [k for k in range(s.n) if s.kind[k] == MAN][0]
    j2 = [jj for jj in range(c["K"]) if s.holder[jj] != m][0]       # 选一个不由该有人机担任的职能
    s.pos[m] = s.cent[j2].copy(); s.sync_t[m, j2] = -np.inf
    assert abs(s.sa_time(m, s.stale(m, j2)) - c["sa_cold"]) < 1e-6
    # 部分同步：传输 x 字节后陈旧量减少 x
    s.t = 1000.0; s.sync_t[i, j] = 0.0
    D = s.stale(i, j); s.set_stale(i, j, D - 1234.0)
    assert abs(s.stale(i, j) - (D - 1234.0)) < 1e-3


def test_no_failures_large_fleet_no_emergency():
    r = run(lam_cu=0.0, lam_mem=0.0, lam_m=0.0, n_cu=14, policy="LR")
    assert r["vac_fail"] == 0 and r["vac_succ_fail"] == 0


def test_oracle_cont_removes_hold_loss():
    a = run(hold=True, policy="LR"); b = run(hold=True, policy="LR", oracle="cont")
    assert b["value"] >= a["value"] - 1e-9


def test_bandwidth_monotone():
    v = [np.mean([Sim2(load_scenario(SC), s, policy="LR", sync="AOI", B_sync=B, B_poll=B, B_direct=4 * B).run()["vacancy"]
                  for s in range(4)]) for B in [100.0, 2000.0, 2e5]]
    assert v[0] >= v[1] >= v[2] - 1e-6, v

def test_crn_across_fleet_size():
    T = load_scenario(SC)
    a, b = Sim2(T, 5, n_cu=6), Sim2(T, 5, n_cu=12)
    ma, mb = np.where(a.kind == MAN)[0], np.where(b.kind == MAN)[0]
    assert np.allclose(a.erem[ma], b.erem[mb]) and np.allclose(a.ready_at[ma], b.ready_at[mb])
    assert all(np.array_equal(a.fail_seq[i], b.fail_seq[i]) for i in range(18))           # 成员
    assert all(np.array_equal(a.fail_seq[18 + k], b.fail_seq[18 + k]) for k in range(6))  # 前 6 架协调无人机



if __name__ == "__main__":
    import time
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            t0 = time.time(); f(); print("PASS", name, f"{time.time() - t0:.1f}s")
