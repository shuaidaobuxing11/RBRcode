#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python_bin="${RBR_PYTHON:-python3}"
matlab_bin="${RBR_MATLAB:-matlab}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export NPROC="${NPROC:-8}"
mkdir -p results data/firms/events data/firms/scenarios matlab/data figs logs

firms=data/firms
inputs="$firms/viirs-snpp_2024_United_States.csv,$firms/viirs-jpss1_2024_United_States.csv"
"$python_bin" calib/firms_events.py "$inputs" "$firms/events" 24
"$python_bin" calib/build_scenarios.py "$firms/events" "$firms/scenarios" 28800
"$python_bin" calib/px4_calib.py data/px4/dbinfo.json calib/px4_calib.json
"$python_bin" calib/export_for_matlab.py
"$python_bin" run_all.py A B C S
for exp in main sens policy ready regime proactive; do
    "$python_bin" run_v2.py "$exp"
done
"$python_bin" calib/export_results_matlab.py
for exp in trace cube events pred phase lhs pareto surfA surfB; do
    "$python_bin" run_v3.py "$exp"
done
for group in all surf cube; do
    "$python_bin" calib/export_v3.py "$group"
done
"$python_bin" calib/export_story.py
cd matlab
"$matlab_bin" -nodisplay -batch "render_document"
