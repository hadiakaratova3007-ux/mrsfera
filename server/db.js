const fs = require('fs');
const path = require('path');
const { DatabaseSync } = require('node:sqlite');
const config = require('./config');

let dbInstance = null;

function ensureDirs() {
  for (const dir of [config.dataDir, config.uploadsDir, config.samplesDir]) {
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }
  }
}

function getDb() {
  if (dbInstance) return dbInstance;
  ensureDirs();
  const dbDir = path.dirname(config.dbPath);
  if (!fs.existsSync(dbDir)) {
    fs.mkdirSync(dbDir, { recursive: true });
  }
  const db = new DatabaseSync(config.dbPath);
  db.exec('PRAGMA journal_mode = WAL;');
  db.exec('PRAGMA foreign_keys = ON;');
  initSchema(db);
  dbInstance = db;
  return dbInstance;
}

function initSchema(db) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS users (
      id TEXT PRIMARY KEY,
      email TEXT UNIQUE NOT NULL,
      full_name TEXT NOT NULL,
      department TEXT DEFAULT 'Кафедра прикладной информатики (ИнгГУ)',
      password_hash TEXT NOT NULL,
      password_salt TEXT NOT NULL,
      is_demo INTEGER DEFAULT 0,
      created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sessions (
      token TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      expires_at TEXT NOT NULL,
      created_at TEXT NOT NULL,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS groups (
      id TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      name TEXT NOT NULL,
      subject TEXT NOT NULL,
      university TEXT DEFAULT 'Ингушский государственный университет (ИнгГУ)',
      semester TEXT DEFAULT 'Осень 2026',
      scale_type TEXT DEFAULT 'mrs_30',
      max_score REAL DEFAULT 30,
      risk_threshold_pct REAL DEFAULT 60,
      roster_json TEXT NOT NULL,
      source_format TEXT DEFAULT 'manual',
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS scans (
      id TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      group_id TEXT NOT NULL,
      title TEXT NOT NULL,
      image_filename TEXT,
      image_mime TEXT,
      is_sample INTEGER DEFAULT 0,
      sample_id TEXT,
      ai_provider_used TEXT NOT NULL,
      ai_model_used TEXT NOT NULL,
      privacy_masked INTEGER DEFAULT 1,
      confidence_threshold REAL DEFAULT 0.85,
      settings_json TEXT NOT NULL,
      current_version INTEGER DEFAULT 1,
      elapsed_seconds REAL DEFAULT 0,
      status TEXT DEFAULT 'review',
      pii_purged INTEGER DEFAULT 0,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
      FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS scan_versions (
      id TEXT PRIMARY KEY,
      scan_id TEXT NOT NULL,
      version_number INTEGER NOT NULL,
      note TEXT DEFAULT '',
      edited_cells_count INTEGER DEFAULT 0,
      data_json TEXT NOT NULL,
      analytics_json TEXT NOT NULL,
      created_by TEXT NOT NULL,
      created_at TEXT NOT NULL,
      FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS share_links (
      token TEXT PRIMARY KEY,
      scan_id TEXT NOT NULL,
      user_id TEXT NOT NULL,
      version_number INTEGER NOT NULL,
      expires_at TEXT NOT NULL,
      revoked INTEGER DEFAULT 0,
      views_count INTEGER DEFAULT 0,
      created_at TEXT NOT NULL,
      FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE,
      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS llm_usage (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id TEXT NOT NULL,
      provider TEXT NOT NULL,
      model TEXT NOT NULL,
      action TEXT NOT NULL,
      tokens_estimate INTEGER DEFAULT 0,
      latency_ms INTEGER DEFAULT 0,
      created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS eios_transfers (
      id TEXT PRIMARY KEY,
      scan_id TEXT NOT NULL,
      user_id TEXT NOT NULL,
      method TEXT NOT NULL,
      records_count INTEGER NOT NULL,
      payload_json TEXT NOT NULL,
      status TEXT NOT NULL,
      created_at TEXT NOT NULL,
      FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS audit_log (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id TEXT,
      action TEXT NOT NULL,
      details TEXT DEFAULT '',
      created_at TEXT NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_groups_user ON groups(user_id);
    CREATE INDEX IF NOT EXISTS idx_scans_user ON scans(user_id);
    CREATE INDEX IF NOT EXISTS idx_versions_scan ON scan_versions(scan_id, version_number);
    CREATE INDEX IF NOT EXISTS idx_llm_usage_user_time ON llm_usage(user_id, created_at);
  `);
}

function logAudit(userId, action, details = '') {
  try {
    const db = getDb();
    db.prepare(
      'INSERT INTO audit_log (user_id, action, details, created_at) VALUES (?, ?, ?, ?)'
    ).run(userId || null, action, typeof details === 'string' ? details : JSON.stringify(details), new Date().toISOString());
  } catch (_) {
    // Non-blocking audit log
  }
}

function closeDb() {
  if (dbInstance) {
    dbInstance.close();
    dbInstance = null;
  }
}

module.exports = {
  getDb,
  ensureDirs,
  logAudit,
  closeDb
};
