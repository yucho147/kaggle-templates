CREATE TABLE cards (
    issue TEXT PRIMARY KEY COLLATE NOCASE,
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 240),
    stage TEXT NOT NULL CHECK (stage IN ('planned', 'in_progress', 'waiting_human', 'done')),
    next_action TEXT NOT NULL CHECK (length(next_action) BETWEEN 1 AND 240),
    run_id TEXT CHECK (run_id IS NULL OR length(run_id) BETWEEN 1 AND 64),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX cards_by_stage ON cards (stage, updated_at DESC, issue);
