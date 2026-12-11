-- What each file is and says. Valid while size, times, identity and version are unchanged.
CREATE TABLE file_info (
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    path BLOB NOT NULL,
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    kind TEXT NOT NULL,
    mismatch INTEGER NOT NULL,
    meta TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    ctime_ns INTEGER NOT NULL,
    dev TEXT NOT NULL,
    ino TEXT NOT NULL,
    PRIMARY KEY (root_id, path)
);

CREATE TABLE file_text (
    id INTEGER PRIMARY KEY,
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    path BLOB NOT NULL,
    content TEXT NOT NULL,
    UNIQUE (root_id, path)
);
