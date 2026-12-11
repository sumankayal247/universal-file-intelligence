CREATE TABLE scan_roots (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE
);

CREATE TABLE scan_jobs (
    id INTEGER PRIMARY KEY,
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'running', 'paused', 'cancelled', 'completed', 'failed')
    ),
    created_at TEXT NOT NULL
);
