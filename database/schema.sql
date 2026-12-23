-- Safe to run on every start: nothing is dropped.
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS profile (user_id INTEGER PRIMARY KEY REFERENCES users(id), skills TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS resumes (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  filename TEXT, stored TEXT, size INTEGER, sha256 TEXT, text TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS versions (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT, content TEXT, source_text TEXT, stored TEXT, sha256 TEXT, approved_at TEXT,
  template TEXT NOT NULL DEFAULT 'classic_serif');
CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  company TEXT, title TEXT, jd TEXT, status TEXT, notes TEXT, version_id INTEGER REFERENCES versions(id), snapshot TEXT);
CREATE TABLE IF NOT EXISTS links (id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  version_id INTEGER NOT NULL REFERENCES versions(id), token_hash TEXT UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  expires_on TEXT, revoked_at TEXT);
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE,
  type TEXT, automated INTEGER, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS repos (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), full_name TEXT,
  name TEXT, description TEXT, languages TEXT, url TEXT, readme TEXT, updated TEXT, private INTEGER,
  selected INTEGER NOT NULL DEFAULT 0, UNIQUE (user_id, full_name));
CREATE TABLE IF NOT EXISTS version_projects (version_id INTEGER NOT NULL REFERENCES versions(id), name TEXT, url TEXT, languages TEXT);

-- Safe additive tables for certifications and GitHub connection metadata
CREATE TABLE IF NOT EXISTS certifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    title      TEXT NOT NULL,
    issuer     TEXT NOT NULL DEFAULT '',
    year       TEXT NOT NULL DEFAULT '',
    url        TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS github_connections (
    user_id        INTEGER PRIMARY KEY REFERENCES users(id),
    username       TEXT NOT NULL DEFAULT '',
    display_name   TEXT NOT NULL DEFAULT '',
    avatar_url     TEXT NOT NULL DEFAULT '',
    auth_mode      TEXT NOT NULL DEFAULT 'public',
    last_synced_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    repo_count     INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_resumes_user ON resumes(user_id);
CREATE INDEX IF NOT EXISTS idx_versions_user ON versions(user_id);
CREATE INDEX IF NOT EXISTS idx_applications_user ON applications(user_id);
CREATE INDEX IF NOT EXISTS idx_links_app ON links(application_id);
CREATE INDEX IF NOT EXISTS idx_events_link ON events(link_id);
CREATE INDEX IF NOT EXISTS idx_repos_user ON repos(user_id);
CREATE INDEX IF NOT EXISTS idx_certs_user ON certifications(user_id);
