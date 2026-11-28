CREATE TABLE restaurant_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);

CREATE TABLE external_sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK(source_type IN ('manual', 'rss', 'api', 'csv', 'json')),
    base_url TEXT,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0, 1)),
    last_checked_at TEXT,
    last_error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE external_events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK(event_type IN ('feriado_nacional', 'feriado_regional', 'festividad', 'evento_local', 'deportivo', 'vacaciones', 'fin_semana_largo', 'riesgo_abastecimiento', 'clima', 'extraordinario')),
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    city TEXT,
    department TEXT,
    country TEXT,
    timezone TEXT NOT NULL DEFAULT 'America/La_Paz',
    description TEXT,
    source_id TEXT REFERENCES external_sources(id),
    source_url TEXT,
    published_at TEXT,
    fetched_at TEXT,
    review_status TEXT NOT NULL DEFAULT 'pendiente_revision' CHECK(review_status IN ('pendiente_revision', 'revisado', 'archivado')),
    uncertainty TEXT NOT NULL DEFAULT 'media' CHECK(uncertainty IN ('baja', 'media', 'alta')),
    synthetic INTEGER NOT NULL DEFAULT 0 CHECK(synthetic IN (0, 1)),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK(ends_at >= starts_at)
);

CREATE TABLE external_event_ingredients (
    event_id TEXT NOT NULL REFERENCES external_events(id) ON DELETE CASCADE,
    ingredient_id TEXT NOT NULL REFERENCES ingredients(id),
    relation_note TEXT NOT NULL,
    PRIMARY KEY(event_id, ingredient_id)
);

CREATE INDEX idx_external_events_period ON external_events(starts_at, ends_at, review_status);
CREATE INDEX idx_external_events_type ON external_events(event_type, starts_at);
CREATE INDEX idx_external_event_ingredients_ingredient ON external_event_ingredients(ingredient_id);
