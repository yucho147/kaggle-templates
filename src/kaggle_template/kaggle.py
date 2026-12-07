"""The shared Kaggle CLI adapter for competition intake and research."""

import argparse
import os
import re
import subprocess
import sys
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel

SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
OUTPUT_LIMIT = 6000
NEXT_PAGE = re.compile(r"^Next Page Token[ \t]*[:=][ \t]*(\S+)[ \t]*$", re.M | re.I)


class KaggleResult(BaseModel):
    status: Literal["ok", "cli_error", "timeout", "process_error"]
    source_url: str
    output: str = ""
    error: str | None = None
    truncated: bool = False
    next_page_token: str | None = None


class CompetitionIntake(BaseModel):
    competition: str
    links: dict[str, str]
    files: KaggleResult


def competition_slug(value: str) -> str:
    if value.startswith("https://"):
        url = urlsplit(value)
        parts = url.path.strip("/").split("/")
        if url.netloc not in {"kaggle.com", "www.kaggle.com"} or parts[:1] != ["competitions"]:
            raise ValueError("Expected a Kaggle competition URL or slug")
        value = parts[1] if len(parts) > 1 else ""
    if not SLUG.fullmatch(value):
        raise ValueError("Expected a Kaggle competition slug")
    return value


def competition_url(slug: str) -> str:
    return f"https://www.kaggle.com/competitions/{slug}"


def redact(value: str) -> str:
    for name in ("KAGGLE_API_TOKEN", "KAGGLE_KEY"):
        secret = os.getenv(name)
        if secret:
            value = value.replace(secret, "[REDACTED]")
    return value


def run_kaggle(args: list[str], source_url: str, *, timeout: int = 45) -> KaggleResult:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "kaggle", *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return KaggleResult(status="timeout", source_url=source_url, error="Kaggle CLI timed out")
    except OSError:
        return KaggleResult(
            status="process_error", source_url=source_url, error="Could not start Kaggle CLI"
        )

    output = redact(result.stdout).strip()
    stderr = redact(result.stderr).strip()
    if result.returncode:
        detail = stderr or output or f"Kaggle CLI exited with status {result.returncode}"
        if detail.startswith("Traceback "):
            detail = detail.splitlines()[-1]
        return KaggleResult(status="cli_error", source_url=source_url, error=detail[-1200:])
    pagination = NEXT_PAGE.search(output) or NEXT_PAGE.search(stderr)
    output = NEXT_PAGE.sub("", output).strip()
    return KaggleResult(
        status="ok",
        source_url=source_url,
        output=output[:OUTPUT_LIMIT],
        truncated=len(output) > OUTPUT_LIMIT,
        next_page_token=pagination[1] if pagination else None,
    )


def competition_intake(
    competition: str, *, page_size: int = 15, page_token: str | None = None
) -> CompetitionIntake:
    slug = competition_slug(competition)
    base = competition_url(slug)
    links = {
        "overview": f"{base}/overview",
        "evaluation": f"{base}/overview/evaluation",
        "rules": f"{base}/rules",
        "data": f"{base}/data",
        "discussion": f"{base}/discussion",
        "solution_index": "https://kaggle.farid.one/",
    }
    args = ["competitions", "files", slug, "--csv", f"--page-size={page_size}"]
    if page_token:
        args.append(f"--page-token={page_token}")
    return CompetitionIntake(competition=slug, links=links, files=run_kaggle(args, links["data"]))


def notebook_search(
    competition: str, *, query: str | None, page: int, page_size: int
) -> KaggleResult:
    slug = competition_slug(competition)
    args = ["kernels", "list", f"--competition={slug}", f"--page={page}"]
    if query:
        args.append(f"--search={query}")
    return run_kaggle([*args, f"--page-size={page_size}", "--csv"], f"{competition_url(slug)}/code")


def discussions(
    competition: str, *, topic_id: int | None, sort: str, page_size: int, page_token: str | None
) -> KaggleResult:
    slug = competition_slug(competition)
    url = f"{competition_url(slug)}/discussion"
    args = ["competitions", "topics"]
    if topic_id is None:
        args += ["list", slug, f"--sort-by={sort}", "--csv"]
    else:
        args += ["show", f"{slug}/{topic_id}", f"--page-size={page_size}"]
        url += f"/{topic_id}"
    if page_token:
        args.append(f"--page-token={page_token}")
    return run_kaggle(args, url)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Get official Kaggle links and a sample file list."
    )
    parser.add_argument("competition", help="Kaggle competition slug or HTTPS URL")
    args = parser.parse_args()
    try:
        result = competition_intake(args.competition)
    except ValueError as error:
        parser.error(str(error))
    print(result.model_dump_json(indent=2, exclude_none=True))
    if result.files.status != "ok":
        raise SystemExit(1)
