-- Incidents, their events, the workflow job queue, and the audit trace (KB-08 section 8).
CREATE SEQUENCE incident_seq START 1001;

CREATE TABLE incidents (
    incident_id   TEXT PRIMARY KEY,                       -- INC-1001
    status        TEXT NOT NULL DEFAULT 'new',            -- new | analysing | awaiting_approval | active | rejected | closed
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lat           DOUBLE PRECISION NOT NULL,
    lon           DOUBLE PRECISION NOT NULL,
    location_id   TEXT,
    location_name TEXT,
    incident_type TEXT,
    severity      TEXT,
    confidence    REAL,
    manual_review BOOLEAN NOT NULL DEFAULT false,
    current_run   INTEGER NOT NULL DEFAULT 0,             -- graph thread = incident_id:run
    approval      JSONB,                                  -- what the officer is asked to approve (while waiting)
    approval_requested_at TIMESTAMPTZ,
    report        JSONB
);
CREATE INDEX incidents_open ON incidents (status, updated_at DESC);

CREATE TABLE incident_events (
    incident_id TEXT NOT NULL REFERENCES incidents ON DELETE CASCADE,
    event_id    TEXT NOT NULL REFERENCES events,
    added_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (incident_id, event_id)
);
CREATE INDEX incident_events_event ON incident_events (event_id);

-- Postgres as the job queue: workers claim with FOR UPDATE SKIP LOCKED, so any number of
-- replicas share the work and an incident is analysed by one worker at a time.
CREATE TABLE jobs (
    job_id      BIGSERIAL PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES incidents ON DELETE CASCADE,
    kind        TEXT NOT NULL,                            -- run | resume
    payload     JSONB NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'queued',           -- queued | running | done | failed
    not_before  TIMESTAMPTZ NOT NULL DEFAULT now(),       -- debounce: wait for a burst of related events
    claimed_by  TEXT,
    claimed_at  TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    error       TEXT
);
CREATE INDEX jobs_queued ON jobs (not_before) WHERE status = 'queued';
-- at most one queued analysis per incident: new evidence slides its start time instead
CREATE UNIQUE INDEX jobs_one_queued_run ON jobs (incident_id) WHERE status = 'queued' AND kind = 'run';

CREATE TABLE trace (
    id          BIGSERIAL PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES incidents ON DELETE CASCADE,
    run         INTEGER NOT NULL,
    node        TEXT NOT NULL,                            -- perception, investigation, ..., or 'system'
    kind        TEXT NOT NULL,                            -- node_output | llm_call | tool_call | decision | error
    payload     JSONB NOT NULL,
    at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX trace_incident ON trace (incident_id, id);
