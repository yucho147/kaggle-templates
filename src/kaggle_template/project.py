import argparse
import json
from pathlib import Path

from kaggle_template.board_client import request_board
from kaggle_template.domain import STANDARD_TERMS, CompetitionBrief, PublishedBrief, starter
from kaggle_template.kaggle import competition_slug


def load(path: Path) -> CompetitionBrief:
    return CompetitionBrief.model_validate_json(path.read_text(encoding="utf-8"))


def lookup_term(name: str, path: Path) -> dict:
    normalized = name.strip().casefold()
    for standard, definition in STANDARD_TERMS.items():
        if standard.casefold() == normalized:
            return {"name": standard, "meaning": definition, "usage": "standard"}
    if path.is_file():
        brief = load(path)
        for term in brief.glossary:
            if term.name.casefold() == normalized:
                return term.model_dump()
    raise ValueError(f"glossary term not found: {name}")


def research(brief: CompetitionBrief) -> dict:
    from kaggle_template.kaggle import competition_intake
    from kaggle_template.solutions import search_solutions

    data = competition_intake(brief.slug).files.model_dump(exclude_none=True)
    try:
        solutions = search_solutions(brief.slug).model_dump()
    except ValueError as error:
        solutions = {"error": str(error)}
    return {
        "slug": brief.slug,
        "official_sources": [
            source.model_dump() for source in brief.sources if source.kind == "official"
        ],
        "file_listing": data,
        "solution_candidates": solutions,
        "questions_to_answer": brief.gaps(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize, research and verify a competition brief."
    )
    parser.add_argument("--brief", type=Path, default=Path("competition.json"))
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("competition")
    init.add_argument("--repo")
    commands.add_parser("research")
    check = commands.add_parser("check")
    check.add_argument("--require-ready", action="store_true")
    commands.add_parser("publish")
    commands.add_parser("schema")
    glossary = commands.add_parser("glossary", help="Look up the definition of a single term")
    glossary.add_argument("term")
    args = parser.parse_args()
    try:
        if args.command == "schema":
            print(json.dumps(CompetitionBrief.model_json_schema(), ensure_ascii=False, indent=2))
            return
        if args.command == "glossary":
            print(json.dumps(lookup_term(args.term, args.brief), ensure_ascii=False))
            return
        if args.command == "init":
            brief = starter(competition_slug(args.competition).lower(), args.repo)
            args.brief.parent.mkdir(parents=True, exist_ok=True)
            with args.brief.open("x", encoding="utf-8") as target:
                target.write(brief.model_dump_json(indent=2) + "\n")
        else:
            brief = load(args.brief)
        if args.command == "research":
            print(json.dumps(research(brief), ensure_ascii=False, indent=2))
            return
        publication = PublishedBrief(brief=brief, gaps=brief.gaps())
        if args.command == "publish":
            request_board("brief", body=publication.model_dump(mode="json"))
        print(
            json.dumps(
                {
                    "brief": str(args.brief),
                    "slug": brief.slug,
                    "ready": not publication.gaps,
                    "gaps": publication.gaps,
                    "published": args.command == "publish",
                },
                ensure_ascii=False,
            )
        )
        if args.command == "check" and args.require_ready and publication.gaps:
            raise SystemExit(2)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"kaggle-project: {error}\n")
