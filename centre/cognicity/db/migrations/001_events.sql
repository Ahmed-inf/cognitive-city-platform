-- Every CityEvent from every source, as received. The agents query this table
-- (nearby events, sensor history); the correlator groups rows into incidents.
CREATE TABLE IF NOT EXISTS events (
    event_id      TEXT PRIMARY KEY,
    source_type   TEXT        NOT NULL,
    source_id     TEXT        NOT NULL,
    event_type    TEXT        NOT NULL,
    ts            TIMESTAMPTZ NOT NULL,
    lat           DOUBLE PRECISION NOT NULL,
    lon           DOUBLE PRECISION NOT NULL,
    location_id   TEXT,
    confidence    REAL        NOT NULL,
    is_trigger    BOOLEAN     NOT NULL,
    body          JSONB       NOT NULL,          -- the full CityEvent
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS events_ts_idx       ON events (ts DESC);
CREATE INDEX IF NOT EXISTS events_location_idx ON events (location_id, ts DESC);
CREATE INDEX IF NOT EXISTS events_trigger_idx  ON events (ts DESC) WHERE is_trigger;
