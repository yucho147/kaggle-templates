from __future__ import annotations

import argparse
import fcntl
import os
from datetime import UTC, datetime
from enum import StrEnum
from importlib.resources import files
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal, Self
from urllib.parse import urlencode

from jinja2 import Environment, StrictUndefined, TemplateError
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator

from kaggle_template.board_client import request_board
from kaggle_template.domain import STANDARD_TERMS, PublishedBrief

IssueRef = Annotated[
    str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9-]*/[a-zA-Z0-9_.-]+#[1-9][0-9]*$")
]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
RunId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")]


class Stage(StrEnum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    WAITING_HUMAN = "waiting_human"
    DONE = "done"


STAGE_LABELS = {
    Stage.PLANNED: "未着手",
    Stage.IN_PROGRESS: "進行中",
    Stage.WAITING_HUMAN: "自分の対応待ち",
    Stage.DONE: "完了",
}


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue: IssueRef
    title: ShortText
    stage: Stage
    next_action: ShortText
    run_id: RunId | None = None
    revision: PositiveInt | None = None

    @property
    def issue_url(self) -> str:
        repository, number = self.issue.split("#")
        return f"https://github.com/{repository}/issues/{number}"


class Board(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    title: ShortText = "Kaggle 実験ボード"
    cards: list[Card]
    competitions: list[PublishedBrief] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique_issues(self) -> Self:
        if len({card.issue.lower() for card in self.cards}) != len(self.cards):
            raise ValueError("each Issue must appear only once")
        return self


def state_path(override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser().resolve()
    configured = os.getenv("KAGGLE_BOARD_STATE")
    if not configured or not (path := Path(configured).expanduser()).is_absolute():
        raise ValueError("set KAGGLE_BOARD_STATE to an absolute path or pass --state")
    return path.resolve()


def load_board(path: Path) -> Board:
    return Board.model_validate_json(path.read_text(encoding="utf-8"))


def write_atomic(path: Path, contents: str) -> None:
    stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(contents)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def set_card(path: Path, card: Card, expected_revision: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        board = load_board(path) if path.exists() else Board(cards=[])
        previous = next(
            (current for current in board.cards if current.issue.lower() == card.issue.lower()),
            None,
        )
        revision = (previous.revision or 1) if previous else 0
        if expected_revision is not None and expected_revision != revision:
            raise ValueError("Card changed. Read its current revision before retrying.")
        others = [current for current in board.cards if current.issue.lower() != card.issue.lower()]
        board.cards = [card.model_copy(update={"revision": revision + 1}), *others]
        write_atomic(path, board.model_dump_json(indent=2) + "\n")


def render(board: Board, template: Path | None = None, *, hosted: bool = False) -> str:
    source = template or files("kaggle_template").joinpath("task_board.html.j2")
    environment = Environment(
        autoescape=True, undefined=StrictUndefined, keep_trailing_newline=True
    )
    environment.policies["json.dumps_kwargs"] = {"ensure_ascii": False, "sort_keys": False}
    return environment.from_string(source.read_text(encoding="utf-8")).render(
        title=board.title,
        updated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        hosted=hosted,
        board_data=board.model_dump(mode="json"),
        standard_terms=STANDARD_TERMS,
        stage_labels={stage.value: label for stage, label in STAGE_LABELS.items()},
        columns=[
            {
                "key": stage.value,
                "label": label,
                "cards": [c for c in board.cards if c.stage == stage],
            }
            for stage, label in STAGE_LABELS.items()
        ],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Update or export a local Kaggle task board.")
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--state", type=Path, help="Board JSON (defaults to KAGGLE_BOARD_STATE)")
    storage.add_argument("--remote", action="store_true", help="Use the Worker API")
    commands = parser.add_subparsers(dest="command", required=True)
    update = commands.add_parser("set", help="Insert or replace an Issue card")
    update.add_argument("issue")
    update.add_argument("--title", required=True)
    update.add_argument("--stage", choices=[stage.value for stage in Stage], required=True)
    update.add_argument("--next-action", required=True)
    update.add_argument("--run-id")
    update.add_argument(
        "--expected-revision",
        type=int,
        help="Revision observed when reading the task, or 0 for a new Issue",
    )
    export = commands.add_parser("render", help="Export a standalone HTML snapshot")
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--template", type=Path)
    export.add_argument("--brief", type=Path, help="Include a competition brief in the snapshot")
    web_shell = commands.add_parser("web-shell", help="Build the HTML module for the Worker")
    web_shell.add_argument("--output", type=Path, required=True)
    web_shell.add_argument("--template", type=Path)
    args = parser.parse_args()

    try:
        path = None if args.remote or args.command == "web-shell" else state_path(args.state)
        if args.command == "set":
            expected = args.expected_revision
            if expected is not None and expected < 0:
                raise ValueError("--expected-revision must be nonnegative")
            card = Card(
                issue=args.issue,
                title=args.title,
                stage=args.stage,
                next_action=args.next_action,
                run_id=args.run_id,
            )
            if args.remote:
                if expected is None:
                    current = request_board(
                        "card?" + urlencode({"issue": card.issue}), allow_missing=True
                    )
                    expected = current["revision"] if current else 0
                precondition = ("If-Match", f'"{expected}"') if expected else ("If-None-Match", "*")
                request_board(
                    "card",
                    body=card.model_dump(mode="json", exclude={"revision"}),
                    precondition=precondition,
                )
            else:
                set_card(path, card, expected)
        else:
            output = args.output.resolve()
            if output == path or (args.template and output == args.template.resolve()):
                raise ValueError("output must differ from board state and template")
            if args.command == "web-shell":
                html = render(Board(cards=[]), args.template, hosted=True)
            else:
                board = (
                    Board.model_validate(request_board("board"))
                    if args.remote
                    else load_board(path)
                )
                if args.brief:
                    from kaggle_template.project import load

                    brief = load(args.brief)
                    board.competitions = [
                        PublishedBrief(brief=brief, gaps=brief.gaps()),
                        *(item for item in board.competitions if item.brief.slug != brief.slug),
                    ]
                html = render(board, args.template)
            output.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(output, html)
            print(output)
    except (OSError, ValueError, TemplateError) as error:
        parser.exit(1, f"kaggle-board: {error}\n")
