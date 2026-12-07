---
name: kaggle-experiment
description: Start research from a Kaggle competition URL, prepare an experiment Issue, or implement, review, and record an existing experiment.
---

1. For a competition URL, use `kaggle_competition_intake` or `uv run --locked --no-default-groups --extra kaggle kaggle-intake <url>`. Confirm rules and metric on Kaggle. For prior art, use `kaggle_solutions_search` to select a few relevant source links from Kaggle Solutions, then read the original write-ups or notebooks. Record the applicable idea and original URL, and draft the Issue using `../../../docs/competition-start.md`.
2. For an existing Issue (`owner/repo#number`), use `gh issue view` with the relevant fields. Use `board_issue` for its latest handoff and `board_summary` for board-wide status.
3. Preserve the Issue's baseline, dataset key, split, metric, and acceptance criteria. Flag gaps that would change the comparison. Use a separate worktree and commit before handing off a review or running a remote experiment.
4. Generate cross-agent review context with `kaggle-handoff`. Use a single independent reviewer only when the change warrants it. Pass the exact revisions and short evidence refs. Use `../../../docs/agent-workflow.md` for the review checklist.
5. When a milestone changes the next action, update the configured board with `uv run --locked kaggle-board --remote set` or `uv run --locked kaggle-board set` for a local board. Keep verified comparisons and decisions in the Issue. Treat Kaggle submissions, GPU rental actions, and GitHub writes as separately authorized operations.
