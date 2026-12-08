import json
import sqlite3
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from kaggle_template.board import Card, Stage, load_board, set_card
from kaggle_template.deploy import deployment_config
from kaggle_template.domain import CompetitionBrief, starter

ROOT = Path(__file__).resolve().parents[1]


def test_brief_distinguishes_discovery_links_from_reviewed_evidence():
    data = json.loads((ROOT / "examples/titanic.json").read_text())
    assert not CompetitionBrief.model_validate(data).gaps()
    data["metric"]["sources"] = ["solutions"]
    data["sources"][-1]["finding"] = "Contains candidate links."
    assert CompetitionBrief.model_validate(data).gaps() == ["metric.evidence"]
    data["metric"]["sources"] = ["unknown"]
    with pytest.raises(ValidationError, match="source ID"):
        CompetitionBrief.model_validate(data)


def test_builtin_term_definition_is_reserved():
    data = starter("test").model_dump()
    data["glossary"] = [
        {"name": "cv", "meaning": "Custom definition", "usage": "custom", "sources": ["overview"]}
    ]
    with pytest.raises(ValidationError, match="already have a definition"):
        CompetitionBrief.model_validate(data)


def test_stale_update_preserves_waiting_status(tmp_path):
    state = tmp_path / "board.json"
    card = Card(issue="org/repo#1", title="Baseline", stage=Stage.PLANNED, next_action="Run")
    set_card(state, card, expected_revision=0)
    set_card(state, card.model_copy(update={"stage": Stage.WAITING_HUMAN}), expected_revision=1)
    with pytest.raises(ValueError, match="Card changed"):
        set_card(state, card, expected_revision=1)
    assert load_board(state).cards[0].stage == Stage.WAITING_HUMAN


def test_d1_migration_preserves_existing_issue():
    initial, upgrade = sorted((ROOT / "worker/migrations").glob("*.sql"))
    with sqlite3.connect(":memory:") as db:
        db.executescript(initial.read_text())
        db.execute(
            "INSERT INTO cards (issue, title, stage, next_action) VALUES ('org/repo#1', 'Compare', 'waiting_human', 'Review CV')"
        )
        db.executescript(upgrade.read_text())
        assert db.execute("SELECT stage, next_action, revision FROM cards").fetchone() == (
            "waiting_human",
            "Review CV",
            1,
        )


def test_production_config_uses_its_own_d1_and_requires_aud_for_url():
    local = tomllib.loads((ROOT / "wrangler.toml").read_text())
    local_id = local["d1_databases"][0]["database_id"]
    account = "1" * 32
    d1 = "12345678-abcd-4321-8432-89abcdef0123"
    with pytest.raises(ValueError, match="production D1"):
        deployment_config(local, account, local_id, None)
    private = deployment_config(local, account, d1, None)
    assert not private["workers_dev"]
    aud = "a" * 64
    protected = deployment_config(local, account, d1, aud)
    assert protected["workers_dev"] and not protected["preview_urls"]
    assert "access" not in protected
    assert protected["vars"]["BOARD_ACCESS_AUD"] == aud
    assert protected["d1_databases"][0]["database_id"] == d1
