ALTER TABLE cards ADD COLUMN revision INTEGER NOT NULL DEFAULT 1;

CREATE TABLE competition_briefs (
    slug TEXT PRIMARY KEY,
    publication TEXT NOT NULL CHECK (json_valid(publication)),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
