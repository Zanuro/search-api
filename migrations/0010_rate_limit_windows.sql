-- Per-key request counts in fixed windows (D-069). One row per accepted key, bucket and window;
-- each request's upsert deletes the key's older windows for its bucket, so the table holds about
-- two rows per key that has been used. `key_fingerprint` is the SHA-256 hex digest of the key,
-- never the key itself.
CREATE TABLE rate_limit_windows (
    key_fingerprint text NOT NULL CHECK (key_fingerprint ~ '^[0-9a-f]{64}$'),
    bucket text NOT NULL CHECK (bucket IN ('read', 'write')),
    window_start timestamptz NOT NULL,
    hits bigint NOT NULL CHECK (hits > 0),
    PRIMARY KEY (key_fingerprint, bucket, window_start)
);
