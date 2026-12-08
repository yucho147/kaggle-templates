"""The competition brief and the conditions for handing it to an implementer."""

from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,95}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1600)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
SourceId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]

STANDARD_TERMS = {
    "ベースライン": "新しい手法と比較するために固定する基準モデルや手順。",
    "CV": "交差検証。データを複数の分割に分け、学習に使っていない分割で評価する方法。",
    "交差検証": "データを複数の分割に分け、学習に使っていない分割で評価する方法。",
    "fold": "交差検証で評価用に取り分けるデータの一部分。",
    "OOF": "Out-of-fold の略。そのサンプルを学習に使わなかったモデルによる予測。",
    "データリーク": "予測時に利用できない情報が学習や前処理に入り、検証結果が実力より良く見える問題。",
    "ROC AUC": "正例を負例より上に順位付けできる度合いを測る指標。大きいほど良い。",
    "RMSE": "二乗平均平方根誤差。大きな予測誤差を強く反映し、小さいほど良い。",
    "MAE": "平均絶対誤差。予測値と実測値の差の絶対値を平均し、小さいほど良い。",
    "Accuracy": "全予測のうち、正しいクラスを予測できた割合。大きいほど良い。",
    "Ablation": "構成要素を一つずつ取り除いて、各要素が性能に与える影響を調べる実験。",
    "アンサンブル": "複数のモデルの予測を組み合わせる方法。",
    "Public Leaderboard": "コンペ期間中に公開される順位表。通常はテストデータの一部で計算する。",
    "Private Leaderboard": "コンペ終了後の最終順位表。通常は公開順位表とは別のテストデータで計算する。",
}


class DomainRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(DomainRecord):
    id: SourceId
    title: Name
    url: Annotated[str, StringConstraints(max_length=500)]
    kind: Literal["official", "discovery", "reference"]
    finding: Text | None = None

    @field_validator("url")
    @classmethod
    def https_only(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username is not None:
            raise ValueError("source URL must be HTTPS without credentials")
        return value


class Explanation(DomainRecord):
    meaning: Text
    sources: list[SourceId] = Field(min_length=1, max_length=8)


class Term(Explanation):
    name: Name
    usage: Literal["standard", "competition", "custom"] = "competition"


class Metric(Explanation):
    name: Name
    direction: Literal["maximize", "minimize"]


class Submission(Explanation):
    format: Literal["csv", "notebook", "other"]


class CompetitionBrief(DomainRecord):
    schema_version: Literal[1] = 1
    slug: Slug
    title: Name
    repository: (
        Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$")] | None
    ) = None
    objective: Explanation | None = None
    prediction_unit: Explanation | None = None
    input_data: Explanation | None = None
    metric: Metric | None = None
    validation: Explanation | None = None
    submission: Submission | None = None
    glossary: list[Term] = Field(default_factory=list, max_length=40)
    sources: list[Source] = Field(max_length=50)
    questions: list[Text] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def check_source_references(self) -> Self:
        by_id = {source.id: source for source in self.sources}
        if len(by_id) != len(self.sources):
            raise ValueError("source IDs must be unique")
        names = [term.name.casefold() for term in self.glossary]
        if len(set(names)) != len(names):
            raise ValueError("glossary names must be unique")
        standard = {name.casefold() for name in STANDARD_TERMS}
        if any(term.name.casefold() in standard for term in self.glossary):
            raise ValueError("built-in machine learning terms already have a definition")
        sections = [
            self.objective,
            self.prediction_unit,
            self.input_data,
            self.metric,
            self.validation,
            self.submission,
            *self.glossary,
        ]
        for section in sections:
            if section and any(source not in by_id for source in section.sources):
                raise ValueError("every explanation must reference a source ID in this brief")
        return self

    def gaps(self) -> list[str]:
        by_id = {source.id: source for source in self.sources}
        gaps = []
        for field in (
            "objective",
            "prediction_unit",
            "input_data",
            "metric",
            "validation",
            "submission",
        ):
            section = getattr(self, field)
            if section is None:
                gaps.append(field)
            elif not any(
                by_id[source].finding
                and by_id[source].kind != "discovery"
                and (field not in {"metric", "submission"} or by_id[source].kind == "official")
                for source in section.sources
            ):
                gaps.append(f"{field}.evidence")
        return gaps


class PublishedBrief(DomainRecord):
    brief: CompetitionBrief
    gaps: list[str] = Field(max_length=8)


def starter(slug: str, repository: str | None = None) -> CompetitionBrief:
    base = f"https://www.kaggle.com/competitions/{slug}"
    return CompetitionBrief(
        slug=slug,
        title=slug,
        repository=repository,
        sources=[
            Source(id="overview", title="Kaggle Overview", url=f"{base}/overview", kind="official"),
            Source(id="data", title="Kaggle Data", url=f"{base}/data", kind="official"),
            Source(
                id="evaluation",
                title="Kaggle Evaluation",
                url=f"{base}/overview/evaluation",
                kind="official",
            ),
            Source(id="rules", title="Kaggle Rules", url=f"{base}/rules", kind="official"),
            Source(
                id="solutions",
                title="Kaggle Solutions",
                url="https://kaggle.farid.one/",
                kind="discovery",
            ),
        ],
    )
