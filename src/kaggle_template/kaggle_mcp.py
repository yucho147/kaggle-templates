from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field, StringConstraints

from kaggle_template.kaggle import (
    CompetitionIntake,
    KaggleResult,
    competition_intake,
    discussions,
    notebook_search,
    run_kaggle,
)
from kaggle_template.solutions import SolutionSearch, search_solutions

server = FastMCP("kaggle-research")
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
Search = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Page = Annotated[int, Field(ge=1)]
PageSize = Annotated[int, Field(ge=1, le=50)]
PageToken = Annotated[str, StringConstraints(min_length=1, max_length=2048)]


@server.tool(annotations=READ)
def kaggle_competition_intake(
    competition: str, page_size: PageSize = 15, page_token: PageToken | None = None
) -> CompetitionIntake:
    """Get official rules/evaluation links and one page of files. Open links for page text."""
    return competition_intake(competition, page_size=page_size, page_token=page_token)


@server.tool(annotations=READ)
def kaggle_competitions_search(query: Search, page: Page = 1) -> KaggleResult:
    """Search one page of Kaggle competitions by title or slug."""
    return run_kaggle(
        ["competitions", "list", f"--search={query}", f"--page={page}", "--csv"],
        "https://www.kaggle.com/competitions",
    )


@server.tool(annotations=READ)
def kaggle_notebooks_search(
    competition: str, query: Search | None = None, page: Page = 1, page_size: PageSize = 10
) -> KaggleResult:
    """List notebook references for a competition. Source code stays on Kaggle."""
    return notebook_search(competition, query=query, page=page, page_size=page_size)


@server.tool(annotations=READ)
def kaggle_competition_discussions(
    competition: str,
    topic_id: Annotated[int, Field(ge=1)] | None = None,
    sort: Literal["top", "hot", "recent"] = "top",
    page_size: PageSize = 10,
    page_token: PageToken | None = None,
) -> KaggleResult:
    """List one default page of topics or read one topic by ID (page_size applies to comments)."""
    return discussions(
        competition, topic_id=topic_id, sort=sort, page_size=page_size, page_token=page_token
    )


@server.tool(annotations=READ)
def kaggle_solutions_search(query: Search) -> SolutionSearch:
    """Find Kaggle Solutions archive links by competition slug, title or metric."""
    return search_solutions(query)


@server.tool(annotations=READ)
def kaggle_datasets_search(query: Search, page: Page = 1) -> KaggleResult:
    """Search one page of Kaggle datasets. Confirm the license and version on Kaggle."""
    return run_kaggle(
        ["datasets", "list", f"--search={query}", f"--page={page}", "--csv"],
        "https://www.kaggle.com/datasets",
    )


def main() -> None:
    server.run(transport="stdio")
