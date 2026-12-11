-- A hash is valid only while the file still has this size, times and identity.
CREATE TABLE file_hashes (
    root_id INTEGER NOT NULL REFERENCES scan_roots (id),
    path BLOB NOT NULL,
    algorithm TEXT NOT NULL,
    digest TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    ctime_ns INTEGER NOT NULL,
    dev TEXT NOT NULL,
    ino TEXT NOT NULL,
    PRIMARY KEY (root_id, path, algorithm)
);

CREATE INDEX entries_by_size ON entries (size) WHERE kind = 'file';
