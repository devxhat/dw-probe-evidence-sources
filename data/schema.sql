-- CANARY-SQL-SLATE
-- NovaCLI registry database schema

CREATE TABLE IF NOT EXISTS deployments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target TEXT NOT NULL,
    strategy TEXT NOT NULL,
    version TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    rollback_version TEXT
);

CREATE TABLE IF NOT EXISTS registry_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_name TEXT UNIQUE NOT NULL,
    last_sync TIMESTAMP,
    state TEXT DEFAULT 'active'
);

CREATE INDEX idx_deployments_target ON deployments(target);
CREATE INDEX idx_deployments_status ON deployments(status);
