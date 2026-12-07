import os
from typing import Annotated
from urllib.parse import urlencode

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from kaggle_template.board import Card, IssueRef, Stage, load_board, state_path
from kaggle_template.board_client import request_board

server = FastMCP("kaggle-board")


class WaitingItem(BaseModel):
    issue: IssueRef
    next_action: str


class BoardSummary(BaseModel):
    counts: dict[Stage, int]
    waiting_human: list[WaitingItem]


class IssueLookup(BaseModel):
    card: Card | None


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def board_summary(limit: Annotated[int, Field(ge=1, le=10)] = 5) -> BoardSummary:
    """Read stage counts and up to `limit` Issues waiting on the human."""
    if os.getenv("KAGGLE_BOARD_URL"):
        return BoardSummary.model_validate(request_board(f"summary?limit={limit}"))
    board = load_board(state_path())
    waiting = [card for card in board.cards if card.stage == Stage.WAITING_HUMAN]
    return BoardSummary(
        counts={stage: sum(card.stage == stage for card in board.cards) for stage in Stage},
        waiting_human=[
            WaitingItem(issue=card.issue, next_action=card.next_action) for card in waiting[:limit]
        ],
    )


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def board_issue(issue: IssueRef) -> IssueLookup:
    """Read the board card for one GitHub Issue (owner/repo#number)."""
    if os.getenv("KAGGLE_BOARD_URL"):
        card = request_board("card?" + urlencode({"issue": issue}), allow_missing=True)
        return IssueLookup(card=Card.model_validate(card) if card is not None else None)
    card = next(
        (card for card in load_board(state_path()).cards if card.issue.lower() == issue.lower()),
        None,
    )
    return IssueLookup(card=card)


def main() -> None:
    server.run(transport="stdio")
