"""Check coverage and parity with matching full-simulation records before reporting."""
import json
import sqlite3
from pathlib import Path
import pandas as pd

OUT=Path(__file__).resolve().parent
trace=pd.read_csv(OUT/"phase_trace.csv")
assert len(trace)==49*24 and trace.event.nunique()==49
assert trace.groupby("event").role.nunique().eq(24).all()
base=OUT.parent/"逐次结果.csv"
if base.exists():
    runs=pd.read_csv(base)
else:
    with sqlite3.connect(f"file:{OUT.parent/'checkpoint.sqlite'}?mode=ro",uri=True) as db:
        runs=pd.DataFrame(json.loads(row[0]) for row in db.execute("select result from runs"))
totals=trace.groupby(["event","seed"]).switches.sum().reset_index()
same=runs[(runs.method=="RBR")&(runs.k==24)&(runs.tiles==4)]
comparison=totals.merge(same,on=["event","seed"],validate="one_to_one")
assert (comparison.switches_x==comparison.voluntary).all()
n=len(comparison)
summary=dict(events=trace.event.nunique(),roles=len(trace),segments=int(trace.segments.sum()),switches=int(trace.switches.sum()),
             repeated_segments=int(trace.repeated_segments.sum()),max_per_segment=int(trace.max_in_segment.max()),
             checked_main_switch_totals=n)
print(json.dumps(summary,ensure_ascii=False,indent=2))
(OUT/"phase_summary.json").write_text(json.dumps(summary,indent=2))
