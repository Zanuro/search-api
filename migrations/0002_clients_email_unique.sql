-- Email uniqueness is case-insensitive (PRD 001, D-012): the API answers 409 on a duplicate.
-- The repository recognises the violation by this index name.
CREATE UNIQUE INDEX clients_email_lower_key ON clients (lower(email));
