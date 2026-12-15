CREATE TABLE IF NOT EXISTS information_versions (
    version_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    revision INTEGER NOT NULL CHECK (revision >= 0),
    snapshot TEXT NOT NULL,
    digest TEXT NOT NULL,
    UNIQUE (document_id, version_number)
);
CREATE TABLE IF NOT EXISTS information_history (
    version_id TEXT NOT NULL REFERENCES information_versions(version_id),
    revision INTEGER NOT NULL CHECK (revision >= 0),
    snapshot TEXT NOT NULL,
    digest TEXT NOT NULL,
    event_json TEXT NOT NULL,
    event_digest TEXT NOT NULL,
    PRIMARY KEY (version_id, revision)
);
