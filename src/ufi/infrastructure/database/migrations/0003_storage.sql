-- Totals per folder, rebuilt after a scan; hard links are counted once.
CREATE TABLE dir_totals (
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    path BLOB NOT NULL,
    size INTEGER NOT NULL,
    files INTEGER NOT NULL,
    PRIMARY KEY (root_id, path)
);

CREATE INDEX entries_by_file ON entries (root_id, dev, ino, path);

CREATE TABLE snapshots (
    id INTEGER PRIMARY KEY,
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    job_id INTEGER NOT NULL REFERENCES scan_jobs (id),
    taken_at TEXT NOT NULL,
    size INTEGER NOT NULL,
    files INTEGER NOT NULL
);

CREATE TABLE snapshot_categories (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots (id),
    category TEXT NOT NULL,
    size INTEGER NOT NULL,
    files INTEGER NOT NULL
);
