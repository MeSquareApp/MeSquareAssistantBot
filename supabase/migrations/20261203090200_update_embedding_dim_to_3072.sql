-- The following file was generated with the assistance of Claude (version Fable 5, Anthropic, 2026).
-- Migration: move guideline embeddings from 2560 to 3072 dimensions.

-- Migrate rag.guideline_chunks and rag.match_guidelines from 2560 to 3072 dims for gemini-embedding-001.
-- Existing 2560-dim rows must be cleared because they are incompatible with 3072-dim vectors.
DROP INDEX IF EXISTS rag.idx_guideline_chunks_embedding;

TRUNCATE TABLE rag.guideline_chunks;

ALTER TABLE rag.guideline_chunks
    ALTER COLUMN embedding TYPE halfvec(3072);

CREATE INDEX IF NOT EXISTS idx_guideline_chunks_embedding
    ON rag.guideline_chunks
    USING hnsw (embedding halfvec_cosine_ops);

DROP FUNCTION IF EXISTS rag.match_guidelines(halfvec(2560), float, int);

CREATE OR REPLACE FUNCTION rag.match_guidelines (
    query_embedding halfvec(3072),
    match_threshold float DEFAULT 0.70,
    match_count int DEFAULT 4
)
RETURNS TABLE (
    id UUID,
    chunk_id TEXT,
    guideline_title TEXT,
    publication_year INT,
    section_title TEXT,
    content TEXT,
    similarity FLOAT
)
LANGUAGE sql STABLE
AS $$
    SELECT
        id,
        chunk_id,
        guideline_title,
        publication_year,
        section_title,
        content,
        1 - (embedding <=> query_embedding) AS similarity
    FROM rag.guideline_chunks
    WHERE status = 'active'
      AND 1 - (embedding <=> query_embedding) >= match_threshold
    ORDER BY similarity DESC
    LIMIT match_count;
$$;
