import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from kaggle_template.kaggle import (
    competition_slug,
    competition_url,
    discussions,
    notebook_search,
    run_kaggle,
)
from kaggle_template.solutions import search_solutions

NOTEBOOK = r"[A-Za-z0-9][A-Za-z0-9_-]*/[A-Za-z0-9][A-Za-z0-9_-]*"


def notebook_ref(value: str, *, version_allowed: bool = False) -> str:
    pattern = NOTEBOOK + (r"(?:/[1-9][0-9]*)?" if version_allowed else "")
    if not re.fullmatch(pattern, value):
        raise ValueError("expected owner/notebook and, for pull, an optional /version")
    return value


def submission_command(args) -> tuple[list[str], str | None]:
    slug = competition_slug(args.competition)
    command = ["competitions", "submit", slug, f"--message={args.message}"]
    if args.kernel:
        if not args.version or args.version < 1 or Path(args.file).name != args.file:
            raise ValueError("code submission needs --version and the Notebook output filename")
        ref = notebook_ref(args.kernel)
        return [
            *command,
            f"--kernel={ref}",
            f"--version={args.version}",
            f"--file={args.file}",
        ], None
    if args.version is not None:
        raise ValueError("--version requires --kernel")
    submission = Path(args.file).resolve()
    if not submission.is_file():
        raise ValueError(f"submission file is missing: {submission}")
    with submission.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    return [*command, f"--file={submission}"], checksum


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Repeatable Kaggle research and submission commands."
    )
    commands = parser.add_subparsers(dest="action", required=True)
    discussion = commands.add_parser("discussion")
    discussion.add_argument("competition")
    discussion.add_argument("--topic-id", type=int)
    discussion.add_argument("--sort", choices=["top", "hot", "recent"], default="top")
    discussion.add_argument("--page-token")
    code = commands.add_parser("code")
    code.add_argument("competition")
    code.add_argument("--query")
    code.add_argument("--page", type=int, default=1)
    pull = commands.add_parser("pull")
    pull.add_argument("notebook")
    pull.add_argument("--output-dir", type=Path, required=True)
    solutions = commands.add_parser("solutions")
    solutions.add_argument("query")
    submissions = commands.add_parser("submissions")
    submissions.add_argument("competition")
    submit = commands.add_parser("submit")
    submit.add_argument("competition")
    submit.add_argument("--file", required=True)
    submit.add_argument("--message", required=True)
    submit.add_argument("--kernel")
    submit.add_argument("--version", type=int)
    submit.add_argument("--execute", action="store_true", help="send the submission to Kaggle")
    args = parser.parse_args()

    try:
        match args.action:
            case "discussion":
                if args.topic_id is not None and args.topic_id < 1:
                    raise ValueError("topic ID must be positive")
                result = discussions(
                    args.competition,
                    topic_id=args.topic_id,
                    sort=args.sort,
                    page_size=10,
                    page_token=args.page_token,
                )
            case "code":
                if args.page < 1:
                    raise ValueError("page must be positive")
                result = notebook_search(
                    args.competition, query=args.query, page=args.page, page_size=10
                )
            case "solutions":
                print(search_solutions(args.query).model_dump_json(indent=2))
                return
            case "pull":
                ref = notebook_ref(args.notebook, version_allowed=True)
                destination = args.output_dir.resolve()
                destination.mkdir(parents=True, exist_ok=False)
                with TemporaryDirectory(dir=destination) as temp:
                    result = run_kaggle(
                        ["kernels", "pull", ref, f"--path={temp}", "--metadata"],
                        f"https://www.kaggle.com/code/{ref}",
                        timeout=120,
                    )
                    if result.status == "ok":
                        for path in Path(temp).iterdir():
                            path.rename(destination / path.name)
                        result.output = f"Notebook saved to {destination}"
            case "submissions":
                slug = competition_slug(args.competition)
                result = run_kaggle(
                    ["competitions", "submissions", slug, "--csv"],
                    f"{competition_url(slug)}/submissions",
                )
            case "submit":
                command, checksum = submission_command(args)
                if not args.execute:
                    print(
                        json.dumps(
                            {
                                "mode": "preview",
                                "argv": ["kaggle", *command],
                                "file_sha256": checksum,
                            },
                            indent=2,
                        )
                    )
                    return
                result = run_kaggle(
                    command,
                    f"{competition_url(competition_slug(args.competition))}/submissions",
                    timeout=120,
                )
    except (OSError, ValueError) as error:
        parser.exit(1, f"kaggle-ops: {error}\n")
    print(result.model_dump_json(indent=2, exclude_none=True))
    if result.status != "ok":
        raise SystemExit(1)
