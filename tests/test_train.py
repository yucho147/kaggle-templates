import pandas as pd
import pytest

from kaggle_template.train import BaselineConfig, train


def test_regression_preserves_sample_order_and_input_provenance(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    pd.DataFrame({"id": ["01", "02", "03", "04"], "x": [1, 2, 3, 4], "y": [2, 4, 6, 8]}).to_csv(
        data / "train.csv", index=False
    )
    pd.DataFrame({"id": ["05", "06"], "x": [5, 6]}).to_csv(data / "test.csv", index=False)
    pd.DataFrame({"prediction": [0, 0], "id": ["06", "05"]}).to_csv(
        data / "sample.csv", index=False
    )
    config = BaselineConfig(
        dataset_key="toy-v1",
        task="regression",
        metric="mae",
        id_column="id",
        target_column="y",
        submission_column="prediction",
        sample_submission_file="sample.csv",
        folds=2,
    )
    output = tmp_path / "run"
    result = train(config, data, output)
    assert set(result["input_sha256"]) == {"train.csv", "test.csv", "sample.csv"}
    assert len(result["fold_values"]) == 2
    submission = pd.read_csv(output / "submission.csv", dtype={"id": "string"})
    assert submission.columns.tolist() == ["prediction", "id"]
    assert submission["id"].tolist() == ["06", "05"]
    with pytest.raises(ValueError, match="output directory must be new"):
        train(config, data, output)
