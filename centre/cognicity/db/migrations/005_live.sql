-- Day 3: drone flight records (KB-06 section 8), uploaded-video jobs, the operator chat log
-- (KB-08 section 8), and live updates for the dashboard.

-- Last status reported by each drone bridge (retained on MQTT; 'offline' comes from its last will)
CREATE TABLE drones (
    drone_id   TEXT PRIMARY KEY,
    state      TEXT NOT NULL,
    status     JSONB NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE drone_missions (
    mission_id       TEXT PRIMARY KEY,                 -- M-<hex>
    drone_id         TEXT NOT NULL,
    incident_id      TEXT REFERENCES incidents ON DELETE SET NULL,
    lat              DOUBLE PRECISION NOT NULL,
    lon              DOUBLE PRECISION NOT NULL,
    location_name    TEXT,
    requested_by     TEXT NOT NULL,                    -- operator who confirmed the flight (KB-06 3.4)
    requested_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    state            TEXT NOT NULL DEFAULT 'requested', -- see contracts.control.DroneState
    mode             TEXT,                             -- live | replay
    took_off_at      TIMESTAMPTZ,
    landed_at        TIMESTAMPTZ,
    verdict_event_id TEXT,
    abort_reason     TEXT,
    status           JSONB NOT NULL DEFAULT '{}',       -- last status from the bridge: battery, height, feed
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX drone_missions_recent ON drone_missions (requested_at DESC);
-- one flight at a time per drone
CREATE UNIQUE INDEX drone_one_active ON drone_missions (drone_id)
    WHERE state NOT IN ('landed', 'aborted', 'failed');

CREATE TABLE edge_jobs (
    job_id       TEXT PRIMARY KEY,                     -- U-<hex>
    kind         TEXT NOT NULL DEFAULT 'video',
    camera_id    TEXT NOT NULL,                        -- camera profile the clip stands for
    file_name    TEXT NOT NULL,
    path         TEXT NOT NULL,                        -- relative to the media root
    requested_by TEXT,
    state        TEXT NOT NULL DEFAULT 'queued',       -- queued | running | done | failed
    progress     REAL NOT NULL DEFAULT 0,
    status       JSONB NOT NULL DEFAULT '{}',           -- feed_url, clip_uri, summary, error
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX edge_jobs_recent ON edge_jobs (created_at DESC);

CREATE TABLE chat_turns (
    id          BIGSERIAL PRIMARY KEY,
    at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    operator    TEXT,
    incident_id TEXT,                                  -- incident open on the console, if any
    question    TEXT NOT NULL,
    answer      TEXT NOT NULL,
    citations   JSONB NOT NULL DEFAULT '[]',
    tools       JSONB NOT NULL DEFAULT '[]',
    model       TEXT,
    ms          INTEGER
);

-- Live updates: every committed change sends a small message on channel 'city'. Each API
-- replica LISTENs and forwards it to its browsers over WebSocket, so any replica can serve
-- any browser and no writer has to know the dashboard exists. NOTIFY is delivered only on
-- commit, so the dashboard never sees a change that was rolled back.
CREATE FUNCTION notify_city() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    msg jsonb;
BEGIN
    IF TG_TABLE_NAME = 'events' THEN
        msg := jsonb_build_object('kind', 'event', 'is_trigger', NEW.is_trigger,
                                  'event', NEW.body - 'payload' - 'media');
    ELSIF TG_TABLE_NAME = 'incidents' THEN
        msg := jsonb_build_object('kind', 'incident', 'incident_id', NEW.incident_id, 'status', NEW.status,
                                  'severity', NEW.severity, 'incident_type', NEW.incident_type,
                                  'confidence', NEW.confidence, 'current_run', NEW.current_run);
    ELSIF TG_TABLE_NAME = 'incident_events' THEN
        msg := jsonb_build_object('kind', 'incident', 'incident_id', NEW.incident_id, 'event_id', NEW.event_id);
    ELSIF TG_TABLE_NAME = 'trace' THEN
        msg := jsonb_build_object('kind', 'trace', 'incident_id', NEW.incident_id, 'run', NEW.run,
                                  'node', NEW.node, 'trace_kind', NEW.kind);
    ELSIF TG_TABLE_NAME = 'drones' THEN
        msg := jsonb_build_object('kind', 'drone', 'drone', to_jsonb(NEW));
    ELSIF TG_TABLE_NAME = 'drone_missions' THEN
        msg := jsonb_build_object('kind', 'mission', 'mission', to_jsonb(NEW));
    ELSIF TG_TABLE_NAME = 'edge_jobs' THEN
        msg := jsonb_build_object('kind', 'job', 'job', to_jsonb(NEW));
    END IF;
    -- NOTIFY payloads are limited to 8000 bytes: an oversized message becomes a bare
    -- "something changed" and the dashboard refetches
    IF octet_length(msg::text) > 7900 THEN
        msg := jsonb_build_object('kind', msg->>'kind', 'truncated', true);
    END IF;
    PERFORM pg_notify('city', msg::text);
    RETURN NULL;
END $$;

CREATE TRIGGER events_notify AFTER INSERT ON events FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER incidents_notify AFTER INSERT OR UPDATE ON incidents FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER incident_events_notify AFTER INSERT ON incident_events FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER trace_notify AFTER INSERT ON trace FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER drones_notify AFTER INSERT OR UPDATE ON drones FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER drone_missions_notify AFTER INSERT OR UPDATE ON drone_missions FOR EACH ROW EXECUTE FUNCTION notify_city();
CREATE TRIGGER edge_jobs_notify AFTER INSERT OR UPDATE ON edge_jobs FOR EACH ROW EXECUTE FUNCTION notify_city();
