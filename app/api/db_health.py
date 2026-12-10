# The following file was generated with the assistance of Claude (version Fable 5, Anthropic, 2026).
# Backwards-compatible re-export of the database health check endpoint.

"""Database health check API endpoint (backwards-compatible re-export)."""

from app.api.health import DbSession, db_health_check, health_check, router

__all__ = ["DbSession", "db_health_check", "health_check", "router"]
