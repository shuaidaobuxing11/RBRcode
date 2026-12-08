#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python_bin="${RBR_PYTHON:-python3}"
workers="${NPROC:-6}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p extension/events extension/scenarios reserve three_actions
raw=../data/firms
# The published checkout includes the constructed scenes and event index.
if [[ "${REBUILD_SCENARIOS:-0}" == 1 ]]; then
    "$python_bin" ../calib/firms_events.py "$raw/viirs-snpp_2024_United_States.csv,$raw/viirs-jpss1_2024_United_States.csv" extension/events 120
    "$python_bin" ../calib/build_scenarios.py extension/events extension/scenarios 28800
fi
"$python_bin" pilot.py train --workers "$workers"
"$python_bin" timing_3actions.py train --workers "$workers"
"$python_bin" pilot.py test --workers "$workers"
"$python_bin" timing_3actions.py test --workers "$workers"
if "$python_bin" -c "import pandas as p; t=p.read_csv('test_effects.csv'); s=t[(t.sigma=='all')&(t.metric=='interruption')&(t.reference=='base')]; raise SystemExit(0 if (s.delta<0).any() else 1)"; then
    "$python_bin" pilot.py stress --workers "$workers"
    "$python_bin" timing_3actions.py stress --workers "$workers"
    "$python_bin" external.py --workers "$workers"
    "$python_bin" timing_3actions.py external --workers "$workers"
    "$python_bin" extension_clean.py
fi
"$python_bin" reserve_study.py train --workers "$workers"
"$python_bin" reserve_study.py test --workers "$workers"
if "$python_bin" -c "import pandas as p; t=p.read_csv('reserve/test_effects.csv'); s=t[(t.sigma=='all')&(t.metric=='interruption')&(t.reference=='off')]; raise SystemExit(0 if (s.delta<0).any() else 1)"; then
    "$python_bin" reserve_study.py external --workers "$workers"
    "$python_bin" reserve_budgets.py
    "$python_bin" reserve_controls.py
    "$python_bin" reserve_repeat.py
fi
if [[ -s external_effects.csv ]]; then
    "$python_bin" timing_followup.py
    "$python_bin" timing_mechanism.py
fi
"$python_bin" summarize_pilots.py
