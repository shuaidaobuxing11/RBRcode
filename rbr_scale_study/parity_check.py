"""Compare original-scale simulator output with the archived main experiment."""
import argparse
import math
import os
import sys
from pathlib import Path

import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    archive = args.archive.resolve()
    os.chdir(archive)  # run_v2 reads its index relative to the working directory
    sys.path.insert(0, str(archive))
    from run_v2 import ALL, BW, COUPLING, METHODS
    from sim2 import Sim2, load_scenario

    data = pd.read_csv(archive / "results/v2_main.csv", float_precision="round_trip")
    cfg_columns = {"name", "seed", "coupling", "bw", "relay", "hold", "B_sync",
                   "B_direct", "B_poll", "planned_ho", "sync", "forced", "policy",
                   "method", "runtime", "oracle"}
    metrics = sorted(set(data) - cfg_columns)
    scene = ALL[0]
    rows = data[(data.name == scene) & (data.seed == 0) & (data.coupling == "hold")]
    print(f"Original input: {archive}\nScenario: {scene}; seed=0; K=6; hold=True; tele")
    print("Compared metrics: " + ", ".join(metrics))
    print("Tolerance: relative=1e-10, absolute=1e-10. Runtime excluded.")
    for method in ("M0", "M1", "M2", "RBR", "A_unb", "A_noVol"):
        sim = Sim2(load_scenario(scene), 0, **COUPLING["hold"], **BW["tele"], **METHODS[method])
        assert sim.c["K"] == 6 and sim.n == 29
        actual = sim.run()
        assert set(actual) == set(metrics)
        expected = rows[rows.method == method]
        assert len(expected) == 1
        errors = {}
        for metric, value in actual.items():
            ref = float(expected.iloc[0][metric])
            if not math.isclose(value, ref, rel_tol=1e-10, abs_tol=1e-10):
                raise AssertionError(f"{method}, {metric}: {value} versus archived {ref}")
            errors[metric] = abs(value - ref)
        print(f"PASS {method}: {len(errors)} metrics, max abs error={max(errors.values()):.4g}")


if __name__ == "__main__":
    main()
