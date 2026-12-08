"""Exact loss checks for fixed-quality stationary phases and capacity sharing."""
from pathlib import Path
import itertools
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from run_scale import Sim2
from sim2 import AIR, CU, MAN, GROUND


def sweep():
    # Equal spacing in duration, Cartesian parameter grid (no sampling probabilities).
    times = np.arange(0, 28801, 10)
    summaries = []
    for gap, weight, cost in itertools.product([0, .01, .05, .15, .4], [.5, 1.5, 2.5, 3.5], [5,25,100,250,1000]):
        rate = gap * weight
        opt = np.minimum(times * rate, cost)
        trigger = cost/rate if rate else np.inf
        tick = max(0, (np.ceil(trigger/300 - 1e-12)-1)*300) if rate else np.inf
        known_step = np.floor(trigger/10+1e-12)*10 if rate else np.inf
        for label, buy_at in [("continuous", trigger), ("original_clock", tick),
                              ("aligned_10s_committed", known_step)]:
            # The phase is half-open. No decision at its end.
            buy = times > buy_at
            alg = times*rate
            if np.any(buy):
                alg[buy] = buy_at*rate+cost
            positive = opt>0
            assert np.all(alg[~positive]==0)
            ratio = alg[positive]/opt[positive]
            summaries.append(dict(clock=label,gap=gap,weight=weight,cost=cost,instances=len(times),
                                  opt_zero=sum(~positive),violations=sum(ratio>2+1e-9),
                                  worst=ratio.max() if len(ratio) else None))
    pd.DataFrame(summaries).to_csv(OUT/"loss_sweep.csv",index=False)


def frozen_model(members_in_air):
    k=len(members_in_air)
    tasks=pd.DataFrame(dict(x_km=np.arange(4*k),y_km=0.,release_s=0.,value=1.))
    model=Sim2(tasks,17,K=k,m=3,n_cu=k,n_m=1,policy="BRS")
    # All roles initially held by low-quality coordinators. Identical warm readiness.
    model.cent[:]=0
    model.pos[:]=0
    model.home[:]=0
    model.erem[:]=30000
    model.status[:]=AIR
    for j,count in enumerate(members_in_air):
        members=np.flatnonzero(model.sec==j)
        model.status[members[count:]]=GROUND
    model.holder[:]=np.flatnonzero(model.kind==CU)
    model.pend[:]=-1
    model.mode[:]="ok"
    model.sync_t[:]=0.
    return model


def exact_cost(rate, cost, cap, duration, step=10):
    masks=np.array([s for s in itertools.product([0,1],repeat=len(rate)) if sum(s)<=cap])
    # Marginal switching costs only on assignment to premium platform. Returning a
    # slot is free, which also makes this a valid relaxation if returns cost extra.
    activate=np.maximum(masks[None,:,:]-masks[:,None,:],0) @ cost
    running=(1-masks) @ rate * step
    best=np.full(len(masks),np.inf)
    best[0]=0.
    for _ in range(duration//step):
        best=np.min(best[:,None]+activate,axis=0)+running
    # Time-invariant, positive setup costs, optimal subset from time zero suffices.
    closed=np.min(masks @ cost + (1-masks) @ rate * duration)
    assert np.isclose(closed,np.min(best))
    return np.min(best)


def frozen_examples():
    rows=[]
    for members in [[3], [0,0,0,3], [3,0,0,0]]:
        for duration in [30,60,120,300,1800,3600]:
            m=frozen_model(members)
            high=np.flatnonzero(m.kind==MAN)[0]
            rate=np.array([(m.q[high]-m.q[u])*m.w(j) for j,u in enumerate(m.holder)])
            cost=np.array([m.switch_cost(high,j) for j in range(len(members))])
            opt=exact_cost(rate,cost,m.cap[high],duration)
            expense=0.
            seen=set()
            for t in range(0,duration,10):
                m.t=t
                m.sync_t[:]=t  # keep exogenous readiness fixed in this local proxy
                if t%300==0:
                    m.ski_rental()
                    for j in np.flatnonzero(m.pend==high):
                        assert j not in seen
                        seen.add(j)
                        expense+=cost[j]
                        # Instant change with lump-sum switch_cost, per theorem.
                        m.holder[j]=high
                        m.pend[j]=-1
                        m.mode[j]="ok"
                expense+=rate[m.holder!=high].sum()*10
            crossing = cost / rate
            assert np.allclose(crossing, crossing[0])
            tau = crossing[0]
            cap = m.cap[high]
            # With common crossing time and fixed role ordering, the first cap roles
            # reserve the premium slots. This isolates capacity from premature ticking.
            continuous = rate.sum()*duration
            if duration > tau:
                continuous = rate.sum()*tau + cost[:cap].sum() + rate[cap:].sum()*(duration-tau)
            rows.append(dict(continuous_ordered=continuous, continuous_ratio=continuous/opt, air_members=str(members),seconds=duration,roles=len(members),premium_capacity=m.cap[high],
                             online=expense,offline=opt,ratio=expense/opt,switched_roles=str(sorted(map(int,seen)))))
    pd.DataFrame(rows).to_csv(OUT/"capacity_witness.csv",index=False)

if __name__=="__main__":
    sweep()
    frozen_examples()
