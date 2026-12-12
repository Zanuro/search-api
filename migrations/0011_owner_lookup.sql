-- Exact owner names for compound document searches. The existing search_name
-- trigram index also supports equality on the full name.
CREATE INDEX clients_first_fold_idx ON clients (search_fold(first_name));
CREATE INDEX clients_last_fold_idx ON clients (search_fold(last_name));
