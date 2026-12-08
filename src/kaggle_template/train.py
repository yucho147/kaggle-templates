import argparse
import hashlib
import json
import platform
import re
import tomllib
from importlib.metadata import version
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    mean_absolute_error,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold, StratifiedKFold

from kaggle_template.model import Task, build_model

Metric = Literal["accuracy", "roc_auc", "mae", "rmse"]
METRICS = {
    "accuracy": accuracy_score,
    "roc_auc": roc_auc_score,
    "mae": mean_absolute_error,
    "rmse": root_mean_squared_error,
}


class BaselineConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_key: str = Field(min_length=1)
    task: Task
    metric: Metric
    id_column: str = Field(min_length=1)
    target_column: str = Field(min_length=1)
    submission_column: str | None = None
    train_file: str = "train.csv"
    test_file: str = "test.csv"
    sample_submission_file: str | None = None
    folds: int = Field(default=5, ge=2)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)

    @model_validator(mode="after")
    def check_contract(self):
        binary_metric = self.metric in {"accuracy", "roc_auc"}
        if (self.task == "binary") != binary_metric:
            raise ValueError("binary expects accuracy or roc_auc; regression expects mae or rmse")
        if self.id_column in {self.target_column, self.submission_column}:
            raise ValueError("ID, target and ID/prediction columns must separate ID from values")
        return self


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def data_file(data_dir: Path, name: str) -> Path:
    path = (data_dir / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(data_dir):
        raise ValueError(f"input must be relative to the data directory: {name}")
    return path


def frame(path: Path, id_column: str) -> pd.DataFrame:
    table = pd.read_csv(path, dtype={id_column: "string"})
    if id_column not in table or table[id_column].isna().any() or not table[id_column].is_unique:
        raise ValueError(f"{path.name} needs unique, nonempty IDs in {id_column!r}")
    return table


def predict(model, features: pd.DataFrame, metric: Metric) -> np.ndarray:
    return model.predict_proba(features)[:, 1] if metric == "roc_auc" else model.predict(features)


def train(
    config: BaselineConfig, data_dir: Path, output_dir: Path, *, code_sha: str | None = None
) -> dict:
    if code_sha is not None and not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", code_sha):
        raise ValueError("code SHA must be a full Git commit hash")
    data_dir = data_dir.resolve()
    output_dir = output_dir.resolve()
    if output_dir.exists() or output_dir.is_relative_to(data_dir):
        raise ValueError("output directory must be new and outside the data directory")
    train_path = data_file(data_dir, config.train_file)
    test_path = data_file(data_dir, config.test_file)
    train_set, test_set = (frame(path, config.id_column) for path in (train_path, test_path))
    if config.target_column not in train_set or config.target_column in test_set:
        raise ValueError("target column must appear only in training data")
    X = train_set.drop(columns=[config.id_column, config.target_column])
    test_X = test_set.drop(columns=config.id_column)
    if X.empty or test_X.empty or set(X.columns) != set(test_X.columns):
        raise ValueError("train and test must contain the same nonempty set of feature columns")
    y = pd.to_numeric(train_set[config.target_column], errors="raise")
    if not np.isfinite(y.to_numpy(dtype=float)).all():
        raise ValueError("target values must be finite")
    if config.task == "binary" and (set(y) != {0, 1} or y.value_counts().min() < config.folds):
        raise ValueError("binary target must contain 0 and 1, each with at least folds rows")

    model = build_model(X, config.task, config.seed)
    split_class = StratifiedKFold if config.task == "binary" else KFold
    splitter = split_class(n_splits=config.folds, shuffle=True, random_state=config.seed)
    fold_ids = np.empty(len(X), dtype=int)
    scores = []
    for fold, (fit_indices, validation_indices) in enumerate(splitter.split(X, y)):
        fold_model = clone(model).fit(X.iloc[fit_indices], y.iloc[fit_indices])
        predictions = predict(fold_model, X.iloc[validation_indices], config.metric)
        scores.append(float(METRICS[config.metric](y.iloc[validation_indices], predictions)))
        fold_ids[validation_indices] = fold

    model.fit(X, y)
    submission_column = config.submission_column or config.target_column
    predictions = predict(model, test_X[X.columns], config.metric)
    if not np.isfinite(predictions).all():
        raise ValueError("predictions must be finite")
    submission = pd.DataFrame(
        {config.id_column: test_set[config.id_column], submission_column: predictions}
    )
    input_paths = [train_path, test_path]
    if config.sample_submission_file:
        sample_path = data_file(data_dir, config.sample_submission_file)
        sample = frame(sample_path, config.id_column)
        if set(sample.columns) != set(submission.columns) or set(sample[config.id_column]) != set(
            submission[config.id_column]
        ):
            raise ValueError("submission IDs or columns differ from the sample submission")
        submission = (
            submission.set_index(config.id_column).loc[sample[config.id_column]].reset_index()
        )
        submission = submission[sample.columns]
        input_paths.append(sample_path)

    output_dir.mkdir(parents=True, exist_ok=False)
    split_file = output_dir / "split.csv"
    pd.DataFrame({"row_id": train_set[config.id_column], "fold": fold_ids}).to_csv(
        split_file, index=False
    )
    submission.to_csv(output_dir / "submission.csv", index=False)
    (output_dir / "config.json").write_text(
        config.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    runtime = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {name: version(name) for name in ("numpy", "pandas", "scikit-learn")},
    }
    (output_dir / "runtime.json").write_text(json.dumps(runtime, indent=2) + "\n", encoding="utf-8")
    metrics = {
        "schema_version": 1,
        "dataset_key": config.dataset_key,
        "input_sha256": {str(path.relative_to(data_dir)): sha256(path) for path in input_paths},
        "metric": config.metric,
        "value": float(np.mean(scores)),
        "fold_values": scores,
        "seed": config.seed,
        "split_sha256": sha256(split_file),
    }
    if code_sha is not None:
        metrics["code_commit"] = code_sha
    metadata = output_dir / "metrics.json.tmp"
    metadata.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    metadata.rename(output_dir / "metrics.json")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a binary or regression CSV baseline.")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--code-sha")
    parser.add_argument("--device", choices=["cpu"], default="cpu")
    parser.add_argument("--brief", type=Path, help="Default: competition.json when present")
    args = parser.parse_args()
    try:
        brief_path = args.brief or Path("competition.json")
        if args.brief or brief_path.exists():
            from kaggle_template.project import load

            brief = load(brief_path)
            if gaps := brief.gaps():
                raise ValueError(f"Complete {brief_path} first. Missing: {', '.join(gaps)}")
        with args.config.open("rb") as stream:
            values = tomllib.load(stream)
        if args.seed is not None:
            values["seed"] = args.seed
        metrics = train(
            BaselineConfig.model_validate(values),
            args.data_dir,
            args.output_dir,
            code_sha=args.code_sha,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"kaggle-train: {error}\n")
    print(json.dumps(metrics, indent=2))
