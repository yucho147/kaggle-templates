import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from kaggle_template.train import BaselineConfig, train


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a CPU baseline with generated CSVs.")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    rng = np.random.default_rng(42)
    score = rng.normal(size=60)
    data = pd.DataFrame({"id": range(60), "score": score, "group": np.where(score > 0, "A", "B")})
    config = BaselineConfig(
        dataset_key="synthetic-v1",
        task="binary",
        metric="roc_auc",
        id_column="id",
        target_column="target",
    )
    try:
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            data[:50].assign(target=(score[:50] > 0).astype(int)).to_csv(
                root / "train.csv", index=False
            )
            data[50:].to_csv(root / "test.csv", index=False)
            print(json.dumps(train(config, root, args.output_dir), indent=2))
    except (OSError, ValueError) as error:
        parser.exit(1, f"kaggle-smoke: {error}\n")
