import argparse
import json
import re
import subprocess


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a compact Claude Code / Codex review handoff."
    )
    parser.add_argument("--issue", required=True)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--evidence", action="append", default=[])
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+#[1-9][0-9]*", args.issue):
        parser.error("expected --issue owner/repo#number")
    if (
        len(args.scope) > 400
        or len(args.evidence) > 5
        or any(len(item) > 200 for item in args.evidence)
    ):
        parser.error("keep the scope under 400 characters and pass up to five short evidence refs")
    try:
        if git("status", "--porcelain"):
            raise ValueError("commit the changes in the handoff before creating it")
        head = git("rev-parse", "HEAD")
        base = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
        merge_base = git("merge-base", base, head)
        if merge_base == head:
            raise ValueError("HEAD contains no changes relative to the selected base")
        handoff = {
            "issue": args.issue,
            "worktree": git("rev-parse", "--show-toplevel"),
            "base": base,
            "head": head,
            "scope": args.scope,
            "evidence": args.evidence,
        }
    except (OSError, ValueError) as error:
        parser.exit(1, f"kaggle-handoff: {error}\n")
    print(json.dumps(handoff, ensure_ascii=False, indent=2))
