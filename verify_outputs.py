"""Compare fresh numeric outputs against the archived run, ignoring elapsed runtime."""
import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd


def compare(old: Path, new: Path) -> str:
    if not new.exists():
        return "待运行"
    a, b = pd.read_csv(old), pd.read_csv(new)
    a = a.drop(columns="runtime", errors="ignore")
    b = b.drop(columns="runtime", errors="ignore")
    if a.shape != b.shape or set(a) != set(b):
        return f"结构差异（原 {a.shape}，新 {b.shape}）"
    b = b[a.columns]
    errors = []
    for col in a:
        if pd.api.types.is_numeric_dtype(a[col]) and pd.api.types.is_numeric_dtype(b[col]):
            av, bv = a[col].to_numpy(float), b[col].to_numpy(float)
            if not np.allclose(av, bv, atol=1e-10, rtol=1e-10, equal_nan=True):
                diff = np.abs(av - bv)
                errors.append(f"{col}: {np.nanmax(diff) if np.isfinite(diff).any() else math.nan:g}")
        elif not a[col].fillna("").astype(str).equals(b[col].fillna("").astype(str)):
            errors.append(col)
    return f"{len(a)} 行一致" if not errors else "差异 " + ", ".join(errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--include-extra", action="store_true",
                        help="Include the ancillary timing benchmark and unplotted summary.")
    args = parser.parse_args()
    for directory in ("results", "matlab/data"):
        for old in sorted((args.archive / directory).glob("*.csv")):
            if not args.include_extra and old.name in {"v2_regime_summary.csv", "v2_scale.csv"}:
                continue
            print(f"{directory}/{old.name}\t{compare(old, Path(directory) / old.name)}")


if __name__ == "__main__":
    main()
