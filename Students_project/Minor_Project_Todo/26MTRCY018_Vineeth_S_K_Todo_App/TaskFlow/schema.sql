CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS task (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 title TEXT NOT NULL, project TEXT NOT NULL, notes TEXT NOT NULL,
 priority TEXT NOT NULL CHECK(priority IN ('High','Medium','Low')),
 state TEXT NOT NULL CHECK(state IN ('To do','In progress','Done')),
 due TEXT, cadence INTEGER NOT NULL CHECK(cadence IN (0,1,7)),
 checklist TEXT NOT NULL, previous INTEGER UNIQUE,
 deleted INTEGER DEFAULT 0, revision INTEGER DEFAULT 1,
 created TEXT NOT NULL, finished TEXT
);
CREATE INDEX IF NOT EXISTS task_view ON task(deleted,state,due);
