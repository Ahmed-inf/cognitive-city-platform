-- A claimed job is a lease, not a lock (like an SQS visibility timeout): if its worker dies, the job
-- is claimed again once the lease runs out. `attempts` stops a job that keeps killing its worker from
-- being retried for ever.
ALTER TABLE jobs ADD COLUMN attempts INT NOT NULL DEFAULT 0;
