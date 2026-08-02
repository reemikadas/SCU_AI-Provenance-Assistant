from pathlib import Path
import sqlite3

EVALUATION_DIR = Path(__file__).resolve().parents[1]
DATABASE_DIR = EVALUATION_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "openrouter_metrics.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS import_runs(
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file TEXT NOT NULL,
    source_sha256 TEXT NOT NULL UNIQUE,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    rows_read INTEGER DEFAULT 0,
    rows_inserted INTEGER DEFAULT 0,
    rows_skipped INTEGER DEFAULT 0,
    status TEXT NOT NULL,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS openrouter_generations (
    generation_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,

    cost_total REAL NOT NULL DEFAULT 0,
    cost_web_search REAL,
    cost_cache REAL,
    cost_file_processing REAL,
    byok_usage_inference REAL NOT NULL DEFAULT 0,

    tokens_prompt INTEGER NOT NULL DEFAULT 0,
    tokens_completion INTEGER NOT NULL DEFAULT 0,
    tokens_reasoning INTEGER NOT NULL DEFAULT 0,
    tokens_cached INTEGER NOT NULL DEFAULT 0,

    model_permaslug TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    variant TEXT,

    cancelled INTEGER NOT NULL DEFAULT 0
        CHECK (cancelled IN (0,1)),
    streamed INTEGER NOT NULL DEFAULT 0
        CHECK (streamed IN (0,1)),

    user_identifier TEXT,
    finish_reason_raw TEXT,
    finish_reason_normalized TEXT,

    generation_time_ms INTEGER,
    time_to_first_token_ms INTEGER,

    app_name TEXT,
    api_key_name TEXT,
    api_key_disabled INTEGER NOT NULL DEFAULT 0
        CHECK (api_key_disabled IN (0,1)),
    
    source_file TEXT NOT NULL,
    source_row_number INTEGER,
    ingested_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_generations_created_at
ON openrouter_generations(created_at);

CREATE INDEX IF NOT EXISTS idx_generations_model
ON openrouter_generations(model_permaslug);

CREATE INDEX IF NOT EXISTS idx_generations_provider
ON openrouter_generations(provider_name);

CREATE INDEX IF NOT EXISTS idx_generations_app
ON openrouter_generations(app_name);

CREATE INDEX IF NOT EXISTS idx_generations_finish_reason
ON openrouter_generations(finish_reason_normalized);
"""

def create_database(
        database_path: Path | None = None,
) -> Path:
    target_path = database_path or DATABASE_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(target_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)
        connection.commit()
    
    print(f"Database created successfully: {target_path}")
    return target_path

if __name__ == "__main__":
    create_database()