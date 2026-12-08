"""Deploy the board using a production config separate from Wrangler's local defaults."""

import argparse
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, build_opener
from uuid import UUID

from kaggle_template.board import Board, write_atomic
from kaggle_template.board_client import NoRedirect, request_board

LOCAL_CONFIG = Path("wrangler.toml")
PRODUCTION_CONFIG = Path(".wrangler.board-production.json")


def deployment_config(
    local: dict, account_id: str, database_id: str, access_aud: str | None
) -> dict:
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account_id) or int(account_id, 16) == 0:
        raise ValueError("supply the Cloudflare account ID (32 hexadecimal characters)")
    db_id = UUID(database_id)
    database = dict(local["d1_databases"][0])
    if not db_id.int or db_id == UUID(database["database_id"]):
        raise ValueError("supply the UUID of the production D1 database")
    if access_aud is not None and not re.fullmatch(r"[a-fA-F0-9]{64}", access_aud):
        raise ValueError("supply the Access application AUD (64 hexadecimal characters)")
    database["database_id"] = str(db_id)
    config = {key: local[key] for key in ("name", "main", "compatibility_date", "build")}
    config.update(
        account_id=account_id,
        d1_databases=[database],
        workers_dev=access_aud is not None,
        preview_urls=False,
        vars={"BOARD_ACCESS_AUD": access_aud} if access_aud else {},
    )
    return config


def load_config() -> dict:
    with LOCAL_CONFIG.open("rb") as stream:
        local = tomllib.load(stream)
    published = json.loads(PRODUCTION_CONFIG.read_text(encoding="utf-8"))
    # Rebuild with the current build settings while preserving the chosen production targets.
    return deployment_config(
        local,
        published["account_id"],
        published["d1_databases"][0]["database_id"],
        published.get("vars", {}).get("BOARD_ACCESS_AUD"),
    )


def wrangler(*args: str) -> None:
    subprocess.run(
        ["npm", "exec", "--", "wrangler", *args, "--config", str(PRODUCTION_CONFIG)],
        check=True,
    )


def check_access(config: dict, url: str) -> None:
    base = urlsplit(url)
    aud = config["vars"].get("BOARD_ACCESS_AUD")
    if not aud:
        raise ValueError("configure the Access application AUD before checking the board")
    if (
        base.scheme != "https"
        or not re.fullmatch(rf"{re.escape(config['name'])}\.[a-z0-9-]+\.workers\.dev", base.netloc)
        or base.path not in {"", "/"}
        or base.query
        or base.fragment
    ):
        raise ValueError("use the HTTPS workers.dev origin for this board")

    opener = build_opener(NoRedirect())
    for path in ("/", "/api/v1/board"):
        request = Request(
            url.rstrip("/") + path,
            headers={"Accept": "text/html", "User-Agent": "Mozilla/5.0"},
        )
        try:
            with opener.open(request, timeout=15) as response:
                status = response.status
        except HTTPError as error:
            with error:
                status = error.code
                location = urlsplit(error.headers.get("Location", ""))
                if (
                    status == 302
                    and location.scheme == "https"
                    and location.netloc.endswith(".cloudflareaccess.com")
                    and location.path.startswith("/cdn-cgi/access/login/")
                    and parse_qs(location.query).get("kid") == [aud]
                ):
                    continue
        raise ValueError(f"{path} did not redirect to the configured Access app (HTTP {status})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Configure and deploy the Cloudflare task board.")
    commands = parser.add_subparsers(dest="command", required=True)
    configure = commands.add_parser("configure", help="Write the production Wrangler configuration")
    configure.add_argument("--account-id", required=True)
    configure.add_argument("--database-id", required=True)
    configure.add_argument(
        "--access-aud", help="Enable workers.dev with this Access application's audience"
    )
    commands.add_parser("plan", help="Build the Worker and show its production configuration")
    commands.add_parser("apply", help="Build, apply D1 migrations, and deploy the Worker")
    commands.add_parser(
        "verify", help="Read the board using the configured Access service credentials"
    )
    access = commands.add_parser("check-access", help="Verify the unauthenticated Access redirect")
    access.add_argument("--url", required=True)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            Board.model_validate(request_board("board"))
            print("Board API and D1 are reachable with the configured credentials.")
            return
        if args.command == "check-access":
            check_access(load_config(), args.url)
            print(
                "Unauthenticated requests to the board and its API require the configured Access app."
            )
            return
        if args.command == "configure":
            with LOCAL_CONFIG.open("rb") as stream:
                local = tomllib.load(stream)
            config = deployment_config(local, args.account_id, args.database_id, args.access_aud)
        else:
            config = load_config()
        override = os.getenv("CLOUDFLARE_ACCOUNT_ID")
        if override and override.casefold() != config["account_id"].casefold():
            raise ValueError("CLOUDFLARE_ACCOUNT_ID differs from the configured account")
        write_atomic(PRODUCTION_CONFIG, json.dumps(config, indent=2) + "\n")
        print(
            f"{config['name']} / D1 {config['d1_databases'][0]['database_id']} / workers.dev {'enabled with Access' if config['workers_dev'] else 'disabled'}",
            flush=True,
        )
        if args.command == "configure":
            return
        wrangler("deploy", "--dry-run", "--outdir", ".wrangler/production-build")
        if args.command == "apply":
            wrangler("d1", "migrations", "apply", config["d1_databases"][0]["binding"], "--remote")
            wrangler("deploy")
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        parser.exit(1, f"kaggle-board-deploy: {error}\n")
