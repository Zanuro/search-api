ALTER TABLE documents
    ADD COLUMN summary text,
    ADD COLUMN summary_source text CHECK (summary_source IN ('extractive', 'llm')),
    ADD COLUMN tags text[] NOT NULL DEFAULT '{}';

-- Match the offline extractor at upgrade time. One extra character distinguishes
-- a sentence that exactly fits from one that would be cut mid-sentence.
UPDATE documents SET summary_source = 'extractive', summary = (
    SELECT rtrim(left(string_agg(sentence, ' ' ORDER BY n), 300))
    FROM (
        SELECT sentence, n, sum(length(sentence) + 1) OVER (ORDER BY n) - 1 AS chars
        FROM regexp_split_to_table(
            -- Python str.split() whitespace, including nonbreaking spaces in copied PDFs.
            left(trim(regexp_replace(content,
                '[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+',
                ' ', 'g')), 301),
            '(?<=[.!?]) '
        ) WITH ORDINALITY AS sentences(sentence, n)
        WHERE n <= 3
    ) AS lead
    WHERE n = 1 OR chars <= 300
);

ALTER TABLE documents
    ALTER COLUMN summary SET NOT NULL,
    ALTER COLUMN summary_source SET NOT NULL;
