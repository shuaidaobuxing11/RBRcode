"""Repeat the fixed reserve policy and off control with matched error conditions."""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import external
import pilot
from reserve_study import OUTDIR, run_one


def main():
    rules = ["off", "two_hour"]
    jobs = [(pilot.OUT/"extension/scenarios", s.name, s.event_rank, seed*100+s.event_rank,
             sigma, rule, [rule])
            for s in external.select_scenes().itertuples()
            for seed in [1307, 1321] for sigma in [0, 300, 600] for rule in rules]
    print(len(jobs), "simulations", flush=True)
    with ProcessPoolExecutor(max_workers=6) as workers:
        data = pd.DataFrame([rows[0] for rows in workers.map(run_one, jobs, chunksize=2)])
    data.to_csv(OUTDIR/"repeat_rollouts.csv",index=False)
    rows = []
    for name, sigmas in [("matched_internal", [0,300]), ("matched_external", [300,600]),
                         ("sigma0", [0]), ("sigma300", [300]), ("sigma600", [600])]:
        rows += pilot.paired(data[data.sigma.isin(sigmas)], "two_hour", "off", "reserve", name, "all")
    pd.DataFrame(rows).to_csv(OUTDIR/"repeat_effects.csv",index=False)


if __name__ == "__main__":
    main()
