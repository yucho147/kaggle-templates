# Kaggle Experiment Template

Run Python through `uv run --locked`. The hosted task board stores cards in Cloudflare D1. GitHub Issues own experiment decisions and comparisons.

Claude Code owns experiment implementation, testing, and execution by default. Codex prepares Issues and reviews committed changes. Follow an explicit user assignment when it overrides the default.

## Directory Structure

- `.agents/skills/kaggle-experiment/SKILL.md` routes competition intake and Issue handoffs.
- `docs/agent-workflow.md` defines cross-agent review and task board operations.
- `src/kaggle_template/` contains the board, HTML template, and read-only board and Kaggle MCP adapters.
- `worker/` contains the HTTP API and D1 migrations.

## Code Style

- Pass data and output directories explicitly. Keep data, run outputs, board state, and credentials outside worktrees.
- Validate inputs at CLI, file, and MCP boundaries. Keep transport failures distinct from training failures.
- Keep experiment comparisons pinned to the commit, dataset, split, seed, and metric definition. Preserve stored schema compatibility when extending interfaces.
- Use established ML terminology in code, Issues, and reports. Define project-specific terms in `competition.json` with a source. Use `uv run --locked kaggle-project glossary <term>` for individual lookups.

## Testing

Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `uv run --locked pytest -q`.

## Documentation Maintenance

Update the task board contract in `docs/agent-workflow.md` and `examples/board.json` when changing stored fields or stages.
