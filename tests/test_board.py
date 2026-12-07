from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from kaggle_template.board import Board, Card, Stage, load_board, render, set_card


def test_same_issue_moves_to_new_stage(tmp_path):
    path = tmp_path / "board.json"
    set_card(
        path, Card(issue="org/repo#1", title="Baseline", stage=Stage.PLANNED, next_action="Run")
    )
    set_card(
        path,
        Card(
            issue="Org/Repo#1",
            title="Baseline",
            stage=Stage.WAITING_HUMAN,
            next_action="Review CV",
            run_id="issue1-a",
        ),
    )
    (card,) = load_board(path).cards
    assert (card.stage, card.run_id) == (Stage.WAITING_HUMAN, "issue1-a")


def test_concurrent_updates_preserve_different_issues(tmp_path):
    path = tmp_path / "board.json"

    def write(number):
        card = Card(
            issue=f"org/repo#{number}",
            title="Experiment",
            stage=Stage.PLANNED,
            next_action="Check split",
        )
        set_card(path, card)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write, range(1, 13)))

    assert {card.issue for card in load_board(path).cards} == {
        f"org/repo#{number}" for number in range(1, 13)
    }


def test_default_and_custom_html_escape_card_text(tmp_path):
    card = Card(
        issue="org/repo#2",
        title="<script>alert(1)</script>",
        stage=Stage.IN_PROGRESS,
        next_action="Compare",
    )
    board = Board(cards=[card])
    custom_template = tmp_path / "custom.j2"
    custom_template.write_text("{{ columns[1].cards[0].title }}", encoding="utf-8")
    html = render(board)
    assert 'href="https://github.com/org/repo/issues/2"' in html
    assert "<script>" not in html
    assert render(board, custom_template) == "&lt;script&gt;alert(1)&lt;/script&gt;"


def test_invalid_issue_reference_is_rejected():
    with pytest.raises(ValidationError, match="pattern"):
        Card(
            issue="https://example.com/#4", title="Invalid", stage=Stage.PLANNED, next_action="Run"
        )
