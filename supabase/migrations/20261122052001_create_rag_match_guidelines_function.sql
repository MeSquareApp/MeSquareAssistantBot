-- The following file was generated with the assistance of Claude (version Fable 5, Anthropic, 2026).
-- Migration: create the rag.match_guidelines similarity search function.

-- Create RPC match function for vector similarity search using gemini-embedding-001 (3072 dims)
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
