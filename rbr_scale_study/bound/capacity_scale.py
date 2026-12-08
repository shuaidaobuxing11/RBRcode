"""Exact stationary capacity stress test with positive, constant service-rate gaps."""
from pathlib import Path
import numpy as np
import pandas as pd

OUT=Path(__file__).resolve().parent
DURATION=1800.
PREP=120.
PAUSE=21.
COST_PER_WEIGHT=PAUSE+0.1*PREP+0.5*15
GAP=.15
CROSS=COST_PER_WEIGHT/GAP


def main():
    rng=np.random.default_rng(12281)
    rows=[]
    for n in (6,12,24,48,96,192):
        for seed in range(200):
            w=rng.integers(0,4,size=n)+.5
            for fraction in (.25,.5,.75,1.):
                # Effective available role slots, not the nominal inventory.
                seats=max(1,int(n*fraction))
                saved=(GAP*DURATION-COST_PER_WEIGHT)*w
                order=np.argsort(-saved)
                opt=GAP*DURATION*w.sum()-np.maximum(0,saved[order[:seats]]).sum()
                for label,idx in [("as_drawn",np.arange(n)),("low_first",np.argsort(w)),("high_first",order)]:
                    selected=w[idx[:seats]].sum()
                    unserved=w.sum()-selected
                    lump_loss=unserved*GAP*DURATION+selected*COST_PER_WEIGHT
                    continuous_loss=lump_loss+GAP*CROSS*selected
                    rows.append(dict(roles=n,draw=seed,slots=seats,fraction=fraction,order=label,
                                     offline=opt,original_ratio=lump_loss/opt,continuous_ratio=continuous_loss/opt))
    d=pd.DataFrame(rows)
    d.to_csv(OUT/"shared_capacity_scale.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    summary=d.groupby(["roles","fraction","order"]).original_ratio.agg(n="size",median="median",maximum="max",
                                                                     above2=lambda s:(s>2+1e-10).sum())
    summary.to_csv(OUT/"shared_capacity_summary.csv")
    print(summary.loc[(24,.75)].to_string())
    print(summary.loc[(192,.75)].to_string())
    assert np.allclose(d.loc[d.order=="high_first","original_ratio"],1)

if __name__=="__main__":
    main()
