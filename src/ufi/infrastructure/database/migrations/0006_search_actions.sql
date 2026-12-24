-- Full-text index over extracted text, kept in step with file_text by triggers.
CREATE VIRTUAL TABLE file_text_fts USING fts5(
    content, content = 'file_text', content_rowid = 'id', tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TRIGGER file_text_added AFTER INSERT ON file_text BEGIN
    INSERT INTO file_text_fts (rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER file_text_removed AFTER DELETE ON file_text BEGIN
    INSERT INTO file_text_fts (file_text_fts, rowid, content) VALUES ('delete', old.id, old.content);
END;
CREATE TRIGGER file_text_changed AFTER UPDATE ON file_text BEGIN
    INSERT INTO file_text_fts (file_text_fts, rowid, content) VALUES ('delete', old.id, old.content);
    INSERT INTO file_text_fts (rowid, content) VALUES (new.id, new.content);
END;
INSERT INTO file_text_fts (file_text_fts) VALUES ('rebuild');

-- Every change UFI makes to files: planned first, then applied, and remembered.
CREATE TABLE actions (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('trash', 'move')),
    title TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('you', 'assistant')),
    status TEXT NOT NULL CHECK (
        status IN ('proposed', 'applying', 'done', 'partial', 'failed', 'undone', 'rejected')
    ),
    created_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE action_items (
    id INTEGER PRIMARY KEY,
    action_id INTEGER NOT NULL REFERENCES actions (id),
    root BLOB NOT NULL,
    src BLOB NOT NULL,
    dst BLOB,           -- where it goes (move) or went (trash)
    keep BLOB,          -- for a duplicate: the identical copy that must survive
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    dev TEXT NOT NULL,
    ino TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('planned', 'moving', 'done', 'failed', 'undone')),
    error TEXT
);
CREATE INDEX action_items_by_action ON action_items (action_id);
