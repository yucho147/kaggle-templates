from urllib.parse import urlsplit
from urllib.request import urlopen

import yaml
from pydantic import BaseModel

ARCHIVE = "https://kaggle.farid.one/"
ARCHIVE_DATA = (
    "https://raw.githubusercontent.com/faridrashidi/kaggle-solutions/main/data/competitions.yml"
)
MAX_BYTES = 2_000_000


class SolutionLink(BaseModel):
    rank: str | None
    kind: str | None
    url: str


class CompetitionMatch(BaseModel):
    title: str
    competition_url: str
    metric: str
    solution_count: int
    solutions: list[SolutionLink]


class SolutionSearch(BaseModel):
    source_url: str = ARCHIVE
    matches: list[CompetitionMatch]


def slug_from_url(value: str) -> str:
    parts = urlsplit(value).path.strip("/").split("/")
    return parts[1].casefold() if len(parts) >= 2 and parts[0] in {"c", "competitions"} else ""


def search_solutions(query: str) -> SolutionSearch:
    term = query.strip().casefold()
    if not term:
        raise ValueError("enter a competition slug, URL or search terms")
    try:
        with urlopen(ARCHIVE_DATA, timeout=15) as response:
            source = response.read(MAX_BYTES + 1)
        if len(source) > MAX_BYTES:
            raise ValueError("Kaggle Solutions archive exceeds the download limit")
        index = yaml.safe_load(source)
    except (OSError, yaml.YAMLError) as error:
        raise ValueError(f"Could not read the Kaggle Solutions archive; open {ARCHIVE}") from error
    if not isinstance(index, dict) or not isinstance(index.get("competitions"), list):
        raise ValueError("Unexpected Kaggle Solutions archive format")
    query_slug = slug_from_url(term) or term
    exact, related = [], []
    for item in index["competitions"]:
        if not isinstance(item, dict):
            continue
        slug = slug_from_url(str(item.get("link", "")))
        terms = " ".join(str(item.get(key, "")) for key in ("title", "desc", "kind", "metric"))
        if slug and query_slug == slug:
            exact.append(item)
        elif all(word in f"{slug} {terms.casefold()}" for word in term.split()):
            related.append(item)
    matches = []
    for item in (exact or related)[:3]:
        links = item.get("solutions") or []
        solutions = [
            SolutionLink(
                rank=str(link.get("rank") or "") or None,
                kind=str(link.get("kind") or "") or None,
                url=link["link"],
            )
            for link in links
            if isinstance(link, dict) and str(link.get("link", "")).startswith("https://")
        ]
        matches.append(
            CompetitionMatch(
                title=str(item.get("title") or ""),
                competition_url=str(item.get("link") or ""),
                metric=str(item.get("metric") or ""),
                solution_count=len(solutions),
                solutions=solutions[:5],
            )
        )
    return SolutionSearch(matches=matches)
