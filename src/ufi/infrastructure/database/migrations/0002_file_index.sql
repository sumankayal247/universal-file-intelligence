-- Paths are stored as bytes, so names that are not valid UTF-8 survive.
ALTER TABLE scan_jobs ADD COLUMN cross_mounts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE scan_jobs ADD COLUMN added INTEGER NOT NULL DEFAULT 0;
ALTER TABLE scan_jobs ADD COLUMN changed INTEGER NOT NULL DEFAULT 0;
ALTER TABLE scan_jobs ADD COLUMN removed INTEGER NOT NULL DEFAULT 0;
ALTER TABLE scan_jobs ADD COLUMN finished_at TEXT;

CREATE TABLE entries (
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    path BLOB NOT NULL,
    parent BLOB NOT NULL,
    name BLOB NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('file', 'dir', 'link', 'other')),
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    mtime_suspect INTEGER NOT NULL,
    dev TEXT NOT NULL,
    ino TEXT NOT NULL,
    hidden INTEGER NOT NULL,
    seen_job INTEGER NOT NULL, -- the scan that last saw this entry
    PRIMARY KEY (root_id, path)
);

CREATE INDEX entries_by_parent ON entries (root_id, parent);

CREATE TABLE scan_queue (
    seq INTEGER PRIMARY KEY,
    job_id INTEGER NOT NULL REFERENCES scan_jobs (id),
    path BLOB NOT NULL,
    UNIQUE (job_id, path)
);

CREATE INDEX scan_queue_in_order ON scan_queue (job_id, seq);

CREATE TABLE scan_visited (
    job_id INTEGER NOT NULL REFERENCES scan_jobs (id),
    dev TEXT NOT NULL,
    ino TEXT NOT NULL,
    PRIMARY KEY (job_id, dev, ino)
);

CREATE TABLE scan_errors (
    job_id INTEGER NOT NULL REFERENCES scan_jobs (id),
    path BLOB NOT NULL,
    reason TEXT NOT NULL
);
