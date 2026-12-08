"""Factor predicted-feasibility screening and duration-based triggering at fixed margin."""
from concurrent.futures import ProcessPoolExecutor
import pandas as pd

import external
import pilot


def run(job):
    fire, scene, seed, sigma, screen, chosen = job
    sim = pilot.PilotSim(pd.read_csv(pilot.OUT/"extension/scenarios"/f"{scene}.csv"),
                         seed, pilot.BASE, sigma)
    sim.screen_deadlines, sim.trigger_on_chosen = screen, chosen
    result = sim.run()
    rule = ("checked" if screen else "unchecked") + ("_chosen" if chosen else "_min")
    return dict(fire=fire, scenario=scene, seed=seed, sigma=sigma, rule=rule,
                interruption=sim.interruption_s/60, value=100*result["value"],
                longest=sim.longest_interruption_s/60)


def main():
    scenes=external.select_scenes().sort_values(["event_rank","date","name"]).groupby("event_rank").head(1)
    jobs=[(s.event_rank, s.name, seed*100+s.event_rank, sigma, screen, chosen)
          for s in scenes.itertuples() for seed in [1409,1423] for sigma in [0,300]
          for screen in [False,True] for chosen in [False,True]]
    with ProcessPoolExecutor(max_workers=6) as workers:
        data=pd.DataFrame(workers.map(run,jobs,chunksize=2))
    data.to_csv(pilot.OUT/"timing_mechanism_rollouts.csv",index=False)
    rows=[]
    for a,b in [("checked_min","unchecked_chosen"),("checked_chosen","unchecked_chosen"),
                ("checked_min","unchecked_min"),("checked_min","checked_chosen"),
                ("unchecked_min","unchecked_chosen")]:
        for cond in ["all","0","300"]:
            rows+=pilot.paired(data,a,b,"timing","mechanism",cond)
    pd.DataFrame(rows).to_csv(pilot.OUT/"timing_mechanism_effects.csv",index=False)


if __name__=="__main__":
    main()
