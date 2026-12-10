# The following file was generated with the assistance of Claude (version Fable 5, Anthropic, 2026).
# Unit tests for chunk embedding and rate-limit retry logic.

"""Unit tests for guideline chunk embedding and rate-limit retry logic."""

from unittest.mock import MagicMock, patch

import httpx2
from openai import RateLimitError

from app.model.guideline import ChunkRecord
from app.utils.pdf_chunk_handler import embed_chunks


def _make_rate_limit_error(message: str) -> RateLimitError:
    request = httpx2.Request("POST", "https://example.com/v1/embeddings")
    response = httpx2.Response(status_code=429, request=request)
    return RateLimitError(message=message, response=response, body=None)


def test_embed_chunks_retries_rate_limit_with_parsed_delay() -> None:
    """Verify embed_chunks sleeps for the server-suggested delay and retries."""
    chunk = ChunkRecord(
        chunk_id="c1",
        guideline_title="Guideline",
        publication_year=2026,
        section_title="Diet",
        content="Eat fiber.",
    )
    client = MagicMock()
    success_response = MagicMock()
    success_response.data = [MagicMock(embedding=[0.5, 0.5])]

    client.embeddings.create.side_effect = [
        _make_rate_limit_error("Quota exceeded. Please retry in 26.89s."),
        success_response,
    ]

    with patch("app.utils.pdf_chunk_handler.time.sleep") as mock_sleep:
        embed_chunks([chunk], client, model="gemini-embedding-001")

    assert client.embeddings.create.call_count == 2
    mock_sleep.assert_called_once_with(27.89)
    assert chunk.embedding == [0.5, 0.5]
