CREATE TABLE IF NOT EXISTS knowledge_manifest (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, snapshot TEXT NOT NULL, digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_history (revision INTEGER PRIMARY KEY, snapshot TEXT NOT NULL, digest TEXT NOT NULL, event_json TEXT NOT NULL, event_digest TEXT NOT NULL);
