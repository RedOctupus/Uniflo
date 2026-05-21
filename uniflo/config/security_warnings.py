"""Startup warnings for weak DBMS defaults (local dev friendly — log only, no exit)."""

from __future__ import annotations

from loguru import logger

from uniflo.config.schema import Config

_PLACEHOLDER_JWT = frozenset(
    {
        "",
        "change_in_production_use_long_random_string",
    }
)


def warn_insecure_dbms_settings(cfg: Config) -> None:
    """Log warnings when DBMS is enabled but secrets look like placeholders."""
    if not cfg.dbms.enabled:
        return
    if (cfg.dbms.jwt_secret or "").strip() in _PLACEHOLDER_JWT:
        logger.warning(
            "DBMS is enabled but jwt_secret is still a placeholder — set a long random secret "
            "(config ``dbms.jwt_secret`` or ``UNIFLO_DBMS__JWT_SECRET``)."
        )
    url = (cfg.dbms.database_url or "").strip()
    if "postgresql://uniflo:uniflo@" in url:
        logger.warning(
            "DBMS database_url still matches the bundled example credentials — use a dedicated password "
            "for anything beyond single-machine dev."
        )
