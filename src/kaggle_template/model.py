from typing import Literal

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

Task = Literal["binary", "regression"]


def categorical_strings(features: pd.DataFrame) -> pd.DataFrame:
    return features.astype("string").fillna("<missing>").astype(object)


def build_model(features: pd.DataFrame, task: Task, seed: int) -> Pipeline:
    numeric = features.select_dtypes(include="number").columns.tolist()
    categorical = features.columns.difference(numeric, sort=False).tolist()
    preprocess = ColumnTransformer(
        [
            (
                "numeric",
                make_pipeline(
                    SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler()
                ),
                numeric,
            ),
            (
                "categorical",
                make_pipeline(
                    FunctionTransformer(categorical_strings), OneHotEncoder(handle_unknown="ignore")
                ),
                categorical,
            ),
        ]
    )
    estimator = (
        LogisticRegression(max_iter=1000, random_state=seed) if task == "binary" else Ridge()
    )
    return make_pipeline(preprocess, estimator)
