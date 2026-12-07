---
name: kaggle-experiment
description: Work on a Kaggle experiment Issue, prepare an implementation or review handoff, or record its outcome on the task board.
---

1. Start with the Issue ref (`owner/repo#number`). Read the Issue with `gh issue view` and select only the fields relevant to the request. Use `board_issue` for the latest handoff when the MCP tool is available. Use `board_summary` for a board-wide status question.
2. Preserve the Issue's baseline, dataset key, split, metric, and acceptance criteria. Flag a missing condition when it would change how results are compared. Use a separate worktree for implementation and commit before handing off a review or running a remote experiment.
3. For delegation or cross-agent review, pass the short handoff and use the review criteria in `../../../docs/agent-workflow.md`. Keep one agent responsible for edits to each worktree.
4. When a milestone changes the next action, update the corresponding board card with `uv run --locked kaggle-board --remote set` for the configured Worker, or `uv run --locked kaggle-board set` for a local board. Keep verified comparisons and decisions in the Issue. Treat Kaggle submissions, GPU rental actions, and GitHub writes as separately authorized operations.
