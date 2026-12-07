import sys; sys.path.insert(0, ".")
import numpy as np
from sim2 import Sim2, load_scenario, AIR, OUT, CU, MAN
name, seed = sys.argv[1], int(sys.argv[2])
for ncu in [6, 9]:
    s = Sim2(load_scenario(name), seed, policy="LR", n_cu=ncu, lam_cu=0.05)
    orig = s.holder_leaves
    log = []
    def hl(i, planned, s=s, orig=orig):
        roles = [int(j) for j in np.where(s.holder == i)[0]]
        if roles:
            n_air = int(((s.kind == CU) & (s.status == AIR)).sum())
            free = [k for k in s.eligible() if s.held(k) < s.cap[k] and k != i]
            log.append((round(s.t / 3600, 2), "PLAN" if planned else "FAIL", int(s.kind[i]), roles, [s.mode[j] for j in roles], n_air, len(free)))
        return orig(i, planned)
    s.holder_leaves = hl
    r = s.run()
    print(f"\n== n_cu={ncu} value={r['value']:.3f} vac={r['vacancy']/3600:.2f}h gap={r['vac_planned_gap']/3600:.2f} planned={r['planned']} noho={r['nohandover']}")
    print("CU energy at t0 (min):", sorted((s.E[s.kind == CU] * 0 + 0).tolist())[:0])
    for e in log:
        if "ok" in e[4] or e[1] == "FAIL":
            print("  ", e)
