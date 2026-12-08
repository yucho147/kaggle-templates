---
name: kaggle-experiment
description: Start research from a Kaggle competition URL, prepare an experiment Issue, or implement, review, and record an existing experiment.
---

1. For a competition URL, load `competition.json` or create it with `uv run --locked kaggle-project init <url> --repo <owner/repo>`. Use the Kaggle MCP or `kaggle-project research` to find source material. Read the official evaluation and rules, record findings in the brief, and run `kaggle-project check --require-ready` before drafting an experiment. Follow original write-ups or notebooks from the solution index. Leave unverified claims as questions. See `../../../docs/competition-start.md`.
2. For an existing Issue (`owner/repo#number`), use `gh issue view` with the relevant fields. Use `board_issue` for its latest handoff and `board_summary` for board-wide status.
3. Preserve the Issue's baseline, dataset key, split, metric, and acceptance criteria. Flag gaps that would change the comparison. Use a separate worktree and commit before handing off a review or running a remote experiment.
4. Generate cross-agent review context with `kaggle-handoff`. Use a single independent reviewer only when the change warrants it. Pass the exact revisions and short evidence refs. Use `../../../docs/agent-workflow.md` for the review checklist.
5. When a milestone changes the next action, update the configured board with `uv run --locked kaggle-board --remote set` or `uv run --locked kaggle-board set` for a local board. Pass the revision read before beginning work as `--expected-revision`, using 0 for a new card. Keep verified comparisons and decisions in the Issue. Treat Kaggle submissions, GPU rental actions, and GitHub writes as separately authorized operations.
